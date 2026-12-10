"""STORY difficulty confirmation/opening and explicit stage/spell selection branches.

Uses a delivered physical boot prefix, never its damage wrapper or battle state.
This is opening coverage, not full routes or natural OD prerequisites.
"""
import argparse
import ast
import json
from pathlib import Path
import shutil
import struct
import subprocess

from check_native_story_flow import ROOT,sha,write
from check_native_table import decode,data_only
from native_practice_support import JSON_SERIALIZER
from native_replay_workspace import Lease,prepare

PROBE=r'''
local frame=0,advance=AdvanceLocalBattle,serialize=FontRenderPacket;
::FontRenderPacket=function(){return MODE_GPU && frame%120==0?serialize():"[]";};
::AdvanceLocalBattle=function(l,r,f){++frame;Now+=16;local packet=advance(l,r,f);
 if(frame==493){local t=menu.title;
  print("MODE_DIFFICULTY "+json({frame=frame,items=t.cursor_difficulty.item_num,cursor=t.cursor_difficulty.val,
   active=t.Update==t.UpdateDifficulty,saved=config.difficulty.story})+"\n");}
 if(frame%60==0 && "story"in getroottable() && "name"in story && story.name!=null && loop.env_stack.find(story)!=null){
  local s={frame=frame,name=story.name,difficulty=story.difficulty,stage=story.stage,spell=story.spell,talk=talk.is_active,depth=loop.env_stack.len()};
  if("team"in battle && battle.team!=null && battle.team.len()==2){s.state <- battle.state;s.count <- battle.count;
   s.players <- [battle.team[0].master_name,battle.team[1].master_name];s.player_spell_id <- battle.team[0].master.spellcard.id;}
  print("MODE_STORY "+json(s)+"\n");
 }
 return MODE_GPU?packet:format("MODE_STEP %d",frame);
};
'''


def read(p):return json.loads(p.read_text('utf8'))


