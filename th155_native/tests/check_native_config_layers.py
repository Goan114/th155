"""Compare settled settings draw prefixes against one actual retail GPU frame.

The decorative background's scale is supplied from the captured GPU matrix.
This is a renderer check; it excludes later cursor/particle/help animation and
makes no claim about default startup timing or all settings interactions.
"""
import argparse,hashlib,json,struct,subprocess,tempfile
from pathlib import Path
import numpy as np

ROOT=Path(__file__).resolve().parents[1]


def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()


def mul(a,b):
    f=np.float32;out=np.zeros((4,4),np.float32)
    for row in range(4):
        for col in range(4):
            out[row,col]=f(f(f(a[row,2]*b[2,col])+f(a[row,0]*b[0,col]))+f(f(a[row,3]*b[3,col])+f(a[row,1]*b[1,col])))
    return out


def matrix(p):
    f=np.float32;identity=np.eye(4,dtype=np.float32);shift=identity.copy();shift[3,:2]=[-f(p[7]),-f(p[8])]
    scale=identity.copy();scale[0,0]=f(p[5]);scale[1,1]=f(p[6]);local=mul(shift,scale)
    shift[3,:2]=[f(f(p[7])+f(p[3])),f(f(p[8])+f(p[4]))];local=mul(local,shift)
    world=np.array(p[27][0],np.float32).reshape(4,4)if len(p)==28 else identity.copy()
    if len(p)!=28:
        world[0,0]=f(p[9]);world[1,1]=f(p[10]);world[3,:2]=[f(p[11]),f(p[12])]
        if len(p)>=27:world[0,1]=f(p[25]);world[1,0]=f(p[26])
    projection=identity.copy();projection[0,0]=f(1/640);projection[1,1]=f(-1/360);projection[2,2]=f(1/1280);projection[3,:3]=[-1,1,.5]
    return mul(mul(local,world),projection).ravel()


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--capture',type=Path,default=ROOT/'artifacts/config180')
    p.add_argument('--packet',type=Path,default=ROOT/'artifacts/config179/packet-0.txt')
    p.add_argument('--assets',type=Path,default=ROOT/'build/native/menu151-assets')
    p.add_argument('--window',type=Path,required=True);p.add_argument('--summary',type=Path,required=True)
    p.add_argument('--allow-differences',action='store_true');a=p.parse_args();draw=a.capture/'draw'
    observation=json.loads((a.capture/'capture.json').read_text());version=json.loads((ROOT/'evidence/version.json').read_text())
    assert observation['original_exe_sha256']==version['files']['th155.exe']['sha256']
    assert observation['vm_read_only'] and observation['state']['cursor']==0 and observation['state']['depth']==2
    assert (draw/'complete.txt').is_file()
    assets=json.loads((a.assets/'manifest.json').read_text())
    assert all(sha(a.assets/n)==h for n,h in assets.items())
    rows=json.loads(a.packet.read_text().split('|')[1]);rows.sort(key=lambda r:(r[24]if len(r)>=27 else 0,r[1],r[2]))
    assert [r[0]for r in rows[:3]]==[-1]*3 and all(r[19:23]==[0,0,1280,720]for r in rows[:3])
    assert rows[39][0]==rows[40][0]==-1 and [r[3]for r in rows[39:41]]==[-120,952]
    original=np.fromfile(draw/'draw-002-vs0.bin',np.float32);scale=np.float32(original[0]/np.float32(1/640))
    generated_scale=rows[2][5:7];rows[2][5]=rows[2][6]=float(scale)
    checks=[]
    for index,retail in [(0,0),(1,1),(2,2),(14,19),(24,29),(39,44),(40,45)]:
        actual=np.fromfile(draw/f'draw-{retail:03d}-vs0.bin',np.float32)[:16]
        assert np.array_equal(matrix(rows[index]).view(np.uint32),actual.view(np.uint32)),f'WVP mismatch for native row {index}'
        checks.append(dict(native_row=index,retail_draw=retail,matrix_words=16,sha256=sha(draw/f'draw-{retail:03d}-vs0.bin')))
    font=rows[24];raw=b''.join(struct.pack('<fffIfff',*v)for v in font[23]);assert (draw/'draw-029-vb.bin').read_bytes()[:len(raw)]==raw
    records=[]
    with tempfile.TemporaryDirectory(dir=ROOT/'artifacts')as directory:
        w=Path(directory);packet=w/'packet.txt';out=w/'frame.rgba'
        for count,reference in [(1,'draw-000-after.bin'),(2,'draw-001-after.bin'),(3,'draw-002-after.bin'),(15,'draw-019-after.bin'),(39,'draw-044-before.bin'),(40,'draw-044-after.bin'),(41,'draw-045-after.bin')]:
            packet.write_text('MENU|'+json.dumps(rows[:count],separators=(',',':'))+'|0,0,0,0,0,-1,-0.0333333351,1')
            subprocess.run([str(a.window.resolve()),str(a.assets.resolve()),'--offscreen','--render-packet',str(packet),'--capture',str(out)],capture_output=True,check=True,timeout=30)
            actual=np.fromfile(out,np.uint8).reshape(720,1280,4);expected=np.fromfile(draw/reference,np.uint8,offset=44).reshape(720,1280,4)[:,:,[2,1,0,3]]
            d=np.abs(actual.astype(np.int16)-expected.astype(np.int16))
            records.append(dict(prefix_rows=count,reference=reference,reference_sha256=sha(draw/reference),packet_sha256=sha(packet),native_rgba_sha256=sha(out),
                different_rgb_pixels=int(np.any(d[:,:,:3],axis=2).sum()),different_alpha_pixels=int(np.count_nonzero(d[:,:,3])),max_rgba=int(d.max()),compared_pixels=1280*720))
    passed=all(not c['max_rgba']for c in records)
    report=dict(passed=passed,scope=__doc__.strip(),window=str(a.window),window_sha256=sha(a.window),assets_manifest_sha256=sha(a.assets/'manifest.json'),
      observation_sha256=sha(a.capture/'capture.json'),source_packet_sha256=sha(a.packet),matrix_checks=checks,font_geometry_words=len(raw)//4,
      supplied_render_state=dict(field='decorative background scale',from_native=generated_scale,to_captured=float(scale),assigned_after_simulation=True),
      cases=records,passed_cases=sum(not c['max_rgba']for c in records),total_cases=len(records),all_settings_interactions_verified=False,complete_page_animation_verified=False)
    a.summary.write_text(json.dumps(report,indent=2)+'\n','utf8');print(f'{report["passed_cases"]}/{len(records)} settings draw prefixes RGBA exact')
    if not passed and not a.allow_differences:raise SystemExit(1)


if __name__=='__main__':main()
