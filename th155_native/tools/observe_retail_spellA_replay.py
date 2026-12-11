"""Physical original replay navigation and read-only bounded SpellA state polling.

Runs in the pinned offline Wine container. No injection, VM calls, memory writes,
actor restoration or Present/pixel equivalence claims.
"""
import argparse,hashlib,json,os,struct,subprocess,time
from pathlib import Path
from idle_observer import Battle,TABLE,ARRAY,STRING
from reaction_observer import scalar
from replay_info import read_tracks


def sha(path):
    with path.open('rb')as f:return hashlib.file_digest(f,'sha256').hexdigest()


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('output',type=Path);p.add_argument('--timeout',type=int,default=150)
    p.add_argument('--observe-motion',type=int,action='append',default=[])
    p.add_argument('--observe-camera',action='store_true',help='Read camera shake with the sampled battle state.')
    p.add_argument('--observe-jyoon',action='store_true',help='Read actual master owner and Shion child, including after partner changes.')
    p.add_argument('--observe-koishi',action='store_true',help='Read actual master queue triplets, including while benched.')
    p.add_argument('--observe-team-resources',action='store_true',help='Read the nineteen typed team resource/stop/combo/spell fields.')
    p.add_argument('--stable-snapshots',action='store_true',help='Require identical independent snapshots2ms apart at the same count; reject observed mid-update changes.')
    p.add_argument('--observe-miko',action='store_true',help='Read current Miko mantle choice/style/time and aura-list length.')
    p.add_argument('--malformed-replays',action='store_true')
    p.add_argument('--screenshot-missing-dir',action='store_true',help='Private screenshot directory disappears after boot; acknowledge error and verify subsequent screenshot.')
    p.add_argument('--allow-single-track',action='store_true',help='Owned one-track browser boundary case; not a valid two-player replay claim.')
    p.add_argument('--sample-phase',type=int,choices=range(6),default=2);a=p.parse_args()
    a.output.mkdir();g=None;samples=[];actions=[];phases=[];errors=[];began=time.monotonic()
    report=dict(passed=False,scope=__doc__,VM_calls=0,process_writes=0,injection=False,same_Present=False,pixels=False,actions=actions,phases=phases)
    def save():
        (a.output/'progress.json').write_text(json.dumps(report,indent=2)+'\n')
    def root():
        vm=g.pair(0x8dace4)[0];kind,obj=g.pair(vm+0x30);assert kind==TABLE;return g.fields(obj)
    def fields(name):return g.fields(root()[name][1])
    def scene():
        r=root();loop=g.fields(r[b'loop'][1]);ptr,n=g.pair(loop[b'env_stack'][1]+0x18);top=g.pair(ptr+8*(n-1))if n else None
        menu=g.fields(r[b'menu'][1]);s=next((k.decode()for k,v in menu.items()if v[:2]==top),'vs'if r.get(b'vs',())[:2]==top else'other')
        return s,n,g.integer(loop[b'pause_count'][2])
    def fade_clear():
        fade=fields(b'graphics')[b'fade_rect'][1];native=g.pair(fade+0x20)[0];return g.read(native+0x64,1)==b'\0'
    def title_cursor():
        t=g.fields(fields(b'menu')[b'title'][1]);c=g.instance_fields(*t[b'cursor'][:2]);return g.integer(c[b'val']),g.pair(c[b'active'])[1],t
    def title_ready():
        s,n,pause=scene();val,active,t=title_cursor()
        return s=='title'and n==1 and pause==0 and active and t[b'Update'][:2]==t[b'UpdateMain'][:2]and fade_clear()
    def wait(test,seconds=90):
        end=time.monotonic()+seconds;error=None
        while time.monotonic()<end:
            try:
                if test():return
            except(OSError,KeyError,ValueError,AssertionError)as e:error=repr(e)
            time.sleep(.01)
        raise TimeoutError(str(error))
    def press(key,test):
        before=scene();subprocess.run(['xdotool','windowfocus','--sync',report['x11_window']],check=True)
        subprocess.run(['xdotool','keydown',key],check=True)
        try:wait(test,3)
        finally:subprocess.run(['xdotool','keyup',key],check=True)
        actions.append(dict(key=key,before=before,after=scene()));save();time.sleep(.15)
    def snapshot():
        s,n,pause=scene();replay=fields(b'replay');row=dict(scene=s,replay_state=g.integer(replay[b'state'][2]),depth=n)
        if s!='vs':return row
        b=fields(b'battle');count=g.integer(b[b'count'][2]);ptr,n=g.pair(b[b'team'][1]+0x18);assert n==2;teams=[];objects=[]
        for i in range(2):
            t=g.instance_fields(*g.pair(ptr+8*i));kind,obj=g.pair(t[b'current']);f=g.instance_fields(kind,obj);native=g.pair(obj+0x1c)[1]
            ctrl=g.pair(native+0x3c)[0];motion,take=g.pair(ctrl+0x1c);frame=g.pair(ctrl+0x12c)[1]
            lo,hi=g.pair(ctrl+0x90);assert hi>=lo and(hi-lo)%8==0
            flag=g.pair(frame+0x10)[0];x,y=struct.unpack('<2f',g.read(native+0xc,8))
            actor=dict(motion=motion,take=take,x=x,y=y,hurt=(hi-lo)//8,flagState=flag)
            master_kind,master_obj=g.pair(t[b'master']);master=g.instance_fields(master_kind,master_obj)
            actor['role']='master'if obj==master_obj else'slave'
            if a.observe_koishi and b'autoCount'in master:
                owner=g.pair(master_obj+0x20)[0];owner_ctrl=g.pair(owner+0x3c)[0];om,ot=g.pair(owner_ctrl+0x1c)
                queue=dict(motion=om,take=ot,current_role=actor['role'])
                for key in [b'autoCount',b'preAutoCount',b'attackType',b'autoCancelLevel',b'autoAttackTimes',b'autoAttack']:
                    kind,array=g.pair(master[key]);assert kind==ARRAY;begin,total=g.pair(array+0x18);assert total==3
                    queue[key.decode()]=[g.pair(begin+j*8)[0]!=0x01000001 if key==b'autoAttack'else scalar(g,begin+j*8)for j in range(total)]
                actor['koishi']=queue
            if a.observe_jyoon and b'shion_act'in master:
                owner=g.pair(master_obj+0x1c)[1];owner_ctrl=g.pair(owner+0x3c)[0]
                owner_motion,owner_take=g.pair(owner_ctrl+0x1c)
                detail=dict(active=scalar(g,master[b'shion_act']),banned=scalar(g,master[b'shion_ban']),
                    owner_motion=owner_motion,owner_take=owner_take,current_role=actor['role'],child=None)
                ck,co=g.pair(master[b'shion'])
                if ck==0x08010000:ck,co=g.pair(co+0xc)
                if ck!=0x01000001:
                    cf=g.instance_fields(ck,co);cn=g.pair(co+0x1c)[1];cc=g.pair(cn+0x3c)[0]
                    cm,ct=g.pair(cc+0x1c);cx,cy=struct.unpack('<2f',g.read(cn+0xc,8))
                    detail['child']=dict(motion=cm,take=ct,x=cx,y=cy,life=scalar(g,cf[b'life']),count=scalar(g,cf[b'count']))
                actor['jyoon']=detail
            if b'chant'in master:
                for key in [b'chant',b'sub_chant']:actor['master_'+key.decode()]=scalar(g,master[key])
            for k in [b'chant',b'raccoon',b'revive',b'invin',b'invinObject',b'invinGrab',b'centerStop',b'hitResult',b'hitStopTime',b'damageStopTime']:
                if k in f:actor[k.decode()]=scalar(g,f[k])
            if b'event_getAttack'in f:actor['event_getAttack_nonnull']=g.pair(f[b'event_getAttack'])[0]!=0x01000001
            if a.observe_miko and b'styleTime'in f:
                ak,ao=g.pair(f[b'styleAura']);assert ak==ARRAY
                actor['miko']=dict(style=scalar(g,f[b'style']),time=scalar(g,f[b'styleTime']),auras=g.pair(ao+0x18)[1],
                    choice=scalar(g,f[b'flag3'])if motion in[2501,2502]else-1,hand=scalar(g,f[b'flag5'])if motion in[2501,2502]else 0)
            actor['life']=scalar(g,t[b'life']);actor['sp']=scalar(g,t[b'sp'])
            if a.observe_team_resources:
                names=['life','regain_life','mp','op','sp','sp_max','sp_max2','op_stop','op_stop_max','slave_ban','sp_stop','combo_count','combo_stun','damage_life','mp_stop','sp2_enable','spell_active','spell_time','spell_use_count']
                values={};kinds={}
                for key in names:
                    kind,bits=g.pair(t[key.encode()]);kinds[key]=kind
                    if kind==0x01000008:values[key]=bool(bits)
                    elif kind in(0x05000002,0x05000004):values[key]=struct.unpack('<f'if kind==0x05000004 else'<i',struct.pack('<I',bits))[0]
                    else:raise ValueError(f'unexpected team resource type {kind:#x}')
                actor['team_resources']=values;actor['team_resource_types']=kinds
            for key in[b'regain_life',b'enable_regain']:
                actor[key.decode()]=scalar(g,t[key])
            if b'brokenDish'in f:
                actor['brokenDish']=scalar(g,f[b'brokenDish']);actor['dishLevel']=scalar(g,f[b'dishLevel'])
                actor['mp']=scalar(g,t[b'mp']);actor['op_stop']=scalar(g,t[b'op_stop'])
                kind,array=g.pair(f[b'dish']);assert kind==ARRAY;data,total=g.pair(array+0x18);assert 0<=total<=6;plates=[]
                for j in range(total):
                    kind,instance=g.pair(data+8*j)
                    if kind==0x08010000:kind,instance=g.pair(instance+0xc)
                    assert kind==0x0a008000
                    plate=g.pair(instance+0x1c)[1];controller=g.pair(plate+0x3c)[0];m,k=g.pair(controller+0x1c)
                    plates.append(dict(address=plate,motion=m,take=k))
                actor['plates']=plates
            teams.append(actor)
            if i==1 and a.observe_motion:
                group=g.pair(native+0x6c)[0];begin,end,capacity,size=struct.unpack('<4I',g.read(group+0x14,16))
                assert begin<=end<=capacity and size<=(end-begin)//4<=4096
                for target in struct.unpack(f'<{size}I',g.read(begin,4*size)):
                    controller=g.pair(target+0x3c)[0]
                    if not controller:continue
                    m,take=g.pair(controller+0x1c)
                    if m not in a.observe_motion:continue
                    kind,obj=g.pair(target+0x74);assert g.pair(obj+0x1c)[1]==target
                    attrs=g.instance_fields(kind,obj);x,y=struct.unpack('<2f',g.read(target+0xc,8))
                    data=dict(address=target,motion=m,take=take,x=x,y=y)
                    for key in[b'hitResult',b'count',b'life',b'cancelCount',b'hitStopTime',b'flag1',b'actorType']:
                        if key in attrs:
                            # The one-shot Futo hit callback clears flag1 to
                            # null. Preserve that value instead of discarding
                            # every post-hit sample through scalar's type gate.
                            data[key.decode()]=None if key==b'flag1'and g.pair(attrs[key])[0]==0x01000001 else scalar(g,attrs[key])
                    if b'flag3'in attrs:data['flag3_nonnull']=g.pair(attrs[b'flag3'])[0]!=0x01000001
                    objects.append(data)
        if a.observe_camera:row['camera_shake']=scalar(g,fields(b'camera')[b'shake_radius'][2])
        if g.integer(b[b'count'][2])!=count:return None
        row.update(count=count,state=g.integer(b[b'state'][2]),round=g.integer(b[b'round'][2]),teams=teams)
        if a.observe_motion:row['objects']=objects
        return row
    try:
        report['initial_files']={n:sha(Path('/game',n))for n in ['th155.exe','th155.pak','th155b.pak','system.dat','score.dat','config.ini','replay/phase1.rep']};save()
        metadata,tracks=read_tracks(Path('/game/replay/phase1.rep').read_bytes())
        assert (len(tracks)==2 and len(tracks[0])==len(tracks[1])>0)or(a.allow_single_track and len(tracks)==1 and len(tracks[0])>0)
        report['expected_replay_updates']=len(tracks[0])
        report['sample_count_phase']=a.sample_phase
        def attach():
            nonlocal g
            if g is None:g=Battle()
            return title_ready()
        wait(attach)
        windows=subprocess.check_output(['xdotool','search','--onlyvisible','--name','Antinomy of Common Flowers'],text=True).splitlines();assert len(windows)==1;report['x11_window']=windows[0]
        phases.append('natural-title-ready');save()
        if a.screenshot_missing_dir:
            subprocess.run(['xdotool','windowfocus','--sync',report['x11_window']],check=True)
            folder=Path('/game/ss');backup=Path('/game/ss.owned-error-backup');assert folder.is_dir()and not backup.exists()
            before={x.name:sha(x)for x in folder.iterdir()if x.is_file()};folder.rename(backup)
            try:
                subprocess.run(['xdotool','keydown','Print'],check=True)
                try:
                    query=subprocess.run(['wine','/results/dialog-query.exe','10000'],capture_output=True,timeout=15)
                finally:subprocess.run(['xdotool','keyup','Print'],check=True)
                dialog=json.loads(query.stdout);assert query.returncode==0 and dialog['found']
            finally:
                assert not folder.exists();backup.rename(folder)
            wait(lambda:int.from_bytes(g.read(0x8daca0,4),'little')==0,5)
            subprocess.run(['xdotool','windowfocus','--sync',report['x11_window']],check=True)
            subprocess.run(['xdotool','keydown','Print'],check=True)
            def new_shot():return[x for x in folder.iterdir()if x.is_file()and x.name not in before]
            try:wait(lambda:len(new_shot())==1,5)
            finally:subprocess.run(['xdotool','keyup','Print'],check=True)
            shot=new_shot()[0];raw=shot.read_bytes();(a.output/'recovered.png').write_bytes(raw)
            assert shot.parent==folder and shot.name not in before;shot.unlink()
            report['screenshot_recovery']=dict(dialog=dialog,png_dimensions=list(struct.unpack('>II',raw[16:24])),png_sha256=hashlib.sha256(raw).hexdigest(),
                preexisting_files_preserved=all(sha(folder/n)==pin for n,pin in before.items()),directory_restored=True)
            phases.append('screenshot-error-and-recovery');save()
        for _ in range(12):
            value=title_cursor()[0]
            if value==5:break
            press('Down'if value<5 else'Up',lambda:title_cursor()[0]!=value)
        assert title_cursor()[0]==5
        press('z',lambda:scene()[0]!='title'or not title_cursor()[1])
        wait(lambda:scene()[0]=='replay_select'and scene()[2]==0 and fade_clear(),30)
        def browser_entries():
            page=g.fields(fields(b'menu')[b'replay_select'][1]);ptr,n=g.pair(page[b'all'][1]+0x18);entries=[]
            for i in range(n):
                e=g.fields(g.pair(ptr+8*i)[1]);text=e[b'name'][1]
                entries.append(dict(name=g.read(text+0x1c,g.pair(text+0x14)[0]).decode('cp932'),header_loaded=b'header'in e and e[b'header'][0]==TABLE))
            return entries
        expected=[dict(name='phase1.rep',header_loaded=True)]
        if a.malformed_replays:expected += [dict(name=n,header_loaded=False)for n in ['empty.rep','magic_only.rep','partial_version.rep']]
        wait(lambda:sorted(browser_entries(),key=lambda e:e['name'])==sorted(expected,key=lambda e:e['name']),15)
        report['browser_entries']=browser_entries();save()
        target=next(i for i,e in enumerate(report['browser_entries'])if e['name']=='phase1.rep')
        def replay_cursor():
            page=g.fields(fields(b'menu')[b'replay_select'][1]);return scalar(g,g.instance_fields(*g.pair(page[b'cursor'][2]))[b'val'])
        for _ in range(len(expected)):
            value=replay_cursor()
            if value==target:break
            press('Down'if value<target else'Up',lambda:replay_cursor()!=value)
        assert replay_cursor()==target
        phases.append('phase1-replay-selected');save()
        press('z',lambda:scene()[0]!='replay_select'or scene()[2]>0)
        wait(lambda:scene()[0]=='vs'and g.integer(fields(b'replay')[b'state'][2])==2,45)
        phases.append('original-playback');last=None;maximum=0;done=False;started=time.monotonic();lastsave=started;had_objects=False
        unstable=0
        with(a.output/'samples.jsonl').open('w')as log:
            while time.monotonic()-started<a.timeout:
                try:
                    row=snapshot()
                    if row is None:continue
                    if a.stable_snapshots and 'count'in row:
                        time.sleep(.002)
                        verified=snapshot()
                        if row!=verified:unstable+=1;continue
                    if row['replay_state']==0 and row['scene']in['replay_select','title']:done=True;break
                    if 'count'in row and row['replay_state']==2:
                        count=row['count'];maximum=max(maximum,count)
                        if count!=last:
                            last=count
                            object_end=had_objects and not row.get('objects');had_objects=bool(row.get('objects'))
                            if count%6==a.sample_phase or row['teams'][0]['motion']==4000 or row['teams'][1]['motion']==1800 or row.get('objects')or object_end or a.observe_koishi or(a.observe_miko and row['teams'][1]['motion']in[2500,2501,2502]):
                                samples.append(row);log.write(json.dumps(row)+'\n');log.flush()
                    if time.monotonic()-lastsave>5:
                        report.update(maxcount=maximum,samples=len(samples),last=row);save();lastsave=time.monotonic()
                except(OSError,KeyError,ValueError,AssertionError)as e:
                    if len(errors)<12:errors.append(repr(e))
                time.sleep(.001)
        report.update(passed=done and maximum==report['expected_replay_updates'],returned_browser_or_title=done,maxcount=maximum,samples=len(samples),
            stable_snapshots=a.stable_snapshots,unstable_samples_rejected=unstable,
            spellA_seen=any(v['teams'][0]['motion']==4000 for v in samples),polling_errors=errors,
            original_spellA_armed_samples=[v for v in samples if v['teams'][0]['motion']==4000 and v['teams'][0].get('event_getAttack_nonnull')])
        report['replay_file_unchanged']=sha(Path('/game/replay/phase1.rep'))==report['initial_files']['replay/phase1.rep'];report['passed']&=report['replay_file_unchanged']
    except Exception as e:report['error']=repr(e)
    finally:
        report.update(elapsed_seconds=time.monotonic()-began,observer_sha256=sha(Path(__file__)));save()
        (a.output/'report.json').write_text(json.dumps(report,indent=2)+'\n')
        if g:os.close(g.mem)
    print(json.dumps({k:v for k,v in report.items()if k not in['original_spellA_armed_samples','last','initial_files']}))
    return 0 if report['passed']else 1


if __name__=='__main__':raise SystemExit(main())
