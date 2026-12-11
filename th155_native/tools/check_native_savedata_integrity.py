"""Compare savedata whose full typed table decodes before a zlib integrity error.

Original54cde0/433060/54c680 execute with host file/heap/VM adapters.
Not arbitrary malformed-table or full UI acceptance.
"""
import argparse,hashlib,json,struct,subprocess,zlib
from pathlib import Path
from native_practice_support import JSON_SERIALIZER
from check_native_savedata_merge import entries

ROOT=Path(__file__).resolve().parents[1]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True)
    p.add_argument('--game',type=Path,default=Path(r'D:\Touhou-project\Game\th155-1.21b'));p.add_argument('--driver',type=Path);a=p.parse_args()
    out=a.output.resolve();out.mkdir();original=a.game/'th155.exe'
    assert sha(original)=='fc6708094b53afa3c00584ecb6e9be14bbf57c2fcd568ef8017af27f8b8ee1f8'
    raw=entries(dict(value=73,nested=dict(changed=9)));packed=zlib.compress(raw)
    corrupted=packed[:-1]+bytes([packed[-1]^0xff])
    payloads=dict(valid=packed,bad_checksum=corrupted,truncated_checksum=packed[:-1])
    errors={}
    for name,data in payloads.items():
        (out/(name+'.dat')).write_bytes(struct.pack('<I',len(data))+data)
        try:zlib.decompress(data);errors[name]=False
        except zlib.error:errors[name]=True
    script=JSON_SERIALIZER+'''
local rows=[];
foreach(name in ["valid","bad_checksum","truncated_checksum","missing"]){
 local original={value=1,nested={keep=8}},native={value=1,nested={keep=8}};
 local a=RetailLoadFile(name+".dat",original),b=NativeTableHost.Load(name+".dat",native,false);
 rows.append({name=name,original_return=a,native_return=b,original=original,native=native});
}
return json(rows);
'''
    (out/'check.nut').write_bytes(script.encode('ascii'));exe=ROOT/'build/native/savedata-merge.exe'
    command=[str(exe),str(original),str(out),'check.nut','full-loader'];run=subprocess.run(command,capture_output=True,timeout=10)
    (out/'stdout.json').write_bytes(run.stdout);(out/'stderr.txt').write_bytes(run.stderr)
    rows=json.loads(run.stdout)if run.returncode==0 else[];expected=dict(value=73,nested=dict(keep=8,changed=9))
    checks=dict(process=run.returncode==0,corruption_confirmed=errors==dict(valid=False,bad_checksum=True,truncated_checksum=True),
                original_loads_complete_tables=len(rows)==4 and all(r['original_return']and r['original']==expected for r in rows[:3]),
                exact_native_values_and_returns=len(rows)==4 and all(r['native']==r['original']and r['native_return']==r['original_return']for r in rows),
                missing_file_false_preserves_defaults=len(rows)==4 and rows[-1]['original_return']==False and rows[-1]['native_return']==False and rows[-1]['original']==dict(value=1,nested=dict(keep=8)))
    if a.driver and rows:
        prod_script=script.replace('RetailLoadFile(name+".dat",original)','false').replace('return json(rows);','print("SAVEDATA_INTEGRITY "+json(rows)+"\\n");\n::AdvanceLocalBattle <- function(l,r,f){return "";};')
        (out/'battle_host.nut').write_bytes(prod_script.encode('ascii'));(out/'physical.bin').write_bytes(b'TH155INP'+struct.pack('<II',1,0)+bytes(256))
        prod=subprocess.run([str(a.driver.resolve()),str(out),str(out/'physical.bin')],capture_output=True,timeout=15)
        (out/'production-stdout.txt').write_bytes(prod.stdout);(out/'production-stderr.txt').write_bytes(prod.stderr)
        events=[json.loads(line.split(b' ',1)[1])for line in prod.stderr.splitlines()if line.startswith(b'SAVEDATA_INTEGRITY ')]
        checks['stock_executable_exact']=prod.returncode==0 and len(events)==1 and len(events[0])==len(rows)and all(x['native']==y['original']and x['native_return']==y['original_return']for x,y in zip(events[0],rows))
    report=dict(passed=all(checks.values()),scope=__doc__,checks=checks,rows=rows,exit_code=run.returncode,command=command,
                original_sha256=sha(original),source_sha256=sha(ROOT/'src/native_replay_vm.cpp'),oracle_sha256=sha(exe),verifier_sha256=sha(Path(__file__)),
                driver_sha256=sha(a.driver)if a.driver else None,inputs={p.name:sha(p)for p in out.iterdir()if p.suffix in ['.dat','.nut','.bin']})
    (out/'report.json').write_bytes((json.dumps(report,indent=2)+'\n').encode('utf8'))
    print(json.dumps(dict(passed=report['passed'],checks=checks,rows=rows,exit_code=run.returncode)));return 0 if report['passed']else 1
if __name__=='__main__':raise SystemExit(main())
