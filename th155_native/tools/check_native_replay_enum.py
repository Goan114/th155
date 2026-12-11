"""Pair retail header enumeration/array dispatch with the native replay SDK entry.

The mapped retail function retains path joining, array checks, iteration and
appending. Directory traversal, replay decoding, allocation and the VM are host
fixtures; this is not natural browser or original malformed-file acceptance.
"""
import argparse,hashlib,json,shutil,struct,subprocess,zlib
from pathlib import Path
from native_practice_support import JSON_SERIALIZER

ROOT=Path(__file__).resolve().parents[1]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def replay(number,version=1551210):
    # A valid typed table with one integer and a filename to be replaced.
    string=lambda s:struct.pack('<II',0x08000010,len(s))+s
    raw=string(b'number')+struct.pack('<Ii',0x05000002,number)
    raw+=string(b'filename')+string(b'old')+struct.pack('<I',0x01000001)
    packed=zlib.compress(raw);block=struct.pack('<II',len(packed),len(raw))+packed
    return b'TFRP\0'+struct.pack('<II',version,len(block))+block+struct.pack('<I',0)

SCRIPT=JSON_SERIALIZER+r'''
::manbow <- {};::NativeReplayMode <- true;::config <- {};::network <- {inst=null};
dofile("replay_host.nut")(null);
local cases=[
 {name="append",path="files",filter=null,version=1551210,seed=true},
 {name="missing",path="missing",filter=null,version=1551210,seed=true},
 {name="empty",path="empty",filter=null,version=1551210,seed=false},
 {name="regex",path="files",filter=".*[.]rep",version=1551210,seed=false},
 {name="other-version",path="files",filter=null,version=7,seed=false},
 {name="nonstring-filter",path="files",filter=42,version=1551210,seed=false}
];
local result=[];
foreach(c in cases){
 local original=c.seed?[{filename="existing",number=-1}]:[];
 local native=c.seed?[{filename="existing",number=-1}]:[];
 local a=RetailEnum(c.path,c.filter,c.version,original);
 local b=manbow.InputRecorder.EnumFile(c.path,c.filter,c.version,native);
 original.sort(function(a,b){return a.filename<=>b.filename;});
 native.sort(function(a,b){return a.filename<=>b.filename;});
 result.append({name=c.name,original=original,native=native,original_return=a,native_return=b});
}
local nulls=[null,{},0,"invalid"];
foreach(destination in nulls){
 local a=RetailEnum("files",null,1551210,destination);
 local b=manbow.InputRecorder.EnumFile("files",null,1551210,destination);
 result.append({name="non-array-"+typeof destination,original_return=a,native_return=b});
}
local via=[];replay.EnumFile("files",via);
result.append({name="original-script-delegation",native=via});
return json(result);
'''

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--game',type=Path,required=True);p.add_argument('--output',type=Path,required=True)
    p.add_argument('--host',type=Path,default=ROOT/'src/replay_host.nut')
    a=p.parse_args();out=a.output.resolve();out.mkdir();assets=ROOT/'build/prepared-resources'
    assert sha(a.game/'th155.exe')=='fc6708094b53afa3c00584ecb6e9be14bbf57c2fcd568ef8017af27f8b8ee1f8'
    for name in ['files','files/nested','empty']:(out/name).mkdir()
    for name,data in {'a.rep':replay(1),'b.txt':replay(2),'C.REP':replay(3),'wrong.rep':replay(4,7),'invalid.rep':b'not a replay'}.items():(out/'files'/name).write_bytes(data)
    (out/'files/nested/hidden.rep').write_bytes(replay(99))
    for name in ['ce73305a.bin','title-GetVersionString.bin']:shutil.copyfile(assets/name,out/name)
    shutil.copyfile(a.host,out/'replay_host.nut')
    (out/'native-session.nut').write_text('return {save_mode=0};\n','ascii')
    (out/'check.nut').write_text(SCRIPT,'ascii')
    command=[str(ROOT/'build/native/replay-enum.exe'),str(a.game/'th155.exe'),str(out),'check.nut']
    run=subprocess.run(command,capture_output=True,text=True,timeout=30)
    (out/'stdout.json').write_text(run.stdout,'utf8');(out/'stderr.txt').write_text(run.stderr,'utf8')
    report=dict(passed=False,scope=__doc__,command=command,exit_code=run.returncode,
                natural_browser_accepted=False,retail_filter_engine_accepted=False,retail_header_decoder_accepted=False,
                verifier_sha256=sha(Path(__file__)),
                fixture_sha256={f.relative_to(out).as_posix():sha(f)for f in out.rglob('*')if f.is_file()and f.name not in ['stdout.json','stderr.txt']},
                retail_exe_sha256=sha(a.game/'th155.exe'),oracle_sha256=sha(ROOT/'build/native/replay-enum.exe'),
                tested_host_sha256=sha(a.host),
                implementation_sha256={n:sha(ROOT/n)for n in ['src/native_replay_vm.cpp','src/replay_host.nut','tests/native_replay_enum_oracle.cpp']})
    if run.returncode==0:
        rows=json.loads(run.stdout);pairs=rows[:-1]
        for row in pairs:row['passed']=row['original_return']==row['native_return']==None and row.get('original')==row.get('native')
        expected=[dict(filename=n,number=i)for n,i in [('a.rep',1),('b.txt',2),('C.REP',3)]]
        key=lambda v:sorted(v,key=lambda r:r['filename'])
        checks=dict(pairs=all(r['passed']for r in pairs),full_list=key(rows[0]['native'])==key(expected+[dict(filename='existing',number=-1)]),
                    shallow=not any(x['number']==99 for x in rows[0]['native']),empty=rows[2]['native']==[],
                    filtered=rows[3]['native']==[dict(filename='a.rep',number=1)],version=rows[4]['native']==[dict(filename='wrong.rep',number=4)],
                    original_script_delegation=key(rows[-1]['native'])==key(expected))
        report.update(rows=rows,checks=checks,completed=sum(checks.values()),total=len(checks),passed=all(checks.values()))
    files=[f for f in out.rglob('*')if f.is_file()];report['footprint_before_report']=dict(files=len(files),bytes=sum(f.stat().st_size for f in files),resource_banks_copied=0,pixels_captured=False)
    (out/'report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n','utf8')
    print(json.dumps({k:report.get(k)for k in ['passed','exit_code','completed','total','checks']}));return 0 if report['passed']else 1
if __name__=='__main__':raise SystemExit(main())
