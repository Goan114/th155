"""Bind current CPU bytecode and bounded physical practice execution.

This qualifies current loading/driving, never complete retail AI trajectories.
"""
import argparse,hashlib,json,re
from pathlib import Path
from actor_sprites import GameResources

ROOT=Path(__file__).resolve().parents[1]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def read(p):return json.loads(p.read_text('utf8'))

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for n in ['game','producer','output']:p.add_argument('--'+n,type=Path,required=True)
    p.add_argument('--assets',type=Path,default=ROOT/'build/prepared-resources')
    p.add_argument('--driver',type=Path,default=ROOT/'bin/th155-input.exe')
    a=p.parse_args();r=read(a.producer/'report.json');plan=read(a.producer/'plan.json')
    states=read(a.producer/'states.json');samples=read(a.producer/'settings-samples.json')
    mapping={}
    for name in ['actor-definitions.nut','native-extra-actor-scripts.nut']:
        literals=[bytes.fromhex(x.replace('\\x','')).decode('utf8')for x in re.findall(r'"((?:\\x[0-9a-f]{2})+)"',(a.assets/name).read_text('ascii'))]
        for x,y in zip(literals,literals[1:]):
            if x.endswith('.nut')and y.endswith('.bin'):mapping[x]=y.lstrip('/')
    game=GameResources(a.game);bindings=[]
    for source,file in mapping.items():
        if source.endswith('_com.nut')or source.endswith('/com_function.nut')or source.endswith('/com_boss.nut'):
            raw=game.read(source);bindings.append(dict(source=source,file=file,sha256=hashlib.sha256(raw).hexdigest(),exact=(a.assets/file).read_bytes()==raw))
    rows=[]
    for sample in samples:
        name=sample['name'];value=sample['expected'];reset=sample['reset'];cfg=reset['config'];end=reset['frame']
        points=[v for v in states if end-108<=v['frame']<=end and v['scene']=='battle']
        actors=[v['teams'][1]['actor']for v in points];cpu=cfg['player2']==3
        motions=sorted({v['motion']for v in actors});positions={(v['x'],v['y'])for v in actors}
        checks=dict(enough_samples=len(actors)>=8,cpu_dispatch=bool(actors)and all(v['cpuState']==cpu for v in actors))
        if cpu:
            checks.update(level_applied=all(v['com_difficulty']==cfg['difficulty']and v['com_level']==[0,33,66,100][cfg['difficulty']]for v in actors),actually_moved_or_acted=len(positions)>2 and len(motions)>1)
        else:checks['idle_after_shutdown']=bool(actors)and motions==[0]and len(positions)==1
        rows.append(dict(name=name,value=value,cpu=cpu,samples=len(actors),motions=motions,positions=len(positions),checks=checks,passed=all(checks.values())))
    checks=dict(current_tuple=sha(a.driver)==plan['driver_sha256']and sha(a.assets/'manifest.json')==plan['manifest_sha256'],
                producer_bound=r['passed']and r['plan_sha256']==sha(a.producer/'plan.json')and r['physical_sha256']==sha(a.producer/'physical.bin'),
                source_bindings=len(bindings)==21 and all(v['exact']for v in bindings),
                exact_requests=[(v['name'],v['expected'])for v in samples]==[('player2',3),('difficulty',3),('player2',0)],
                actual_runtime=len(rows)==3 and all(v['passed']for v in rows),final_title=bool(states)and states[-1]['scene']=='title')
    result=dict(passed=all(checks.values()),scope=__doc__,checks=checks,completed=sum(v['passed']for v in rows),total=3,rows=rows,bindings=bindings,
                driver_sha256=sha(a.driver),manifest_sha256=sha(a.assets/'manifest.json'),retail_exe_sha256=sha(a.game/'th155.exe'),
                plan_sha256=sha(a.producer/'plan.json'),verifier_sha256=sha(Path(__file__)),
                original_full_AI_state_accepted=False,same_original_Present_accepted=False,pixels_accepted=False,
                remaining='All-roster and complete original AI trajectories. Other difficulty choices reuse historical6/6 evidence, not new current-tuple acceptance.')
    a.output.write_text(json.dumps(result,indent=2)+'\n','utf8');print(json.dumps({k:result[k]for k in ['passed','completed','total','checks']}));return 0 if result['passed']else 1
if __name__=='__main__':raise SystemExit(main())
