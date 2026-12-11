"""Cold natural browser probes for owned malformed replay files; no outcome writes."""
import argparse,hashlib,json,re,shutil,struct,subprocess
from pathlib import Path
from native_replay_workspace import Lease
from replay_info import read_tracks
ROOT=Path(__file__).resolve().parents[1]
PROBE=br'''
local boundaryAdvance=AdvanceLocalBattle,boundaryFrame=0,boundaryLast="",boundaryCount=-1;
local boundaryLoad=NativeReplayHost.Load,boundaryBegin=NativeReplayHost.BeginPlay;
NativeReplayHost.Load=function(h,path,version){local result=boundaryLoad(h,path,version);
 print(format("BOUNDARY_LOAD %d %s\n",boundaryFrame,typeof result));return result;};
NativeReplayHost.BeginPlay=function(h,slot){print(format("BOUNDARY_BEGIN %d %d\n",boundaryFrame,slot));return boundaryBegin(h,slot);};
::AdvanceLocalBattle=function(l,r,f){Now+=16;++boundaryFrame;local packet=boundaryAdvance(l,r,f);
 local top=loop.GetCurrentScene(),scene=top==vs?"battle":"other";
 foreach(name in ["title","replay_select"])if(name in menu && top==menu[name])scene=name;
 if(scene!=boundaryLast || boundaryFrame==BOUNDARY_LAST){boundaryLast=scene;
  print(format("BOUNDARY_SCENE %d %s %d\n",boundaryFrame,scene,replay.GetState()));}
 if(scene=="battle" && battle.team.len()==2 && battle.count!=boundaryCount){boundaryCount=battle.count;
  foreach(side,t in battle.team){local a=t.current;
   print(format("BOUNDARY_STATE %d %d %d %d %d %.9g %.9g %d %d\n",boundaryFrame,battle.count,side,t.life,t.sp,a.x,a.y,a.motion,a.keyTake));}}
 return BOUNDARY_DRAW?packet:format("BOUNDARY_STEP %d",boundaryFrame);
};
'''

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for name in ['assets','driver','fixture','replay','physical','output']:
        p.add_argument('--'+name,type=Path,required=True)
    p.add_argument('--gpu',action='store_true')
    a=p.parse_args();out=a.output.resolve();out.mkdir();(out/'inputs').mkdir()
    sha=lambda path:hashlib.sha256(path.read_bytes()).hexdigest()
    raw=a.replay.read_bytes();_,tracks=read_tracks(raw);assert len(tracks)==2
    section=struct.unpack_from('<I',raw,9)[0];end=13+section;packed=struct.unpack_from('<I',raw,end+4)[0]
    files=dict(valid=raw,one_track=raw[:end]+struct.pack('<I',1)+raw[end+4:end+12+packed],
        truncated_body=raw[:-8],header_only=raw[:end])
    physical=a.physical.read_bytes();frames,pads=struct.unpack_from('<II',physical,8)
    assert physical[:8]==b'TH155INP'and len(physical)==16+frames*(256+64*pads)
    (out/'physical.bin').write_bytes(physical);(out/'verifier.py').write_bytes(Path(__file__).read_bytes())
    entry=(b'::Now <- 1000;NativeWindowHost.TimeMS <- function(){return Now;};NativeWindowHost.SleepMS <- function(ms){Now+=ms;};\n'
        +(a.assets/'battle_host.nut').read_bytes()+PROBE.replace(b'BOUNDARY_LAST',str(frames).encode()).replace(b'BOUNDARY_DRAW',str(a.gpu).lower().encode()))
    (out/'entry.nut').write_bytes(entry);results=[]
    lease=Lease(ROOT/'sandbox/replay-worker',a.assets)
    try:
        bank=lease.bank
        for name,data in files.items():
            folder=out/name;folder.mkdir();replay=out/'inputs'/(name+'.rep');replay.write_bytes(data)
            shutil.copyfile(replay,bank/'replay/phase1.rep')
            for pref in ['system.dat','score.dat']:shutil.copyfile(a.fixture/pref,bank/pref)
            (bank/'battle_host.nut').write_bytes(entry)
            command=[str(a.driver.resolve()),str(bank)]
            command+=['--offscreen','--physical-inputs',str(out/'physical.bin'),'--frames',str(frames),'--render-every','120']if a.gpu else[str(out/'physical.bin')]
            run=subprocess.run(command,capture_output=True,timeout=90)
            (folder/'stdout.txt').write_bytes(run.stdout);(folder/'stderr.txt').write_bytes(run.stderr)
            text=run.stderr.decode('cp932',errors='replace')
            states=[s.removeprefix('BOUNDARY_STATE ')for s in text.splitlines()if s.startswith('BOUNDARY_STATE ')]
            (folder/'states.tsv').write_text('\n'.join(states)+'\n','ascii')
            row=dict(case=name,exit_code=run.returncode,events=[s for s in text.splitlines()if s.startswith('BOUNDARY_')and not s.startswith('BOUNDARY_STATE ')],
                errors=re.findall(r'AN ERROR HAS OCCUR(?:E|RE)D \[([^\r\n]*)\]',text),replay_sha256=sha(replay))
            if a.gpu and run.returncode==0:row['graphics']=json.loads(run.stdout)
            results.append(row);print(json.dumps(row),flush=True)
    finally:lease.close()
    result=dict(scope=__doc__,cases=results,driver_sha256=sha(a.driver),manifest_sha256=sha(a.assets/'manifest.json'),
        physical_sha256=sha(out/'physical.bin'),verifier_sha256=sha(Path(__file__)),full_resource_copies=0,original_process_compared=False)
    (out/'report.json').write_text(json.dumps(result,indent=2)+'\n','utf8')

if __name__=='__main__':
    main()
