"""Link two observation-only units with the existing pinned headless objects."""
import hashlib,json,subprocess
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 out=ROOT/'build/native/ui-rng-trace'
 base=ROOT/'build/delivery/headless.rsp'
 objects=[Path(row.strip().strip('"')) for row in base.read_text('utf8').splitlines()if row.strip()]
 assert all(p.is_file()for p in objects),'Build the current delivery objects first.'
 selected=[p for p in objects if p.stem.endswith('-battle_runtime')];assert len(selected)==1
 objects=[out/'battle-runtime.obj'if p==selected[0]else p for p in objects]+[out/'input.obj']
 rsp=out/'objects.rsp';rsp.write_text('\n'.join('"'+str(p)+'"'for p in objects)+'\n','utf8')
 command=['link','/nologo','/out:'+str(out/'input-trace.exe'),'/map:'+str(out/'input-trace.map'),'@'+str(rsp),'winmm.lib','/nodefaultlib:OLDNAMES']
 subprocess.run(command,check=True)
 files=['src/effect_random.h','src/battle_runtime.cpp','tests/native_input_session.cpp','tests/effect_random_trace.h']
 report=dict(scope=__doc__,compiler='VS2015 Update3 190024210 x86',floating_point='strict; shared EPA object retains its existing fast setting',observational_only=True,parallel_dispatch_preserved=True,source_sha256={n:sha(ROOT/n)for n in files},objects={str(p.relative_to(ROOT)):sha(p)for p in objects},executable_sha256=sha(out/'input-trace.exe'))
 (out/'build.json').write_text(json.dumps(report,indent=2)+'\n','utf8')
if __name__=='__main__':main()
