"""Build diagnostic-only native and retail scalar-field readers with the pinned compiler."""
import argparse,hashlib,json,re,subprocess,time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()

def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--detail-begin',type=int,default=0);parser.add_argument('--detail-end',type=int,default=0);parser.add_argument('--watch-field',action='append',default=[],help='Emit exact primitive words for selected declared fields, without dumping all slots.');parser.add_argument('--child-motion',type=int,default=0);parser.add_argument('--child-member',default='flag2');parser.add_argument('--child-field',action='append',default=[]);parser.add_argument('--array-member',default='');parser.add_argument('--array-field',action='append',default=[])
    parser.add_argument('--group-motion',type=int,default=0)
    parser.add_argument('--group-begin',type=int,default=0)
    parser.add_argument('--group-end',type=int,default=0)
    parser.add_argument('--value-array',action='append',default=[],help='Copy bounded primitive array words; non-null references normalize to opaque presence only.')
    args=parser.parse_args()
    assert args.group_motion>=0 and (not args.group_motion or 0<args.group_begin<=args.group_end)
    assert len(set(args.value_array))==len(args.value_array)and all(re.fullmatch(r'[A-Za-z_][A-Za-z_0-9]*',n)for n in args.value_array)

    assert all(re.fullmatch(r'[A-Za-z_][A-Za-z_0-9]*',n)for n in args.watch_field+args.child_field+[args.child_member]+([args.array_member]if args.array_member else[]))
    assert all(re.fullmatch(r'[A-Za-z_][A-Za-z_0-9]*(\.[A-Za-z_][A-Za-z_0-9]*)?',n)for n in args.array_field)and(not args.array_field or args.array_member)
    assert args.child_motion>=-1 and bool(args.child_motion)==bool(args.child_field)
    out=ROOT/'build/script-state-audit';out.mkdir(parents=True,exist_ok=True);start=time.monotonic()
    watch=out/'watch-fields.h';watch.write_bytes(('#define TH155_AUDIT_WATCH_FIELD(name) ('+(' || '.join('(name)=='+json.dumps(n)for n in sorted(set(args.watch_field)))or'false')+')\n'+f'#define TH155_AUDIT_CHILD_MOTION {args.child_motion}\n#define TH155_AUDIT_CHILD_MEMBER '+json.dumps(args.child_member)+'\n#define TH155_AUDIT_CHILD_FIELDS {'+''.join(json.dumps(n)+','for n in args.child_field)+'nullptr}\n'+f'#define TH155_AUDIT_ARRAY_WATCH {int(bool(args.array_member))}\n#define TH155_AUDIT_ARRAY_MEMBER '+json.dumps(args.array_member)+'\n#define TH155_AUDIT_ARRAY_FIELDS {'+''.join(json.dumps(n)+','for n in args.array_field)+'nullptr}\n').encode())
    with watch.open('ab')as stream:stream.write(f'#define TH155_AUDIT_GROUP_MOTION {args.group_motion}\n#define TH155_AUDIT_GROUP_BEGIN {args.group_begin}\n#define TH155_AUDIT_GROUP_END {args.group_end}\n'.encode())
    with watch.open('ab')as stream:stream.write(('#define TH155_AUDIT_VALUE_ARRAYS {'+''.join(json.dumps(n)+','for n in args.value_array)+'nullptr}\n').encode())
    base=ROOT/'tests/retail_replay_ui_team_stream.cpp';text=base.read_text('utf8')
    assert text.count('using Present=')==1 and text.count('    const char* names[]=')==1
    text=text.replace('#include <cstring>','#include <cstring>\n#include <map>\n#include "script_state_digest.h"')
    text=text.replace('using Present=','#include "retail_script_state_audit.h"\nusing Present=')
    text=text.replace('    const char* names[]=','    audit_actors(stream,count,actors);\n    const char* names[]=')
    generated=out/'retail_script_state.cpp';generated.write_bytes(text.encode())
    objects=[Path(s.strip().strip('"'))for s in(ROOT/'build/delivery/headless.rsp').read_text('utf8').splitlines()if s.strip()]
    runtime=[p for p in objects if p.stem.endswith('-battle_runtime')];driver=list((ROOT/'build/delivery').glob('*-native_input_session.obj'));assert len(runtime)==len(driver)==1
    objects=[p for p in objects if p not in runtime];assert all(p.is_file()for p in objects)
    response=out/'link.rsp';response.write_bytes(('\n'.join('"'+str(p)+'"'for p in objects+[out/'audit-runtime.obj',driver[0]])+'\n').encode())
    cmds=[['cl','/nologo','/c','/O2','/EHsc','/MT','/DNDEBUG','/fp:strict','/FImath.h','/DTH155_TEST_SCRIPT_STATE_AUDIT','/Ireference/SQUIRREL3/include','/Ireference/bullet-2.83.7/src','/Ireference/bullet-dynamics-2.83.7/src','/Ireference/zlib-1.2.8','/Isrc','/Igenerated/shaders','src/battle_runtime.cpp','/Fo'+str(out/'audit-runtime.obj')],
        ['link','/nologo','/out:'+str(out/'th155-audit-input.exe'),'@'+str(response),'winmm.lib','/nodefaultlib:OLDNAMES'],
        ['cl','/nologo','/O2','/EHsc','/MT','/fp:strict','/LD','/Itests',str(generated),'/Fo'+str(out/'retail-script-state.obj'),'/Fe'+str(out/'retail-script-state.dll'),'/link','/NODEFAULTLIB:OLDNAMES']]
    for i,cmd in enumerate(cmds):
        if cmd[0]=='cl':cmd[1:1]=['/FI'+str(watch),'/DTH155_AUDIT_DETAIL_BEGIN='+str(args.detail_begin),'/DTH155_AUDIT_DETAIL_END='+str(args.detail_end)]
        with(out/('build-'+str(i)+'.log')).open('wb')as log:run=subprocess.run(cmd,cwd=ROOT,stdout=log,stderr=subprocess.STDOUT)
        if run.returncode:print((out/('build-'+str(i)+'.log')).read_text('utf8',errors='replace'));return run.returncode
    sources=[base,generated,watch,ROOT/'tests/script_state_digest.h',ROOT/'tests/native_script_state_audit.h',ROOT/'tests/retail_script_state_audit.h',ROOT/'src/battle_runtime.cpp',ROOT/'src/native_actor_proc_group_vm.h',ROOT/'src/native_actor_proc_group.h']
    report=dict(compiler='VS2015 Update3 190024210 x86 /fp:strict',diagnostic_only=True,detail_range=[args.detail_begin,args.detail_end],watch_fields=sorted(set(args.watch_field)),value_arrays=args.value_array,group_watch=dict(motion=args.group_motion,begin=args.group_begin,end=args.group_end),array_watch=args.array_member,array_fields=args.array_field,child_watch=dict(owner_motion=args.child_motion,member=args.child_member,fields=args.child_field),seconds=time.monotonic()-start,
        sources={str(p.relative_to(ROOT)):sha(p)for p in sources},reused_objects_digest=hashlib.sha256(''.join(sha(p)for p in objects+[driver[0]]).encode()).hexdigest(),
        outputs={p.name:sha(p)for p in [out/'th155-audit-input.exe',out/'retail-script-state.dll']},production_binaries={p.name:sha(p)for p in [ROOT/'bin/th155-input.exe',ROOT/'bin/th155-native.exe']})
    (out/'report.json').write_bytes((json.dumps(report,indent=2)+'\n').encode());print(json.dumps(report));return 0
if __name__=='__main__':raise SystemExit(main())
