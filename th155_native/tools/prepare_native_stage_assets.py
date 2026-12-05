"""Add original stage scripts and native model geometry to a prepared bank.

Stage selection and initialization remain owned by the original scene scripts.
This exports resources;it does not select a stage or inject a scene callback.
"""
import argparse,base64,hashlib,json,os,shutil,struct
from pathlib import Path
from actor_sprites import GameResources
from closure import Closure
from native_visuals import write_visuals,maximum_atlas
from pak_index import path_id,read_index
from shrine_mesh import background
from talk_resources import expression
from native_stage_materials import material_bindings

ROOT=Path(__file__).resolve().parents[1]
def sha(path):
    with Path(path).open('rb')as f:return hashlib.file_digest(f,'sha256').hexdigest()

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ['game','base','output']:parser.add_argument('--'+name,type=Path,required=True)
    selection=parser.add_mutually_exclusive_group(required=True)
    selection.add_argument('--stage',type=int,action='append')
    selection.add_argument('--all-stages',action='store_true',help='Prepare models and direct DDS dependencies for every original stage script;retain existing model IDs.')
    args=parser.parse_args()
    version=json.loads((ROOT/'evidence/version.json').read_text('utf8'))['files']
    for name in ['th155.exe','th155.pak','th155b.pak']:assert sha(args.game/name)==version[name]['sha256']
    manifest=json.loads((args.base/'manifest.json').read_text('utf8'))
    assert all(sha(args.base/name)==h for name,h in manifest.items())
    resources=GameResources(args.game);sources={};files={};scripts={};model_paths=set();texture_paths=set()
    def read(path):
        raw=resources.read(path);sources[path]=dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest());return raw
    stages={};stage_textures={};stage_bindings={};directory_names={}
    for pak in ['th155.pak','th155b.pak']:
        with(args.game/pak).open('rb')as stream:_,_,names=read_index(stream)
        directory_names.update(names)
    for i in range(100):
        path=f'data/script/background/bg{i:02d}.nut'
        if path_id(path.encode('ascii'))not in resources.files:continue
        raw=read(path);name=f'stage-script-bg{i:02d}.bin';files[name]=raw;scripts[path]='/'+name
        models=sorted({value.decode('cp932')for _,literals,_ in Closure(raw).functions for value in literals if isinstance(value,bytes)and value.endswith(b'.msh')})
        stages[i]=models
        stage_bindings[i]=material_bindings(raw)if any(b'SetMaterialByName'in f[1]for f in Closure(raw).functions)else []
        stage_textures[i]={value.decode('cp932')for _,literals,_ in Closure(raw).functions for value in literals if isinstance(value,bytes)and value.endswith(b'.dds')}
    for name in ['bg_min.nut','bg_min_43.nut','bg_min_46.nut']:
        path='data/script/background/'+name
        if path_id(path.encode('ascii'))in resources.files:
            file='stage-script-'+name[:-4]+'.bin';files[file]=read(path);scripts[path]='/'+file
    if args.all_stages:args.stage=sorted(stages)
    bindings=[]
    for i in args.stage:
        if i not in stages:raise ValueError('original stage script absent: '+str(i))
        model_paths.update(stages[i])
        texture_paths.update(stage_textures[i])
        bindings.extend(stage_bindings[i])
    sequence_paths={}
    material_textures={}
    for binding in bindings:
        folder=binding['folder'];frames=sorted({p.decode('cp932')for p in directory_names.values()if p.startswith(folder.encode('cp932')+b'/')and p.endswith(b'.dds')})
        if not frames:raise ValueError('Original material directory has no DDS frames: '+folder)
        sequence_paths[folder]=frames;texture_paths.update(frames)
        material_textures[binding['material']]=frames[0]
    model_paths.discard('data/background/bg01/bg01.msh')
    files['native-stage-scripts.nut']=('return '+expression(scripts)+';\n').encode('ascii')
    files['actor-module.bin']=read('data/script/actor.nut')
    files['actor-initialize.bin']=read('data/actor/initialize.nut')
    baseline=dict(id=0,sha256=hashlib.sha256(read('data/background/bg01/bg01.msh')).hexdigest())
    # Keep the existing shrine's actual exported count,not an assumed mesh count.
    data=(args.base/'stage-models.bin').read_bytes();assert data[:8]==b'TH155M01'
    baseline['mesh_count']=struct.unpack_from('<I',data,8)[0]
    # Extend an existing bank without renumbering/rebuilding its retained
    # models. Its source report must describe the exact loaded model table.
    inherited_path=args.base/'stage-source-report.json'
    inherited=json.loads(inherited_path.read_text('utf8'))if inherited_path.exists()else {'models':{'data/background/bg01/bg01.msh':baseline}}
    models=inherited['models']
    textures=inherited.get('textures',{})
    sequences=inherited.get('sequences',{})
    def table():return dict(models=models,**({'textures':textures}if textures else {}),**({'sequences':sequences}if sequences else {}))
    prior_table=args.base/'stage3d-data.nut'
    assert models['data/background/bg01/bg01.msh']==baseline
    for path,pin in inherited.get('source_resources',{}).items():sources.setdefault(path,pin)
    prior_catalog_path=args.base/'stage-model-catalog.bin'
    prior_catalog=prior_catalog_path.read_bytes()if prior_catalog_path.exists()else b'TH155S01'+struct.pack('<I',0)
    assert prior_catalog[:8]==b'TH155S01';catalog=[];offset=12
    for _ in range(struct.unpack_from('<I',prior_catalog,8)[0]):
        index,size=struct.unpack_from('<II',prior_catalog,offset);offset+=8
        name=prior_catalog[offset:offset+size].decode('ascii');offset+=size
        assert Path(name).name==name and name in manifest
        catalog.append((index,name))
    assert offset==len(prior_catalog)
    loaded_ids={0,*[i for i,_ in catalog]}
    # Older exporters accidentally hardlinked this diagnostic report before
    # overwriting it. The immutable loaded table/catalog remain authoritative.
    # Only recover extra report records when the filtered table matches exactly.
    unloaded_report_models=[path for path,value in models.items()if value['id']not in loaded_ids]
    models={path:value for path,value in models.items()if value['id']in loaded_ids}
    assert loaded_ids=={value['id']for value in models.values()}
    if prior_table.exists():assert prior_table.read_bytes()==('return '+expression(table())+';\n').encode('ascii')
    retained_models=len(models);first_new_id=max(x['id']for x in models.values())+1
    identity=[1,0,0,0,0,1,0,0,0,0,1,0,0,0,0,1]
    class RecordingResources:
        files=resources.files
        def read(self,path):return read(path)
    args.output.mkdir()
    # Preserve original BC1/BC3 top-level blocks,including their alpha. Reuse
    # one supplemental atlas,retaining all inherited texture indices.
    retained_textures=len(textures)
    if textures:
        atlas=next(iter(textures.values()))[0]
        assert all(v[0]==atlas and v[1]==i for i,v in enumerate(textures.values()))
    else:
        visual_names={'visuals.bin','stage-simple.bin','select-localized.bin','menu-extra.bin','replay-select.bin','story-select.bin','actor-extra.bin','story-portraits.bin'}
        atlas=max(4096,1+max(maximum_atlas(p)for p in args.base.glob('*.bin')if p.name in visual_names))
    images=[]
    for path in [*textures,*sorted(texture_paths-set(textures))]:
        raw=read(path)
        if raw[:4]!=b'DDS ' or len(raw)<128 or raw[84:88]not in (b'DXT1',b'DXT5'):raise ValueError('unsupported stage2D DDS: '+path)
        height,width=struct.unpack_from('<II',raw,12);fmt,block=(71,8)if raw[84:88]==b'DXT1'else(77,16)
        size=((width+3)//4)*((height+3)//4)*block;pixels=raw[128:128+size]
        if len(pixels)!=size:raise ValueError('truncated stage2D DDS: '+path)
        index=len(images);entry=[atlas,index,width,height]
        if path in textures:assert textures[path]==entry
        else:textures[path]=entry
        images.append(dict(width=width,height=height,format=fmt,pixels=base64.b64encode(pixels).decode('ascii')))
    for folder,paths in sequence_paths.items():sequences[folder]=[textures[p]for p in paths]
    generated_visuals=set()
    if images:
        write_visuals([dict(images=images)],dict(textures=[],meshes=[]),args.output/'stage-2d.bin',supplemental=True,first_atlas=atlas)
        manifest['stage-2d.bin']=sha(args.output/'stage-2d.bin');generated_visuals.add('stage-2d.bin')
    new_model_paths=sorted(model_paths-set(models))
    generated_models=set()
    for index,path in enumerate(new_model_paths,first_new_id):
        try:scene=background(RecordingResources(),native=True,model=path,root_matrix=identity,material_textures=material_textures)
        except (ValueError,KeyError)as error:raise ValueError(path+': '+str(error))from error
        name=f'stage-extra-{index}.bin';write_visuals([],scene,args.output/name,supplemental=True)
        generated_models.add(name)
        manifest[name]=sha(args.output/name)
        models[path]=dict(id=index,mesh_count=len(scene['meshes']),sha256=sources[path]['sha256'])
        if scene['unbound_materials']:models[path]['unbound_materials']=scene['unbound_materials']
        mesh_order=sorted(scene['meshes'],key=lambda m:m['name'].encode('cp932'))
        models[path]['materials']=[[(-path_id(name.encode('cp932')))&0xffffffff for name in m['material_names']]for m in mesh_order]
        models[path]['dynamic_meshes']=[i for i,m in enumerate(mesh_order)if any(name in material_textures for name in m['material_names'])]
        models[path]['mesh_sort']=[m['center']+m['matrix']for m in mesh_order]
        catalog.append((index,name))
    catalog_bytes=bytearray(b'TH155S01'+struct.pack('<I',len(catalog)))
    for index,name in catalog:
        encoded=name.encode('ascii');catalog_bytes+=struct.pack('<II',index,len(encoded))+encoded
    files['stage-model-catalog.bin']=bytes(catalog_bytes)
    files['stage3d-data.nut']=('return '+expression(table())+';\n').encode('ascii')
    for name in ['native_battle_services.nut','actor_definition_host.nut','stage3d_host.nut','story_scene_host.nut','session_host.nut','battle_host.nut','replay_host.nut','select_host.nut','ui_render.nut']:
        files[name]=(ROOT/'src'/name).read_bytes()
    for path in args.base.iterdir():
        if not path.is_file()or path.name in set(files)|generated_models|generated_visuals|{'manifest.json','system.dat','score.dat','config.ini','stage-source-report.json'}:continue
        os.link(path,args.output/path.name)
    for name in ['system.dat','score.dat','config.ini']:
        if(args.base/name).exists():shutil.copyfile(args.base/name,args.output/name)
    for name,raw in files.items():
        (args.output/name).write_bytes(raw);manifest[name]=hashlib.sha256(raw).hexdigest()
    (args.output/'manifest.json').write_text(json.dumps(manifest,indent=2)+'\n','utf8')
    report=dict(stage_ids=args.stage,original_available_stage_ids=sorted(stages),scripts=len(scripts),models=models,textures=textures,sequences=sequences,material_bindings=bindings,retained_textures=retained_textures,retained_models=retained_models,new_model_paths=new_model_paths,unloaded_inherited_report_models=unloaded_report_models,base_manifest_sha256=sha(args.base/'manifest.json'),manifest_sha256=sha(args.output/'manifest.json'),source_resources=sources,original_script_execution_preserved=True,stage_or_actor_selection_changed=False,model_animation_or_pixel_parity_accepted=False)
    (args.output/'stage-source-report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n','utf8')
    assert all(sha(args.output/name)==h for name,h in manifest.items())
    print(json.dumps(dict(scripts=len(scripts),new_models=len(new_model_paths),retained_models=retained_models,stage_ids=args.stage,manifest_files=len(manifest))))

if __name__=='__main__':main()
