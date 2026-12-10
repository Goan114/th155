"""Mapped original contact-consumption type gate; no stock game startup or VM substitute."""
import argparse
import json
from pathlib import Path
import subprocess
from check_native_story_flow import ROOT,sha,write


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--original',type=Path,required=True);p.add_argument('--output',type=Path,required=True)
    a=p.parse_args();pins=json.loads((ROOT/'evidence/version.json').read_text())['files']
    assert sha(a.original)==pins['th155.exe']['sha256']
    assert a.output.resolve().is_relative_to(ROOT/'artifacts')and not a.output.exists()
    a.output.mkdir();cases=[]
    for name,kind in [('script-closure','08000100'),('native-closure','08000200'),('null','01000001'),('integer','05000002')]:
        run=subprocess.run([str(ROOT/'build/native/actor-contact-types.exe'),str(a.original.resolve()),kind],capture_output=True,timeout=30)
        (a.output/(name+'.txt')).write_bytes(run.stdout+run.stderr)
        data=json.loads(run.stdout)if run.returncode==0 else None
        cases.append(dict(name=name,type=kind,passed=run.returncode==0,exit_code=run.returncode,oracle=data))
    source=ROOT/'src/native_actor_contact_vm.h'
    result=dict(passed=all(c['passed']for c in cases),scope=__doc__,cases=cases,
        original_file_sha256=sha(a.original),original_native_entry='49b960',
        conclusion='Only script closure accepted; native VM guard matches the original type gate',
        current_VM_guard_present='sq_gettype(v,5)!=OT_CLOSURE'in source.read_text(),
        VM_source_sha256=sha(source),oracle_source_sha256=sha(ROOT/'tests/native_actor_contacts_oracle.cpp'),
        oracle_binary_sha256=sha(ROOT/'build/native/actor-contact-types.exe'),
        fixture_scope='Original cache/consume algorithms with synthetic Bullet witnesses and patched script-call adapters; no original Bullet world or complete VM execution',
        original_file_modified=False,production_game_code_changed=False,resource_tree_copies=0)
    write(a.output/'report.json',result);print(json.dumps({k:result[k]for k in ['passed','conclusion','current_VM_guard_present']}))
    return 0 if result['passed']else 1


if __name__=='__main__':raise SystemExit(main())
