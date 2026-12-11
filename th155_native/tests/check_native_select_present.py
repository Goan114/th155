"""Compare native menu output with a coupled original Present diagnostic.

Temporary native state restoration isolates one original-script update and
rendering. It does not prove natural title/startup or full same-input timing.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import struct
import subprocess
import sys
import tempfile

import numpy as np

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'tools'))
from talk_resources import expression


def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()


def values(path,fields):
    result={}
    for line in path.read_text().splitlines():
        name,bits=line.split();word=int(bits,16);tag=fields[name]['tag']
        result[name]=struct.unpack('<f',struct.pack('<I',word))[0]if tag==0x05000004 else bool(word)if tag==0x01000008 else struct.unpack('<i',struct.pack('<I',word))[0]
    if set(result)!=set(fields):raise ValueError('Present field list changed')
    return result


def pixels(path):
    data=path.read_bytes();w,h,mips,array,fmt=struct.unpack_from('<5I',data)
    if (w,h,mips,array,fmt)!=(1280,720,1,1,87)or len(data)!=44+w*h*4:raise ValueError('unexpected retail backbuffer layout')
    return np.frombuffer(data[44:],np.uint8).reshape(h,w,4)[:,:,[2,1,0,3]]


def difference(actual,wanted):
    delta=np.abs(actual[:,:,:3].astype(np.int16)-wanted[:,:,:3].astype(np.int16))
    return dict(changed_rgb_pixels=int(np.count_nonzero(delta.max(2))),max_rgb=int(delta.max()),mean_rgb=float(delta.mean()))


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--capture',type=Path,default=ROOT/'artifacts/present108-gpu')
    p.add_argument('--metadata',type=Path,default=ROOT/'artifacts/present108-addresses.json')
    p.add_argument('--score',type=Path,default=ROOT/'artifacts/present108-score.dat')
    p.add_argument('--assets',type=Path,default=ROOT/'build/native/restart-assets')
    p.add_argument('--core',type=Path,default=ROOT/'build/native/select-battle.exe')
    p.add_argument('--window',type=Path,default=ROOT/'build/native/present108-window.exe')
    p.add_argument('--previous-window',type=Path)
    p.add_argument('--summary',type=Path,required=True)
    args=p.parse_args();assets=args.assets.resolve();core=args.core.resolve();window=args.window.resolve();capture=args.capture.resolve()
    metadata=json.loads(args.metadata.read_text());fields={f['label']:f for f in metadata['fields']}
    if metadata['original_exe_sha256']!='fc6708094b53afa3c00584ecb6e9be14bbf57c2fcd568ef8017af27f8b8ee1f8'or not metadata['discovery_read_only']or not metadata['original_dll_instrumented_capture']:
        raise ValueError('capture provenance changed')
    if (capture/'complete.txt').read_bytes()!=b'complete\n':raise ValueError('incomplete Present capture')
    before=values(capture/'state-before.txt',fields);after=values(capture/'state-after.txt',fields)
    if after['selection/count']-before['selection/count']!=1:raise ValueError('expected one original update between Present boundaries')
    restored=[];poses={}
    for f in metadata['fields']:
        value=before[f['label']]
        if f['kind']=='native':poses.setdefault('/'.join(map(str,f['path'][:-1])),{'path':f['path'][:-1]})[f['path'][-1]]=value
        else:restored.append([f['kind'],f['path'],value,f['label']])
    manifest=json.loads((assets/'manifest.json').read_text())
    for name,pin in manifest.items():
        if sha(assets/name)!=pin:raise ValueError('asset changed: '+name)
    expected=pixels(capture/'framebuffer.bin')
    with tempfile.TemporaryDirectory(dir=ROOT/'artifacts')as directory:
        work=Path(directory).resolve();runtime=work/'assets';runtime.mkdir()
        for path in assets.iterdir():
            if path.is_file()and path.name not in ['battle_host.nut','native-session.nut','score.dat']:os.link(path,runtime/path.name)
        settings=(assets/'native-session.nut').read_bytes()
        (runtime/'native-session.nut').write_bytes(b'local s=(function(){'+settings+b'})();s.parent_select=false;return s;')
        shutil.copyfile(args.score,runtime/'score.dat')
        (runtime/'restore.nut').write_text('return '+expression(restored)+';','ascii')
        (runtime/'poses.nut').write_text('return '+expression(list(poses.values()))+';','ascii')
        (runtime/'select_present_probe.nut').write_bytes((ROOT/'tests/select_present_probe.nut').read_bytes())
        (runtime/'battle_host.nut').write_bytes((assets/'battle_host.nut').read_bytes()+b'\ndofile("/select_present_probe.nut");')
        inputs=work/'input.txt';inputs.write_text('0 0 60\n'*301,'ascii')
        run=subprocess.run([str(core),str(runtime),str(inputs)],capture_output=True,timeout=60)
        if run.returncode:raise ValueError(run.stderr.decode(errors='replace')[-2000:])
        lines=run.stdout.splitlines()
        if len(lines)!=301 or any(line!=b'null'for line in lines[:-1]):raise ValueError('component warmup changed')
        packet,raw=lines[-1].split(b'\t');actual=json.loads(raw);changed=0
        if set(actual)!={r[3]for r in restored}:raise ValueError('restored script-field schema changed')
        for name,value in actual.items():
            want=after[name];tag=fields[name]['tag']
            equal=struct.pack('<f',value)==struct.pack('<f',want)if tag==0x05000004 else value==want
            if not equal:raise ValueError(f'original-script step differs:{name}: {value} != {want}')
            changed+=before[name]!=after[name]
        request=work/'packet.txt';request.write_bytes(packet);runtime_reports={};comparisons={}
        windows={'correct':window}
        if args.previous_window:windows['previous']=args.previous_window.resolve()
        for label,executable in windows.items():
            output=work/(label+'.rgba')
            run=subprocess.run([str(executable),str(runtime),'--offscreen','--render-packet',str(request),'--capture',str(output)],capture_output=True,timeout=90)
            if run.returncode:raise ValueError(run.stderr.decode(errors='replace')[-2000:])
            runtime_reports[label]=json.loads(run.stdout)
            if runtime_reports[label]['last_missing_visual_channels']:raise ValueError('menu draw submissions missing')
            comparisons[label]=difference(np.frombuffer(output.read_bytes(),np.uint8).reshape(720,1280,4),expected)
        if comparisons['correct']['max_rgb']>3:raise ValueError('paired menu regression: '+str(comparisons['correct']))
        if 'previous'in comparisons and comparisons['previous']['max_rgb']<100:raise ValueError('old blend regression control did not reproduce')
    sources=['src/native_renderer.cpp','src/select_host.nut','src/ui_render.nut','tests/select_present_probe.nut','tests/check_native_select_present.py','tests/retail_draw_capture.cpp','tools/prepare_select_capture.py']
    report=dict(passed=True,round_stage_percent=80,first_version_complete=False,whole_menu_pixel_exact=False,
        controlled_state_restoration=True,original_instrumented=True,whole_original_same_input_session=False,
        field_count=len(fields),script_fields_compared=len(actual),script_fields_changed_by_update=changed,
        original_before_count=before['selection/count'],original_after_count=after['selection/count'],
        framebuffer_pixels=1280*720,rgb_comparisons=comparisons,runtime_reports=runtime_reports,
        original_exe_sha256=metadata['original_exe_sha256'],capture_metadata_sha256=sha(args.metadata),score_fixture_sha256=sha(args.score),
        capture_files={name:sha(capture/name)for name in ['state-before.txt','state-after.txt','framebuffer.bin','draws.txt','complete.txt']},
        pins={str(path.relative_to(ROOT)):sha(path)for path in [core,window,assets/'manifest.json']},
        sources={name:sha(ROOT/name)for name in sources},
        scope='A diagnostic DLL reads state at the two Present boundaries and captures the final original backbuffer. A temporary native component restores the BEFORE state after warmup,then runs one unchanged menu update. AFTER script fields compare by binary32/type. RGB comparison isolates rendering under this controlled state; it does not validate natural production initialization,all inputs,all frames or full pixel equality.')
    args.summary.write_text(json.dumps(report,indent=2)+'\n','utf8')
    print(f'PASS:{len(actual)} controlled after-state fields ({changed} changed),same Present backbuffer; RGB max{comparisons["correct"]["max_rgb"]}; whole menu pixel equality remains unaccepted')


if __name__=='__main__':main()
