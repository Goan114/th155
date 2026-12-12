"""Render the native window path offscreen and compare a pinned original HUD sample."""
import argparse
import hashlib
import json
from pathlib import Path
import shlex
import shutil
import subprocess
import sys
import tempfile

from PIL import Image

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'tools'))
from replay_info import read_tracks
LAYERS=('stage','background','bloom','constants')


def layer_path(prefix,layer):
    return prefix.with_name(prefix.name+'-'+layer+('.bin' if layer=='constants' else '.rgba'))


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def render_in_wine(command,work,assets):
    # Keep the production EXE/assets unchanged. Only the backend is replaced.
    shutil.copyfile(command[0],work/'native-window.exe')
    translated=['wine','/work/native-window.exe',r'Z:\assets'];readbacks=[]
    path_options={'--inputs','--physical-inputs','--capture','--render-packet','--render-history',
                  '--capture-stage','--capture-background','--capture-bloom','--capture-constants'}
    i=2
    while i<len(command):
        option=command[i];translated.append(option);i+=1
        if option=='--capture-step':
            translated.append(command[i]);i+=1
        if option in path_options or option=='--capture-step':
            path=Path(command[i]);name=f'argument-{i}'+path.suffix
            if option.startswith('--capture'):readbacks.append((work/name,path))
            else:shutil.copyfile(path,work/name)
            if option=='--capture-step' and '--probe-status' in command:
                readbacks.extend((work/(name+suffix),Path(str(path)+suffix)) for suffix in ['.black','.white'])
            translated.append('Z:\\work\\'+name);i+=1
        elif option in ('--settle','--frames','--render-every'):translated.append(command[i]);i+=1
    script=('set -eu\nXvfb :71 -screen 0 1280x720x24 >xvfb.log 2>&1 &\n'
            'wineboot -i >wineboot.log 2>&1\n'+shlex.join(translated)+'\n')
    name='th155-native-render-'+work.name.replace('_','-')
    command=['podman','run','--rm','--name',name,'--network','none','-v',f'{work}:/work:rw',
                           '-v',f'{assets.resolve()}:/assets:ro','-w','/work','-e','DISPLAY=:71',
                           '-e','LIBGL_ALWAYS_SOFTWARE=1','-e','LP_NUM_THREADS=4',
                           '-e','WINEARCH=win32','-e','WINEPREFIX=/tmp/th155-prefix','-e','WINEDEBUG=-all',
                           'cc7f941f1a2d12883d46456106bdf5ce7de7dd3b05e5b223cf046190eaba1d95','sh','-c',script]
    try:
        result=subprocess.run(command,capture_output=True,timeout=900)
    except subprocess.TimeoutExpired:
        # Keep a timed-out CLI from leaving its renderer alive after the caller
        # removes the mounted temporary inputs. Stop only this owned container.
        subprocess.run(['podman','stop','--time','2',name],capture_output=True,timeout=15)
        raise
    if result.returncode==0:
        for source,destination in readbacks:shutil.copyfile(source,destination)
    return result


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--executable',type=Path,default=ROOT/'build/native/native-window.exe')
    parser.add_argument('--assets',type=Path,default=ROOT/'build/native/assets')
    parser.add_argument('--replay',type=Path,default=ROOT/'artifacts/marisa-shot.rep')
    parser.add_argument('--capture',type=Path,default=ROOT/'artifacts/scene28.json')
    parser.add_argument('--evidence',type=Path,default=ROOT/'evidence/paused_scene.json')
    parser.add_argument('--warp',action='store_true')
    parser.add_argument('--wine',action='store_true',help='run the same EXE on the original capture Wine/llvmpipe backend')
    parser.add_argument('--native-points',action='store_true',help='isolate rendering with captured original muzzle particle inputs')
    parser.add_argument('--pixel-exact',action='store_true',help='also require every scene RGB pixel outside the FPS rectangle to match')
    parser.add_argument('--scene-only',action='store_true',help='require whole-scene equality without reusing another replay\'s fixed HUD sampling mask; requires --pixel-exact')
    parser.add_argument('--summary',type=Path,required=True)
    parser.add_argument('--image',type=Path)
    parser.add_argument('--layers',type=Path,help='save stage/background/bloom RGBA and PNG readbacks under this prefix')
    parser.add_argument('--settle',type=int,default=96,help='additional frozen-frame presentations after replay/history')
    args=parser.parse_args()
    if args.scene_only and not args.pixel_exact:parser.error('--scene-only requires --pixel-exact')
    if args.wine and (not args.native_points or args.warp):parser.error('--wine requires --native-points without --warp')
    record=json.loads(args.capture.read_text('utf8'));evidence=json.loads(args.evidence.read_text('utf8'))
    pinned=next((row for row in evidence['captures'] if row['capture_sha256']==digest(args.capture)),None)
    if pinned is None or record['first']!=record['second'] or not record['semantic_equal'] or not record['pixel_equal_except_fps']:
        raise ValueError('original pause is unpinned or unstable')
    version=json.loads((ROOT/'evidence/version.json').read_text('utf8'))
    if record['exe_sha256']!=version['files']['th155.exe']['sha256'] or record['replay_sha256']!=digest(args.replay):
        raise ValueError('original executable/replay identity differs')
    tick=record['first']['battle_count'];mask=None
    if not args.scene_only:
        mask_info=evidence['hud_sample_mask'];mask_path=ROOT/mask_info['file']
        if digest(mask_path)!=mask_info['sha256']:
            raise ValueError('original HUD mask file differs')
        mask=json.loads(mask_path.read_text('utf8'))
        if (mask['width'],mask['height'],mask['battle_count'],mask['replay_sha256'])!=(1280,720,tick,digest(args.replay)):
            raise ValueError('HUD mask belongs to another frame')
    reference_path=args.capture.with_name(args.capture.stem+'-a.png')
    original=Image.open(reference_path).convert('RGB').tobytes()
    if hashlib.sha256(original).hexdigest()!=record['rgb_sha256'][0]:
        raise ValueError('original image differs from its capture record')
    graphic=json.loads((args.assets/'visuals.json').read_text('utf8'))
    if digest(args.assets/graphic['file'])!=graphic['sha256']:
        raise ValueError('native graphics differ from the prepared manifest')
    if digest(args.assets/graphic['effects_file'])!=graphic['effects_sha256']:
        raise ValueError('native effect metadata differ from the prepared manifest')
    if 'circles_file' in graphic and digest(args.assets/graphic['circles_file'])!=graphic['circles_sha256']:
        raise ValueError('native circle metadata differ from the prepared manifest')
    assets_manifest=json.loads((args.assets/'manifest.json').read_text('utf8'))
    for name,expected in assets_manifest.items():
        if digest(args.assets/name)!=expected:raise ValueError(f'native battle resource differs: {name}')
    _,tracks=read_tracks(args.replay.read_bytes())
    if len(tracks)!=2 or any(len(t)<tick for t in tracks):raise ValueError('replay is too short')
    with tempfile.TemporaryDirectory(dir=ROOT/'artifacts') as directory:
        base=Path(directory);inputs=base/'input.txt';pixels=base/'frame.rgba'
        inputs.write_text('0 0 60\n'+''.join(f'{tracks[0][t-1]} {tracks[1][t-1]} 60\n' for t in range(863,tick+1)),'ascii')
        command=[str(args.executable.resolve()),str(args.assets.resolve()),'--offscreen','--inputs',str(inputs),
                 '--settle',str(args.settle),'--capture',str(pixels)]
        if args.native_points:
            # Freeze the native renderer's packet boundary, not the production RNG.
            core=subprocess.run([str(ROOT/'build/native/native-battle.exe'),str(args.assets.resolve()),str(inputs)],capture_output=True,check=True,timeout=30)
            history=base/'render-history.txt';history.write_bytes(core.stdout)
            packets=[line.split('|') for line in core.stdout.decode('ascii').splitlines()]
            if len(packets)!=tick-861 or any(len(p)!=23 for p in packets):raise ValueError('native core packet sequence differs')
            gauges={}
            for packet in packets:
                for row in packet[1].split(';'):
                    if row:gauges[int(row.split(',',1)[0])]=row
            packet=packets[-1];packet[1]=''.join(';'+row for _,row in sorted(gauges.items()))
            points=[]
            for identity,index,clock,particles in record['first']['effects']:
                for p in particles:
                    if p[1] not in (2,3):raise ValueError('uninitialized original particle')
                    if index==0 and 'point_texture_animation' in record:
                        cell=round(p[11][0]*2)+2*round(p[11][1]*2)
                        expected=[cell,(cell+1)%4,cell if p[2]<2 else (cell+3)%4,(int(p[2])%2)*.5]
                        if p[15]!=expected:raise ValueError('original texture clock differs from supported animation')
                    points.append([index,p[2],p[1],*p[4],*p[5],*p[7],*p[9],*p[11],identity])
            packet[5]=''.join(';'+','.join(map(str,row)) for row in points)
            fixture=base/'render-packet.txt';fixture.write_text('|'.join(packet),'ascii')
            command=[str(args.executable.resolve()),str(args.assets.resolve()),'--offscreen','--render-packet',str(fixture),'--render-history',str(history),
                     '--settle',str(args.settle),'--capture',str(pixels)]
        if args.warp:command.append('--warp')
        if args.layers:
            for layer in LAYERS:
                path=layer_path(args.layers,layer).resolve()
                command.extend(['--capture-'+layer,str(path)])
        result=render_in_wine(command,base,args.assets) if args.wine else subprocess.run(command,capture_output=True,timeout=90)
        if result.returncode:raise ValueError(result.stderr.decode(errors='replace')[-3000:])
        runtime=json.loads(result.stdout)
        updates=0 if args.native_points else tick-861;renders=tick-861+args.settle+int(args.native_points)
        if runtime['logic_tick']!=tick or runtime['updates']!=updates or runtime['rendered_frames']!=renders:
            raise ValueError('native frame/update sequence differs')
        if args.native_points and runtime['history_frames']!=tick-861:raise ValueError('native camera/render history differs')
        if runtime.get('frames_with_missing_visuals',0) or runtime['last_missing_visual_channels']:
            raise ValueError('native replay contains missing render channels/objects')
        raw=pixels.read_bytes()
    if len(raw)!=1280*720*4:raise ValueError('native readback dimensions differ')
    current=Image.frombytes('RGBA',(1280,720),raw).convert('RGB')
    if args.layers:
        for layer in ('stage','background','bloom'):
            path=layer_path(args.layers,layer)
            size=(128,72) if layer=='bloom' else (1280,720)
            Image.frombytes('RGBA',size,path.read_bytes()).convert('RGB').save(path.with_suffix('.png'))
    if args.image:current.save(args.image)
    rgb=current.tobytes();selected=bytearray(1280*720)
    for y,x,length in mask['runs'] if mask is not None else []:
        if not 0<=y<720 or not 0<=x<x+length<=1280:raise ValueError('invalid HUD mask run')
        selected[y*1280+x:y*1280+x+length]=b'\1'*length
    if mask is not None and (sum(selected)!=125188 or hashlib.sha256(selected).hexdigest()!=mask['binary_sha256']):
        raise ValueError('HUD sample coordinates differ')
    exact=0;maximum=0
    for pixel,chosen in enumerate(selected):
        if not chosen:continue
        error=max(abs(rgb[pixel*3+c]-original[pixel*3+c]) for c in range(3))
        exact+=error==0;maximum=max(maximum,error)
    scene_exact=0;scene_max=0;scene_error=0;scene_pixels=0
    for pixel in range(1280*720):
        if pixel//1280<20 and pixel%1280>=1248:continue
        error=[abs(rgb[pixel*3+c]-original[pixel*3+c]) for c in range(3)]
        peak=max(error);scene_exact+=peak==0;scene_max=max(scene_max,peak);scene_error+=sum(error);scene_pixels+=1
    report=dict(executable_sha256=digest(args.executable),graphics_sha256=graphic['sha256'],effects_sha256=graphic['effects_sha256'],
                circles_sha256=graphic.get('circles_sha256'),
                assets_manifest_sha256=digest(args.assets/'manifest.json'),reference_capture_sha256=digest(args.capture),
                replay_sha256=digest(args.replay),backend='Wine/llvmpipe' if args.wine else 'D3D11 WARP' if args.warp else 'D3D11 hardware',runtime=runtime,
                hud=dict(pixels=sum(selected),exact=exact,max_rgb_error=maximum) if mask is not None else None,
                native_particle_inputs=args.native_points,scene=dict(pixels=scene_pixels,exact=scene_exact,max_rgb_error=scene_max,mean_absolute_rgb_error=scene_error/(3*scene_pixels)),
                scene_pixel_exact=scene_max==0,passed=maximum==0 and (not args.pixel_exact or scene_max==0),
                scope=('Whole-scene zero-error gate, including HUD; no fixed HUD sampling mask is reused. ' if args.scene_only else 'Pinned fixed HUD RGB mask. ')+
                      'No missing render channel/object in this replay window/fixture. '
                'Scene metrics are diagnostic unless --pixel-exact is requested. Captured particle inputs isolate rendering; '
                'they do not establish production RNG equality. No all-HUD-state, sound or complete-playability claim.')
    if args.layers:report['layers']={layer:{'file':str(layer_path(args.layers,layer)),
                                          'sha256':digest(layer_path(args.layers,layer))} for layer in LAYERS}
    with args.summary.open('x',encoding='utf8') as output:json.dump(report,output,indent=2)
    print(json.dumps(report,indent=2))
    return 0 if report['passed'] else 1


if __name__=='__main__':sys.exit(main())
