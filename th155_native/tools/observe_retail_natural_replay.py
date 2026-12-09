"""Physical original replay entry/return with a separate read-only Present stream."""
import argparse,hashlib,json,struct,subprocess,time
from pathlib import Path
from idle_observer import Battle,TABLE,ARRAY,STRING,INTEGER

def sha(path):
    with path.open('rb')as stream:return hashlib.file_digest(stream,'sha256').hexdigest()

def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('output',type=Path);parser.add_argument('--playback-timeout',type=int,default=900);args=parser.parse_args();args.output.mkdir()
    assert args.playback_timeout>0
    report=dict(passed=False,scope=__doc__,actions=[],phases=[],VM_calls=0,VM_field_writes=0,clocks_random_or_actor_state_replaced=False,same_Present_stream='retail-replay-state.tsv',pixels_captured=False,playback_timeout_seconds=args.playback_timeout)
    def save():
        (args.output/'progress.json').write_text(json.dumps(report,indent=2)+'\n','utf8')
    game=None
    def root():
        vm=game.pair(0x8dace4)[0];assert vm
        typ,pointer=game.pair(vm+0x30);assert typ==TABLE;return game.fields(pointer)
    def fields(name):return game.fields(root()[name][1])
    def top():
        loop=fields(b'loop');begin,n=game.pair(loop[b'env_stack'][1]+0x18)
        return (game.pair(begin+8*(n-1))if n else None,n,game.integer(loop[b'pause_count'][2]))
    def snapshot():
        menu=fields(b'menu');current,n,pause=top();title=game.fields(menu[b'title'][1]);cursor=game.instance_fields(*title[b'cursor'][:2])
        inp=root()[b'input_all'];native=game.pair(inp[1]+0x20)[0];assert game.pair(native)[0]==0x845360
        return dict(depth=n,pause=pause,top=[k.decode('ascii')for k,v in menu.items()if v[:2]==current],title_cursor=game.integer(cursor[b'val']),title_cursor_active=game.pair(cursor[b'active'])[1],keys_down=[i for i,b in enumerate(game.read(0x8daf00,256))if b&128],input_all=list(struct.unpack('<4i',game.read(native+4,16))))
    def wait(predicate,seconds=120):
        deadline=time.monotonic()+seconds;error=None
        while time.monotonic()<deadline:
            try:
                if predicate():return
            except (OSError,KeyError,ValueError,AssertionError)as e:error=repr(e)
            time.sleep(.03)
        report['last_snapshot']=snapshot();save();raise TimeoutError('Original expected phase not reached: '+str(error))
    def ready_title():
        menu=fields(b'menu');title=game.fields(menu[b'title'][1]);current,n,pause=top()
        cursor=game.instance_fields(*title[b'cursor'][:2]);graphics=fields(b'graphics');fade=graphics[b'fade_rect'][1];native=game.pair(fade+0x20)[0]
        return current==menu[b'title'][:2]and n==1 and pause==0 and title[b'Update'][:2]==title[b'UpdateMain'][:2]and game.pair(cursor[b'active'])[1]!=0 and game.read(native+0x64,1)==b'\0'
    def press(key):
        subprocess.run(['xdotool','windowfocus','--sync',report['target_x11_window']],check=True)
        def input_ready():
            s=snapshot();fade=fields(b'graphics')[b'fade_rect'][1];native=game.pair(fade+0x20)[0]
            return s['pause']==0 and not s['keys_down']and not any(s['input_all'])and game.read(native+0x64,1)==b'\0'
        wait(input_ready,20)
        before=snapshot();started=time.monotonic();ack=None;scans={'Down':208,'Up':200,'z':44}
        subprocess.run(['xdotool','keydown',key],check=True)
        try:
            while time.monotonic()-started<3:
                seen=snapshot()
                accepted=(seen['title_cursor']!=before['title_cursor'])if key in ['Down','Up']and before['top']==['title']else seen['depth']!=before['depth']or seen['pause']>before['pause']or seen['title_cursor_active']!=before['title_cursor_active']
                if accepted:ack=seen;break
                time.sleep(.002)
        finally:subprocess.run(['xdotool','keyup',key],check=True)
        wait(lambda:scans[key]not in snapshot()['keys_down']and not any(snapshot()['input_all']),5)
        report['actions'].append(dict(key=key,before=before,acknowledgement=ack,after=snapshot(),held_seconds=time.monotonic()-started));save()
        if ack is None:raise TimeoutError('Physical key not acknowledged bytarget game: '+key)
    try:
        report['initial_files']={n:sha(Path('/game',n))for n in ['th155.exe','th155.pak','th155b.pak','system.dat','score.dat','config.ini','replay/phase1.rep']};save()
        def attach_memory():
            nonlocal game
            if game is None:game=Battle()
            return ready_title()
        wait(attach_memory)
        report['phases'].append(dict(phase='title-ready',observation='polling UI only'));save()
        Path('/game/draw-capture.inject').touch();wait(lambda:Path('/game/retail-state-stream.attached').exists(),20)
        windows=subprocess.check_output(['xdotool','search','--onlyvisible','--name','Antinomy of Common Flowers'],text=True).splitlines();assert len(windows)==1
        subprocess.run(['xdotool','windowfocus','--sync',windows[0]],check=True);report['target_x11_window']=windows[0];save()
        for _ in range(12):
            value=snapshot()['title_cursor']
            if value==5:break
            press('Down'if value<5 else'Up');wait(lambda:snapshot()['title_cursor']!=value,3)
        else:raise ValueError('Original Replay title cursor not reached')
        press('z')
        def browser():
            menu=fields(b'menu');current,n,pause=top();return current==menu[b'replay_select'][:2]and n==2 and pause==0
        wait(browser,60)
        def browser_entries():
            page=game.fields(fields(b'menu')[b'replay_select'][1]);begin,n=game.pair(page[b'all'][1]+0x18);entries=[]
            for i in range(n):
                e=game.fields(game.pair(begin+8*i)[1]);pointer=e[b'name'][1]
                entries.append(dict(name=game.read(pointer+0x1c,game.pair(pointer+0x14)[0]).decode('cp932'),header_loaded=b'header'in e and e[b'header'][0]==TABLE))
            return entries
        wait(lambda:browser_entries()==[dict(name='phase1.rep',header_loaded=True)],60)
        report['browser_entries']=browser_entries();save()
        page=game.fields(fields(b'menu')[b'replay_select'][1]);begin,n=game.pair(page[b'all'][1]+0x18)
        entry=game.fields(game.pair(begin)[1]);assert entry[b'name'][0]==STRING
        pointer=entry[b'name'][1];name=game.read(pointer+0x1c,game.pair(pointer+0x14)[0]).decode('cp932');assert name=='phase1.rep'
        report['phases'].append(dict(phase='browser-selected',name=name,header_loaded=b'header'in entry and entry[b'header'][0]==TABLE));save()
        press('z')
        def playing():
            r=root();current,n,_=top();return current==r[b'vs'][:2]and n==3 and game.integer(fields(b'replay')[b'state'][2])==2
        wait(playing,60);report['phases'].append(dict(phase='actual-original-VS-playback'));save()
        start=time.monotonic();last=-1;maximum=0
        while time.monotonic()-start<args.playback_timeout:
            state=game.integer(fields(b'replay')[b'state'][2])
            if state==0 and (browser()or ready_title()):
                report['phases'].append(dict(phase='original-browser-return'if browser()else'original-title-return',elapsed_seconds=time.monotonic()-start,max_polled_count=maximum));report['passed']=True;break
            battle=fields(b'battle')
            if b'count'in battle:
                count=game.integer(battle[b'count'][2]);maximum=max(maximum,count)
                if count//600!=last:
                    last=count//600;report['last_polled_count']=count;report['last_polled_elapsed_seconds']=time.monotonic()-start;save()
            time.sleep(.02)
        else:raise TimeoutError('Original complete replay did not return')
        report['replay_file_unchanged']=sha(Path('/game/replay/phase1.rep'))==report['initial_files']['replay/phase1.rep']
        report['passed']=report['passed']and report['replay_file_unchanged'];report['observer_sha256']=sha(Path(__file__))
        save();(args.output/'report.json').write_text(json.dumps(report,indent=2)+'\n','utf8')
    except Exception as error:
        report['error']=repr(error);save();raise


if __name__=='__main__':main()
