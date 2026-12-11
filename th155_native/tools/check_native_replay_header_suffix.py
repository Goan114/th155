"""Original5692a0 header read plus433060 inflate and54c680 metadata decode.

Host file transport, heap and VM; not full original enumeration or gameplay.
"""
import argparse,hashlib,json,struct,subprocess,zlib
from pathlib import Path
from native_practice_support import JSON_SERIALIZER
from check_native_savedata_merge import entries
from replay_info import read_tracks

ROOT=Path(__file__).resolve().parents[1]
def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--output',type=Path,required=True)
    p.add_argument('--driver',type=Path)
    p.add_argument('--game',type=Path,default=Path(r'D:\Touhou-project\Game\th155-1.21b'))
    a=p.parse_args();out=a.output.resolve();out.mkdir()
    original=a.game/'th155.exe'
    assert sha(original)=='fc6708094b53afa3c00584ecb6e9be14bbf57c2fcd568ef8017af27f8b8ee1f8'
    raw=entries(dict(seed=155,game_mode=1))
    def header(data,suffix=b'',expanded=0):
        packed=zlib.compress(data)
        section=struct.pack('<II',len(packed),len(data)+expanded)+packed+suffix
        return b'TFRP\0'+struct.pack('<II',1551210,len(section))+section+struct.pack('<I',0)
    fixtures=dict(valid=header(raw),section_suffix=header(raw,b'ignored-section-tail'),metadata_suffix=header(raw+b'ignored-table-tail'),larger_decode_buffer=header(raw,expanded=16))
    invalid=bytearray(fixtures['valid']);invalid[0]=0
    fixtures['wrong_magic']=bytes(invalid)
    fixtures['wrong_version']=fixtures['valid'][:5]+struct.pack('<I',1551211)+fixtures['valid'][9:]
    for name,data in fixtures.items():(out/(name+'.rep')).write_bytes(data)
    script=JSON_SERIALIZER+'''
local rows=[];
foreach(name in ["valid","section_suffix","metadata_suffix","larger_decode_buffer","wrong_magic","wrong_version","missing"]){
 local original=RetailReplayHeader(name+".rep",1551210),native=NativeReplayHost.Header(name+".rep",1551210);
 local recorder=NativeReplayHost.Create(),loaded=NativeReplayHost.Load(recorder,name+".rep",1551210);
 local headers=[];NativeReplayHost.EnumReplayHeaders(".","^"+name+"\\\\.rep$",1551210,headers);
 rows.append({name=name,original=original,native=native,load=loaded,enum_count=headers.len(),enum_value=headers.len()?headers[0]:null});
}
return json(rows);
'''
    (out/'check.nut').write_bytes(script.encode('ascii'))
    exe=ROOT/'build/native/savedata-merge.exe'
    command=[str(exe),str(original),str(out),'check.nut','full-loader']
    run=subprocess.run(command,capture_output=True,timeout=30)
    (out/'stdout.json').write_bytes(run.stdout);(out/'stderr.txt').write_bytes(run.stderr)
    rows=json.loads(run.stdout)if run.returncode==0 else []
    expected=dict(seed=155,game_mode=1)
    checks=dict(process=run.returncode==0,original_valid_variants=len(rows)==7 and all(r['original']==expected for r in rows[:4]),
                original_rejects_magic_version_missing=len(rows)==7 and all(r['original']is None for r in rows[4:]),
                native_headers_match=len(rows)==7 and all(r['native']==r['original']for r in rows),
                native_full_load_metadata_matches=len(rows)==7 and all(r['load']==r['original']for r in rows),
                native_enumeration_matches=len(rows)==7 and all(r['enum_count']==(1 if r['original']else 0)and(r['enum_value']==dict(r['original'],filename=r['name']+'.rep')if r['original']else r['enum_value']is None)for r in rows))
    parsed=[]
    for row in rows:
        if row['name']=='missing':continue
        try:
            info,tracks=read_tracks(fixtures[row['name']]);parsed.append(info==row['original']and tracks==[])
        except ValueError:parsed.append(row['original']is None)
    checks['python_parser_matches_original']=len(parsed)==6 and all(parsed)
    if a.driver and rows:
        prod_script=script.replace('RetailReplayHeader(name+".rep",1551210)','null')
        prod_script=prod_script.replace('return json(rows);','print("REPLAY_SUFFIX "+json(rows)+"\\n");\n::AdvanceLocalBattle <- function(l,r,f){return "";};')
        (out/'battle_host.nut').write_bytes(prod_script.encode('ascii'))
        (out/'physical.bin').write_bytes(b'TH155INP'+struct.pack('<II',1,0)+bytes(256))
        prod=subprocess.run([str(a.driver.resolve()),str(out),str(out/'physical.bin')],capture_output=True,timeout=30)
        (out/'production-stdout.txt').write_bytes(prod.stdout);(out/'production-stderr.txt').write_bytes(prod.stderr)
        events=[json.loads(line.split(b' ',1)[1])for line in prod.stderr.splitlines()if line.startswith(b'REPLAY_SUFFIX ')]
        checks['stock_executable_headers_load_enum']=prod.returncode==0 and len(events)==1 and len(events[0])==len(rows)and all(x['native']==y['original']and x['load']==y['original']and x['enum_count']==y['enum_count']and x['enum_value']==y['enum_value']for x,y in zip(events[0],rows))
    report=dict(passed=all(checks.values()),scope=__doc__,checks=checks,rows=rows,exit_code=run.returncode,command=command,
                original_sha256=sha(original),oracle_sha256=sha(exe),verifier_sha256=sha(Path(__file__)),source_sha256=sha(ROOT/'src/native_replay_vm.cpp'),
                driver_sha256=sha(a.driver)if a.driver else None,inputs={x.name:sha(x)for x in out.iterdir()if x.suffix in ['.rep','.nut','.bin']})
    (out/'report.json').write_bytes((json.dumps(report,indent=2)+'\n').encode('utf8'))
    print(json.dumps(dict(passed=report['passed'],checks=checks,exit_code=run.returncode,rows=rows)))
    return 0 if report['passed']else 1
if __name__=='__main__':raise SystemExit(main())
