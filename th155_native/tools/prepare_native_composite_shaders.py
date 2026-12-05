"""Extract original single/pair-source composite PS registrations into ignored headers."""
import argparse,hashlib,json,struct,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from effect_shader import read_va
ROOT=Path(__file__).resolve().parents[1]

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--reference',type=Path,required=True)
    p.add_argument('--output',type=Path,required=True)
    a=p.parse_args();raw=a.reference.read_bytes()
    expected=json.loads((ROOT/'evidence/version.json').read_text('utf8'))['files']['th155.exe']['sha256']
    if hashlib.sha256(raw).hexdigest()!=expected:raise ValueError('original executable pin differs')
    a.output.mkdir(parents=True,exist_ok=True);rows=[]
    for index,(registration,address,size) in enumerate([(0x4547d9,0x7ed6b8,0x3b0),(0x454857,0x7ecaf0,0x3b0),(0x4548d6,0x7ecea0,0x3b0),(0x454955,0x7ec1c0,0x498),(0x4549d4,0x7ec658,0x498),(0x454a53,0x7eba30,0x498)]):
        if read_va(raw,registration,10)!=b'\x68'+struct.pack('<I',size)+b'\xba'+struct.pack('<I',address):raise ValueError('composite PS registration differs')
        code=read_va(raw,address,size)
        if code[:4]!=b'DXBC' or struct.unpack_from('<I',code,24)[0]!=size:raise ValueError('composite DXBC envelope differs')
        (a.output/f'composite{index}.bin').write_bytes(code)
        (a.output/f'render_composite{index}_ps.h').write_text('static const unsigned char NativeCompositePS%d[]={\n'%index+','.join(str(x)for x in code)+'\n};\n','ascii')
        rows.append(dict(index=index,registration_va=hex(registration),shader_va=hex(address),bytes=size,sha256=hashlib.sha256(code).hexdigest()))
    (a.output/'composite-shaders.json').write_text(json.dumps(dict(reference_sha256=expected,shaders=rows),indent=2)+'\n','utf8')
    print(json.dumps(dict(extracted=len(rows),output=str(a.output))))
if __name__=='__main__':main()
