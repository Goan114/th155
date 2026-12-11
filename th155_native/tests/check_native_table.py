"""Read real score/config tables and compare native roundtrips of their typed data."""
import argparse
import hashlib
import io
import json
from pathlib import Path
import shutil
import struct
import subprocess
import tempfile
import zlib

ROOT=Path(__file__).resolve().parents[1]


def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def word(s):return struct.unpack('<I',s.read(4))[0]
def obj(s):
    tag=word(s)
    if tag==0x01000001:return None
    if tag==0x05000002:return struct.unpack('<i',s.read(4))[0]
    if tag==0x05000004:return ('float',s.read(4).hex())
    if tag==0x01000008:return ('bool',s.read(1))
    if tag==0x08000010:return s.read(word(s))
    if tag in [0x08000100,0x08000200]:return ('method',tag)
    if tag==0x0a000020:return table(s)
    if tag==0x08000040:
        size=word(s);entries=table(s)if size else{}
        if set(entries)!=set(range(size)):raise ValueError('unexpected array indexes')
        return [entries[i]for i in range(size)]
    raise ValueError('unknown original table tag: '+hex(tag))
def table(s):
    result={}
    while (key:=obj(s))is not None:result[key]=obj(s)
    return result
def decode(path):
    data=path.read_bytes()
    if struct.unpack_from('<I',data)[0]!=len(data)-4:raise ValueError('table envelope differs')
    raw=zlib.decompress(data[4:]);s=io.BytesIO(raw);value=table(s)
    if s.read(1):raise ValueError('original table suffix')
    return value
def data_only(value):
    if isinstance(value,dict):return {k:data_only(v)for k,v in value.items()if not(isinstance(v,tuple)and v[0]=='method')}
    if isinstance(value,list):return [data_only(v)for v in value]
    return value
def scalars(value):
    if isinstance(value,dict):return sum(scalars(v)for v in value.values())
    if isinstance(value,list):return sum(scalars(v)for v in value)
    return 1


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--executable',type=Path,default=ROOT/'build/native/select-battle.exe')
    p.add_argument('--game',type=Path,default=Path('D:/Touhou-project/Game/th155-1.21b'))
    p.add_argument('--fixture',type=Path,help='keep a private native-written 10-color score fixture for original-game validation')
    p.add_argument('--summary',type=Path,required=True);args=p.parse_args()
    exe=args.executable.resolve();executable_pin=sha(exe);reports={}
    with tempfile.TemporaryDirectory(dir=ROOT/'artifacts')as directory:
        work=Path(directory)
        for name in ['score.dat','system.dat']:shutil.copyfile(args.game/name,work/('original-'+name))
        (work/'battle_host.nut').write_text('''local score={Load=function(){return 42;},Save=function(){return 7;}};
assert(NativeTableHost.Load("original-score.dat",score,false));
assert(score.Load()==42 && score.Save()==7);
assert(NativeTableHost.Save("roundtrip-score.dat",score));
local config={};assert(NativeTableHost.Load("original-system.dat",config,false));
assert(NativeTableHost.Save("roundtrip-system.dat",config));
score.story.jyoon.ed=16;assert(NativeTableHost.Save("unlock-score.dat",score));
::AdvanceLocalBattle <- function(l,r,f){return "PASS";};
''','ascii')
        inputs=work/'inputs.txt';inputs.write_text('0 0 60\n','ascii')
        run=subprocess.run([str(exe),str(work),str(inputs)],capture_output=True,timeout=30)
        if run.returncode or run.stdout.strip()!=b'PASS':raise ValueError(run.stderr.decode(errors='replace')[:1800])
        for name in ['score.dat','system.dat']:
            original=work/('original-'+name);saved=work/('roundtrip-'+name)
            a=data_only(decode(original));b=data_only(decode(saved))
            if a!=b:raise ValueError('native table data differs: '+name)
            reports[name]=dict(original_sha256=sha(original),native_save_sha256=sha(saved),equal_data_scalars=scalars(a),
                               original_bytes=original.stat().st_size,native_bytes=saved.stat().st_size)
        fixture=work/'unlock-score.dat';value=data_only(decode(fixture))
        if value[b'story'][b'jyoon'][b'ed']!=16:raise ValueError('fixture unlock mask differs')
        fixture_sha=sha(fixture)
        if args.fixture:shutil.copyfile(fixture,args.fixture)
    if sha(exe)!=executable_pin:raise ValueError('table test executable changed')
    report=dict(passed=True,files=reports,method_slots_preserved=True,fixture_sha256=fixture_sha,
                original_game_read_acceptance=False,executable_sha256=executable_pin,
                source_sha256=sha(ROOT/'src/native_replay_vm.cpp'),test_sha256=sha(Path(__file__)),
                scope='Read-only copies of the actual original score.dat/system.dat are decoded in native C++. Their supported typed data roundtrip exactly,including raw CP932 bytes,float bits,arrays and nested tables. Original method-tag records do not replace the destination script methods. A separate native-written Jyoon.ed16 fixture is produced for original-engine validation. This does not accept LoadTableEx option=true,all save data types,cross-backend replay bytes or original-game loading of the fixture.')
    args.summary.write_text(json.dumps(report,indent=2)+'\n','utf8');print(json.dumps(report))


if __name__=='__main__':main()
