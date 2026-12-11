"""Original savedata loader+inflater+reader, valid tables with bounded suffixes.

File transport, heap and VM are host adapters; no natural UI/pixel claim.
"""
import argparse, hashlib, json, struct, subprocess, zlib
from pathlib import Path
from native_practice_support import JSON_SERIALIZER
from check_native_savedata_merge import entries

ROOT = Path(__file__).resolve().parents[1]
def sha(path): return hashlib.sha256(path.read_bytes()).hexdigest()

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--game', type=Path, default=Path(r'D:\Touhou-project\Game\th155-1.21b'))
    parser.add_argument('--driver', type=Path)
    args = parser.parse_args()
    out = args.output.resolve()
    out.mkdir()
    original = args.game / 'th155.exe'
    assert sha(original) == 'fc6708094b53afa3c00584ecb6e9be14bbf57c2fcd568ef8017af27f8b8ee1f8'
    raw = entries(dict(value=73, nested=dict(changed=9)))
    packed = zlib.compress(raw)
    wrap = lambda data: struct.pack('<I', len(data)) + data
    fixtures = {'valid': wrap(packed),
                'file_suffix': wrap(packed) + b'ignored-file-tail',
                'packed_suffix': wrap(packed + b'ignored-deflate-tail'),
                'table_suffix': wrap(zlib.compress(raw + b'ignored-table-tail'))}
    for name, data in fixtures.items(): (out / (name + '.dat')).write_bytes(data)
    script = JSON_SERIALIZER + '''
local rows=[];
foreach(name in ["valid","file_suffix","packed_suffix","table_suffix","missing"]){
 local original={value=1,nested={keep=8}},native={value=1,nested={keep=8}};
 local a=RetailLoadFile(name+".dat",original),requests=RetailReadRequests();
 local b=NativeTableHost.Load(name+".dat",native,false);
 rows.append({name=name,original_return=a,native_return=b,original=original,native=native,reads=requests});
}
return json(rows);
'''
    (out / 'check.nut').write_bytes(script.encode('ascii'))
    exe = ROOT / 'build/native/savedata-merge.exe'
    command = [str(exe), str(original), str(out), 'check.nut', 'full-loader']
    run = subprocess.run(command, capture_output=True, timeout=30)
    (out / 'stdout.json').write_bytes(run.stdout)
    (out / 'stderr.txt').write_bytes(run.stderr)
    rows = json.loads(run.stdout) if run.returncode == 0 else []
    expected = dict(value=73, nested=dict(keep=8, changed=9))
    checks = dict(process=run.returncode == 0,
                  original_valid_and_suffixes=len(rows)==5 and all(r['original_return'] and r['original']==expected for r in rows[:4]),
                  exact_native_returns=len(rows)==5 and all(r['original_return']==r['native_return'] for r in rows),
                  exact_native_values=len(rows)==5 and all(r['original']==r['native'] for r in rows),
                  original_reads_declared_plus_1024=len(rows)==5 and all(r['reads']==[4, struct.unpack_from('<I',fixtures[r['name']])[0]+1024] for r in rows[:4]),
                  missing_preserves_defaults=len(rows)==5 and rows[-1]['original_return']==False and rows[-1]['original']==dict(value=1,nested=dict(keep=8)))
    production = None
    if args.driver and rows:
        prod_script = script.replace('RetailLoadFile(name+".dat",original)', 'false').replace('RetailReadRequests()', '[]')
        prod_script = prod_script.replace('return json(rows);', 'print("SAVEDATA_SUFFIX "+json(rows)+"\\n");\n::AdvanceLocalBattle <- function(l,r,f){return "";};')
        (out/'battle_host.nut').write_bytes(prod_script.encode('ascii'))
        (out/'physical.bin').write_bytes(b'TH155INP'+struct.pack('<II',1,0)+bytes(256))
        cmd=[str(args.driver.resolve()),str(out),str(out/'physical.bin')]
        prod=subprocess.run(cmd,capture_output=True,timeout=30)
        (out/'production-stdout.txt').write_bytes(prod.stdout)
        (out/'production-stderr.txt').write_bytes(prod.stderr)
        events=[json.loads(line.split(b' ',1)[1]) for line in prod.stderr.splitlines() if line.startswith(b'SAVEDATA_SUFFIX ')]
        checks['stock_executable_values_and_returns']=prod.returncode==0 and len(events)==1 and len(events[0])==len(rows) and all(a['native']==b['original'] and a['native_return']==b['original_return'] for a,b in zip(events[0],rows))
        production=dict(command=cmd,exit_code=prod.returncode,driver_sha256=sha(args.driver))
    report=dict(passed=all(checks.values()),scope=__doc__,checks=checks,rows=rows,production=production,command=command,
                exit_code=run.returncode,original_sha256=sha(original),oracle_sha256=sha(exe),
                verifier_sha256=sha(Path(__file__)),source_sha256=sha(ROOT/'src/native_replay_vm.cpp'),
                inputs={p.name:sha(p) for p in out.iterdir() if p.suffix in ['.dat','.nut','.bin']})
    (out/'report.json').write_bytes((json.dumps(report,indent=2)+'\n').encode('utf8'))
    print(json.dumps(dict(passed=report['passed'],checks=checks,exit_code=run.returncode,rows=rows)))
    return 0 if report['passed'] else 1

if __name__=='__main__': raise SystemExit(main())
