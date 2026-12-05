"""Complete original simplified-background DDS bindings without replacing existing slots."""
import argparse, hashlib, json, os, re, shutil, struct
from pathlib import Path
from actor_sprites import GameResources
from pak_index import path_id
from talk_resources import expression
from check_native_story_flow import ROOT, sha, write
from native_replay_workspace import Lease, PRIVATE


def visual_parts(raw):
    assert raw[:8]==b'TH155V02'
    count=struct.unpack_from('<I',raw,8)[0];pos=12
    for _ in range(count):pos+=16+struct.unpack_from('<I',raw,pos+12)[0]
    images=struct.unpack_from('<I',raw,pos)[0]
    return count,pos,images,pos+4+12*images


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for n in ['game','base','workspace','output','proof']:p.add_argument('--'+n,type=Path,required=True)
    a=p.parse_args();base=a.base.resolve();out=a.output.resolve()
    assert not out.exists()and out.is_relative_to(ROOT/'build/native')and not a.proof.exists()
    lease=Lease(a.workspace,base)
    try:
        inherited_plan_sha=sha(a.workspace/'plan.json');manifest=json.loads((base/'manifest.json').read_text('utf8'))
        old=(base/'stage-simple.bin').read_bytes();assert sha(base/'stage-simple.bin')==manifest['stage-simple.bin']
        n,offset,m,end=visual_parts(old);assert old[end:]==bytes(8)
        maximum=0
        known={'visuals.bin','stage-simple.bin','stage-2d.bin','select-localized.bin','menu-extra.bin','replay-select.bin','story-select.bin','actor-extra.bin','story-portraits.bin','practice-ui.bin','tutorial-ui.bin','ending-ui.bin','combat-extra.bin','ending-type1.bin'}
        for file in base.iterdir():
            if file.name not in known and not re.fullmatch(r'stage-extra-\d+\.bin',file.name):continue
            raw=file.read_bytes()
            if raw[:8]!=b'TH155V02':continue
            _,at,size,_=visual_parts(raw)
            maximum=max(maximum,max((struct.unpack_from('<I',raw,at+4+12*i)[0]for i in range(size)),default=0))
        atlas=maximum+1;registered=set()
        for name in ['select-data.nut','hud-data.nut','talk-textures.nut']:
            text=re.sub(r'\\x([0-9a-fA-F]{2})',lambda m:chr(int(m[1],16)),(base/name).read_text('ascii'))
            registered.update(re.findall(r'data/background/min/[^"\s]+\.dds',text))
        g=GameResources(a.game);textures=[];images=[];bindings={};sources=[]
        for stage in range(100):
            path=f'data/background/min/{stage:02d}.dds'
            if path_id(path.encode('ascii'))not in g.files:continue
            raw=g.read(path);assert raw[:4]==b'DDS 'and raw[84:88]in [b'DXT1',b'DXT5']
            height,width=struct.unpack_from('<II',raw,12);block,fmt=(8,71)if raw[84:88]==b'DXT1'else(16,77)
            size=((width+3)//4)*((height+3)//4)*block;pixels=raw[128:128+size];assert len(pixels)==size
            sources.append(dict(path=path,stage=stage,sha256=hashlib.sha256(raw).hexdigest(),width=width,height=height,retained_binding=path in registered))
            if path in registered:continue
            index=len(images);textures.append(struct.pack('<4I',width,height,fmt,size)+pixels)
            images.append(struct.pack('<3I',atlas,index,n+index));bindings[path]=[atlas,index,width,height]
        assert len(sources)==34 and len(bindings)==33 and len(registered)==1
        bundle=b'TH155V02'+struct.pack('<I',n+len(textures))+old[12:offset]+b''.join(textures)+struct.pack('<I',m+len(images))+old[offset+4:end]+b''.join(images)+old[end:]
        table=(base/'talk-textures.nut').read_bytes();assert sha(base/'talk-textures.nut')==manifest['talk-textures.nut']
        extended=b'local data=(function(){'+table+b'})();\n'+''.join('data['+expression(k)+'] <- '+expression(v)+';\n'for k,v in bindings.items()).encode('ascii')+b'return data;\n'
        changed={'stage-simple.bin':bundle,'talk-textures.nut':extended}
        out.mkdir()
        for file in base.iterdir():
            if not file.is_file()or file.name in {*changed,'manifest.json'}:continue
            if file.name in PRIVATE:shutil.copyfile(file,out/file.name)
            else:os.link(file,out/file.name)
        for name,raw in changed.items():(out/name).write_bytes(raw);manifest[name]=sha(out/name)
        write(out/'manifest.json',manifest)
        previous=a.proof.with_name(a.proof.stem+'-previous-workspace.json');shutil.copyfile(a.workspace/'plan.json',previous)
        plan=json.loads(previous.read_text('utf8'))
        for name in [*changed,'manifest.json']:
            temp=lease.bank/(name+'.generation-new');shutil.copyfile(out/name,temp);os.replace(temp,lease.bank/name)
        plan.update(source_assets=str(out),manifest_sha256=sha(out/'manifest.json'),generation_parent_plan_sha256=sha(previous),generation_preparation=str(a.proof))
        temp=a.workspace/'plan.generation-new.json';write(temp,plan);os.replace(temp,a.workspace/'plan.json')
        assert sha(base/'stage-simple.bin')==json.loads((base/'manifest.json').read_text('utf8'))['stage-simple.bin']
        report=dict(passed=True,scope=__doc__,base=str(base.relative_to(ROOT)),output=str(out.relative_to(ROOT)),base_manifest_sha256=sha(base/'manifest.json'),manifest_sha256=sha(out/'manifest.json'),verified_parent_workspace_plan_sha256=inherited_plan_sha,previous_workspace_plan=str(previous),sources=sources,prepared_total=len(sources),new_bindings=len(bindings),retained_image_slots=m,added_atlas=atlas,bindings=bindings,changed_resources=list(changed),original_top_level_BC_blocks_preserved=True,inherited_immutable_resources_reused=True,native_binaries_changed=False,preparer_sha256=sha(Path(__file__)),natural_mode_or_GPU_accepted=False)
        write(a.proof,report);print(json.dumps({k:report[k]for k in ['passed','prepared_total','new_bindings','added_atlas','manifest_sha256']}))
    finally:lease.close()


if __name__=='__main__':main()