def inputs(tape,fixture,target,wrap=False,stage=0,spell=0):
    raw=tape.read_bytes();assert raw[:8]==b'TH155INP'and struct.unpack_from('<I',raw,12)[0]==0
    assert struct.unpack_from('<I',raw,8)[0]>=891 and len(raw)==16+struct.unpack_from('<I',raw,8)[0]*256
    # Keep only the known delivered boot/title confirmations. Select first
    # available route/stage/spell by ordinary neutral confirmations.
    rows=[bytes(256)for _ in range(3600)]
    for i in [150,450,496,647,693,739,890]:rows[i]=raw[16+i*256:16+(i+1)*256]
    system=data_only(decode(fixture/'system.dat'));old=system[b'difficulty'][b'story'];keyboard=system[b'input'][b'key'][0]
    assert [keyboard[n]for n in [b'b0',b'up',b'down']]==[44,200,208],'Delivered boot prefix requires the declared keyboard profile'
    if wrap:keys=[keyboard[b'down']]*4
    else:keys=[keyboard[b'down']if target>old else keyboard[b'up']]*abs(target-old)
    for i,key in enumerate(keys):
        row=bytearray(256);row[key]=128;rows[457+8*i]=bytes(row)
    for count,first in [(stage,657),(spell,703)]:
        for i in range(count):
            row=bytearray(256);row[keyboard[b'down']]=128;rows[first+6*i]=bytes(row)
    for i in range(950,len(rows),60):
        row=bytearray(256);row[keyboard[b'b0']]=128;rows[i]=bytes(row)
    return b'TH155INP'+struct.pack('<II',len(rows),0)+b''.join(rows)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for n in ['assets','driver','fixture','od-fixture','boot-tape','output']:p.add_argument('--'+n,type=Path,required=True)
    p.add_argument('--workspace',type=Path,default=ROOT/'sandbox/replay-worker')
    p.add_argument('--producer',type=Path,help='Replay a completed input run, preserving its exact physical inputs.')
    p.add_argument('--gpu',action='store_true')
    p.add_argument('--selection-plan',type=Path,help='Explicit Reimu difficulty/stage/spell choices with optional unlocked test profile.')
    a=p.parse_args();assert not a.gpu or a.producer
    assert a.output.resolve().is_relative_to(ROOT/'artifacts')and not a.output.exists()
    a.output.mkdir();(a.output/'verifier.py').write_bytes(Path(__file__).read_bytes())
    if not a.workspace.exists():prepare(a.assets,a.workspace)
    lease=Lease(a.workspace,a.assets);cases=[]
    try:
        requests=read(a.selection_plan)if a.selection_plan else[dict(id=str(d),difficulty=d,stage=0,spell=0,unlocked=d==4,wrap=d==1)for d in range(5)]
        probe=PROBE
        if a.producer:
            frozen=ast.parse((a.producer/'verifier.py').read_text('utf8'))
            probe=next(ast.literal_eval(n.value)for n in frozen.body if isinstance(n,ast.Assign)and any(isinstance(t,ast.Name)and t.id=='PROBE'for t in n.targets))
        for request in requests:
            difficulty=request['difficulty'];stage=request['stage'];spell=request['spell'];label=request['id']
            assert 0<=difficulty<=4 and 0<=stage<=3 and 0<=spell<=2 and label.replace('-','').isalnum()
            out=a.output/label;out.mkdir();fixture=a.od_fixture if request.get('unlocked')else a.fixture
            pins={n:sha(fixture/n)for n in ['system.dat','score.dat']}
            score=data_only(decode(fixture/'score.dat'))
            selector_items=5 if score[b'story'][b'jyoon'][b'ed']else 4
            unlocked_stage=score[b'story'][b'reimu'][b'stage_overdrive'if difficulty==4 else b'stage']
            assert difficulty<selector_items and stage<=max(0,unlocked_stage)
            for n in pins:shutil.copyfile(fixture/n,lease.bank/n)
            physical=out/'physical.bin'
            if a.producer:
                baseline=a.producer/label;bp=read(baseline/'plan.json');br=read(baseline/'report.json')
                assert br['passed']and bp['fixture_sha256']==pins and bp['manifest_sha256']==sha(a.assets/'manifest.json')
                assert bp['difficulty']==difficulty
                if 'request'in bp:assert bp['request']==request
                assert sha(baseline/'physical.bin')==br['physical_sha256'];shutil.copyfile(baseline/'physical.bin',physical)
            else:physical.write_bytes(inputs(a.boot_tape,fixture,difficulty,wrap=request.get('wrap',False),stage=stage,spell=spell))
            entry=(b'::Now <- 1000;NativeWindowHost.TimeMS <- function(){return Now;};NativeWindowHost.SleepMS <- function(ms){Now+=ms;};\n'
                +(a.assets/'battle_host.nut').read_bytes()+JSON_SERIALIZER.encode('ascii')+probe.replace('MODE_GPU',str(a.gpu).lower()).encode('ascii'))
            (out/'entry.nut').write_bytes(entry);(lease.bank/'battle_host.nut').write_bytes(entry)
            plan=dict(difficulty=difficulty,fixture=str(fixture),fixture_sha256=pins,OD_edited_test_profile=difficulty==4,
                request=request,edited_profile_used=bool(request.get('unlocked')),
                natural_OD_unlock_accepted=False,driver_sha256=sha(a.driver),manifest_sha256=sha(a.assets/'manifest.json'),
                boot_tape_sha256=sha(a.boot_tape),physical_sha256=sha(physical),entry_sha256=sha(out/'entry.nut'),full_resource_copy=False,
                actor_state_outcome_or_scene_writes=False,boot_damage_wrapper_used=False)
            write(out/'plan.json',plan)
            command=[str(a.driver.resolve()),str(lease.bank.resolve())]
            command+=['--offscreen','--physical-inputs',str(physical.resolve()),'--frames','3600','--render-every','120']if a.gpu else[str(physical.resolve())]
            with(out/'stdout.txt').open('wb')as stdout,(out/'stderr.txt').open('wb')as stderr:
                run=subprocess.run(command,stdout=stdout,stderr=stderr,timeout=90)
            text=(out/'stderr.txt').read_text('cp932',errors='replace');lines=text.splitlines()
            snapshots={n:[json.loads(l[len('MODE_'+n+' '):])for l in lines if l.startswith('MODE_'+n+' ')]for n in ['DIFFICULTY','STORY']}
            window=json.loads((out/'stdout.txt').read_text('ascii'))if a.gpu and run.returncode==0 else None
            checks=dict(exit_zero=run.returncode==0,no_VM_error='AN ERROR HAS OCCUR'not in text,
                all_updates=bool(window and window['updates']==3600)if a.gpu else len((out/'stdout.txt').read_bytes().splitlines())==3600,
                difficulty_cursor=snapshots['DIFFICULTY']==[dict(frame=493,items=selector_items,cursor=difficulty,active=True,saved=data_only(decode(fixture/'system.dat'))[b'difficulty'][b'story'])],
                chosen_story_difficulty=bool(snapshots['STORY'])and all(s['difficulty']==difficulty and s['name']=='reimu'and s['stage']==stage and s.get('spell',0)==spell for s in snapshots['STORY']),
                actual_fight=any(s.get('state')==8 and s.get('count',0)>30 for s in snapshots['STORY']),
                fixture_unchanged=all(sha(fixture/n)==h for n,h in pins.items()))
            if 'player_spell_id'in probe:checks['actual_player_spell']=any(s.get('player_spell_id')==spell for s in snapshots['STORY'])
            if a.gpu:
                checks['frozen_state_trajectory']=snapshots==br['snapshots'];checks['no_missing_draw_channels']=bool(window and window['frames_with_missing_visuals']==0)
            report=dict(passed=all(checks.values()),checks=checks,snapshots=snapshots,window=window,exit_code=run.returncode,
                physical_sha256=sha(physical),plan_sha256=sha(out/'plan.json'),player_spell_probe_present='player_spell_id'in probe,whole_route_complete=False,original_dynamic_or_pixels_compared=False)
            write(out/'report.json',report);cases.append(dict(request=request,difficulty=difficulty,passed=report['passed'],checks=checks,report_sha256=sha(out/'report.json')))
    finally:lease.close()
    report=dict(passed=all(c['passed']for c in cases),cases=cases,completed=sum(c['passed']for c in cases),total=len(requests),
        scope=__doc__,GPU=a.gpu,natural_OD_prerequisites_complete=False,whole_route_complete=False)
    write(a.output/'report.json',report);print(json.dumps(report));return 0 if report['passed']else 1


if __name__=='__main__':raise SystemExit(main())
