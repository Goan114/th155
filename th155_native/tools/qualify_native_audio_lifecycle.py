"""Qualify captured natural audio switching separately from muted device probes."""
import argparse,hashlib,json
from pathlib import Path

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for n in ['mixed','repeated','devices','output']:
        p.add_argument('--'+n,type=Path,required=True)
    a=p.parse_args();proofs={};checks={};observations={}
    def read(path):
        raw=path.read_bytes();proofs[str(path)]=hashlib.sha256(raw).hexdigest();return json.loads(raw)
    for name,folder in [('mixed',a.mixed),('repeated',a.repeated)]:
        report=read(folder/'report.json');assert report['passed']and report['audio_observed']
        plan=read(folder/'plan.json')
        assert report['plan_sha256']==proofs[str(folder/'plan.json')]
        assert hashlib.sha256((folder/'verifier.py').read_bytes()).hexdigest()==report['verifier_sha256']
        assert hashlib.sha256((folder/'entry.nut').read_bytes()).hexdigest()==plan['entry_sha256']
        rows=report['audio_rows'];idle=[r for r in rows if r[0]=='idle'];playing=[r for r in rows if r[0]=='playing']
        checks[name+'_natural_checkpoints']=len(idle)==4 and len(playing)==3 and [int(r[1])for r in idle]==list(range(4))
        checks[name+'_menu_BGM_restored']=len(idle)==4 and all(r[8:10]==idle[0][8:10]and r[10:12]==['1','-']for r in idle)
        checks[name+'_actual_BGM_switch']=len(playing)==3 and all(r[9]!=idle[0][9]for r in playing)
        checks[name+'_prior_music_instances_released']=all(r[13]=='1'for r in idle)and [r[12]for r in idle]==['1','3','5','7']
        checks[name+'_SE_dispatched']=int(idle[-1][4])>int(idle[0][4])and int(idle[-1][5])>int(idle[0][5])
        if name=='repeated':
            assert len(set(plan['replay_sha256']))==1
            checks['repeated_idle_players_stable']=len({r[3]for r in idle[1:]})==1
        observations[name]=rows
    device=read(a.devices/'report.json');music=device['music'];se=device['se']
    checks['muted_SE_play']=se['device_active']and se['muted_device_probe']and se['starts']==2
    checks['muted_music_loop_pause_resume']=music['device_muted']and music['observed_loops']>0 and music['refills_before_pause']==music['refills_while_paused']and music['refills_after_resume']>music['refills_while_paused']
    checks['muted_fade_release']=music['released_background_fade_completed']and music['offscreen_released_fade_clip']
    result=dict(passed=all(checks.values()),checks=checks,observations=observations,proofs=proofs,
        scope=__doc__,original_PCM_or_clock_compared=False,
        verifier_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest())
    with a.output.open('x',encoding='utf8')as f:f.write(json.dumps(result,indent=2)+'\n')
    print(json.dumps(dict(passed=result['passed'],checks=checks)));return 0 if result['passed']else 1

if __name__=='__main__':
    raise SystemExit(main())
