"""Build the optional bounded ELF32 observer in the existing offline reference image."""
import hashlib,json,subprocess
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def main():
 out=ROOT/'build/native/ui-mesa-trace';out.mkdir(exist_ok=True)
 podman=Path.home()/'AppData/Local/Programs/Podman/podman.exe';image='cc7f941f1a2d'
 command=[str(podman),'run','--rm','--network=none','-v',str(ROOT/'tests')+':/src:ro','-v',str(out)+':/output:rw',image,'gcc','-m32','-shared','-fPIC','-nostdlib','-O2','-o','/output/setup-trace.so','/src/mesa_ui_setup_trace.c']
 result=subprocess.run(command,capture_output=True,timeout=60);(out/'build.log').write_bytes(result.stdout+result.stderr);result.check_returncode()
 sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
 report=dict(source_sha256=sha(ROOT/'tests/mesa_ui_setup_trace.c'),library_sha256=sha(out/'setup-trace.so'),command=command,observer_only=True,reference_abi='Mesa22.3.6 i386 LLVM15, validated by original setup/vertex/pixel captures',game_compiler_changed=False)
 (out/'build.json').write_text(json.dumps(report,indent=2)+'\n','utf8');print(json.dumps(report))
if __name__=='__main__':main()
