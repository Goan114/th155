"""Extract the actual basic untextured shader variants selected by techniques2/7."""
import argparse,hashlib,json,struct
from pathlib import Path
from effect_shader import read_va
ROOT=Path(__file__).resolve().parents[1]

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True)
    p.add_argument('--reuse-identical',action='store_true',help='Reuse only byte-identical generated files in an existing build directory.')
    p.add_argument('--reference',type=Path,required=True);a=p.parse_args()
    raw=a.reference.read_bytes();pin=json.loads((ROOT/'evidence/version.json').read_bytes())['files']['th155.exe']['sha256'];assert hashlib.sha256(raw).hexdigest()==pin
    base=0x831068;offset,size,table,count=struct.unpack('<4Q',read_va(raw,base,32));assert offset==32 and count==6
    a.output.mkdir(exist_ok=a.reuse_identical);rows=[]
    shaders=[('untextured_point_vs','NativeUntexturedPointVS',read_va(raw,base+offset,size),base+offset)]
    for technique,name,symbol in [(2,'untextured_point_ps','NativeUntexturedPointPS'),(7,'untextured_screen_point_ps','NativeUntexturedScreenPointPS')]:
        config=struct.unpack('<8I',read_va(raw,0x89b060+32*technique,32));blend=struct.unpack('<I',read_va(raw,0x849684+4*technique,4))[0]
        expected_index=0 if technique==2 else 2;assert config[7]==expected_index and blend==(1 if technique==2 else 6)
        entry=base+16+table+16*config[7];ps_offset,ps_size=struct.unpack('<2Q',read_va(raw,entry,16));code=read_va(raw,entry+ps_offset,ps_size)
        shaders.append((name,symbol,code,entry+ps_offset));rows.append(dict(technique=technique,configuration=list(config),blend=blend,pixel_index=config[7],shader_va=hex(entry+ps_offset),sha256=hashlib.sha256(code).hexdigest()))
    for name,symbol,code,address in shaders:
        assert code[:4]==b'DXBC'and struct.unpack_from('<I',code,24)[0]==len(code)
        header=('static const unsigned char '+symbol+'[]={\n'+','.join(map(str,code))+'\n};\n').encode('ascii')
        for path,body in [(a.output/(name+'.bin'),code),(a.output/('render_'+name+'.h'),header)]:
            if path.exists():assert a.reuse_identical and path.read_bytes()==body,str(path)
            else:path.write_bytes(body)
    report=dict(scope=__doc__,reference_sha256=pin,package_va=hex(base),package_global='0x8dbd24',vertex_va=hex(base+offset),vertex_sha256=hashlib.sha256(shaders[0][2]).hexdigest(),pixel_variants=rows,original_selection_instructions='artifacts/logic2382-shader-selection.txt',compiled_or_executed_target=False)
    path=a.output/'untextured-point-shaders.json';body=(json.dumps(report,indent=2)+'\n').encode('utf8')
    if path.exists():assert a.reuse_identical and path.read_bytes()==body,str(path)
    else:path.write_bytes(body)
    print(json.dumps(report))

if __name__=='__main__':main()
