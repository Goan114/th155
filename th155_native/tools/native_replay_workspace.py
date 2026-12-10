"""Reuse immutable replay resources, keeping cold processes and per-run evidence.

The reusable bank is private test infrastructure, never a captured battle state.
Only the declared preference/score profile and generated boot script are reset.
"""
import argparse,hashlib,json,msvcrt,os,shutil
from pathlib import Path
from check_native_story_flow import ROOT,sha,write

PRIVATE={'battle_host.nut','native-session.nut','system.dat','score.dat','config.ini'}


def refresh_bank(assets,bank,history):
    """Replace changed immutable files and retain the previous changed subset."""
    before=(bank/'manifest.json').read_bytes();old=json.loads(before);after=(assets/'manifest.json').read_bytes();new=json.loads(after)
    assert set(old)<=set(new),'Resource removal requires a separate reviewed migration'
    changed=[n for n,h in new.items()if old.get(n)!=h]
    assert not set(changed)&PRIVATE,'Mutable session files are not resource migrations'
    version=hashlib.sha256(before).hexdigest();archive=history/version
    if changed:archive.mkdir(parents=True,exist_ok=True)
    for n in changed:
        assert Path(n).name==n and sha(assets/n)==new[n],n
        dst=bank/n
        if n in old:
            assert sha(dst)==old[n],n
            saved=archive/n
            if not saved.exists():os.link(dst,saved)
            assert sha(saved)==old[n]
        else:assert not dst.exists(),n
        temporary=bank/(n+'.refresh.tmp');os.link(assets/n,temporary);temporary.replace(dst)
    if changed:
        (archive/'manifest.json').write_bytes(before)
        temporary=bank/'manifest.json.refresh.tmp';temporary.write_bytes(after);temporary.replace(bank/'manifest.json')
    return dict(previous_manifest_sha256=version,manifest_sha256=sha(assets/'manifest.json'),changed=changed,archive=str(archive),full_resource_copy=False,private_files_changed=False)


def prepare(assets,output):
    assets=assets.resolve();output=output.resolve()
    assert output.is_relative_to(ROOT/'sandbox')and not output.exists()
    manifest=json.loads((assets/'manifest.json').read_text('utf8'))
    assert all(sha(assets/name)==pin for name,pin in manifest.items())
    output.mkdir();bank=output/'assets';bank.mkdir()
    for name in [*manifest,'manifest.json','effects.bin','circles.bin']:
        if name not in PRIVATE:os.link(assets/name,bank/name)
    shutil.copyfile(assets/'native-session.nut',bank/'native-session.nut')
    write(output/'plan.json',dict(scope=__doc__,source_assets=str(assets),manifest_sha256=sha(assets/'manifest.json'),private_files=sorted(PRIVATE),immutable_resource_files=len(manifest),ready=True))
    (output/'prepare.py').write_bytes(Path(__file__).read_bytes())


class Lease:
    """A Windows process lock excludes concurrent use of one private bank."""
    def __init__(self,path,assets):
        self.root=path.resolve();self.assets=assets.resolve();self.closed=False
        assert self.root.is_relative_to(ROOT/'sandbox')
        self.lock=(self.root/'lease.lock').open('a+b')
        self.lock.seek(0,2)
        if not self.lock.tell():self.lock.write(b'0');self.lock.flush()
        self.lock.seek(0);msvcrt.locking(self.lock.fileno(),msvcrt.LK_NBLCK,1)
        self.plan=json.loads((self.root/'plan.json').read_text('utf8'));self.bank=self.root/'assets'
        assert self.plan['ready']
        assert self.plan['manifest_sha256']==sha(assets/'manifest.json')==sha(self.bank/'manifest.json')
        assert sorted(self.plan['private_files'])==sorted(PRIVATE)
        shutil.copyfile(assets/'native-session.nut',self.bank/'native-session.nut')
        (self.bank/'replay').mkdir(exist_ok=True)
        assert all(p.name=='phase1.rep'and p.is_file()for p in(self.bank/'replay').iterdir()),'Unexpected files in private replay workspace; retained for audit'

    def archive(self,output,replay,fixture,policy):
        # These snapshots never link mutable worker files into prior captures.
        snapshot=output/'assets';snapshot.mkdir();(snapshot/'replay').mkdir()
        shutil.copyfile(replay,snapshot/'replay/phase1.rep')
        (output/'fixture').mkdir()
        for name in ['system.dat','score.dat']:shutil.copyfile(fixture/name,output/'fixture'/name)
        if policy:
            for name in [policy['loaded_file'].lstrip('/'),'086d0345.bin','battle-end.bin']+([policy['recorder_file']]if 'recorder_file'in policy else[]):
                os.link(self.bank/name,snapshot/name)
        write(output/'workspace.json',dict(workspace=str(self.root),workspace_plan_sha256=sha(self.root/'plan.json'),source_assets=str(self.assets),cache_source_assets=self.plan['source_assets'],manifest_sha256=self.plan['manifest_sha256'],full_resource_copy=False,cold_process_per_run=True,battle_state_restored=False,private_profile_sha256={n:sha(output/'fixture'/n)for n in ['system.dat','score.dat']},replay_sha256=sha(snapshot/'replay/phase1.rep')))

    def close(self):
        if not self.closed:
            self.closed=True;self.lock.seek(0);msvcrt.locking(self.lock.fileno(),msvcrt.LK_UNLCK,1);self.lock.close()


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--assets',type=Path,required=True);p.add_argument('--output',type=Path,required=True)
    p.add_argument('--refresh',action='store_true')
    a=p.parse_args()
    if a.refresh:
        root=a.output.resolve();assert root.is_relative_to(ROOT/'sandbox')
        with(root/'lease.lock').open('r+b')as lock:
            msvcrt.locking(lock.fileno(),msvcrt.LK_NBLCK,1)
            plan=json.loads((root/'plan.json').read_text());assert sha(root/'assets/manifest.json')==plan['manifest_sha256']
            report=refresh_bank(a.assets,root/'assets',root/'resource-history');plan.update(manifest_sha256=report['manifest_sha256'],source_assets=str(a.assets.resolve()))
            write(root/'plan.json',plan);write(root/'resource-refresh.json',report)
            msvcrt.locking(lock.fileno(),msvcrt.LK_UNLCK,1)
        print(json.dumps(report));return
    prepare(a.assets,a.output);print(json.dumps(dict(prepared=str(a.output),manifest_sha256=sha(a.assets/'manifest.json'))))


if __name__=='__main__':main()
