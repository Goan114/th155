"""Build the offline browser entry using only this machine's game resources."""
import argparse
import base64
import csv
import hashlib
import json
import struct
import zlib
from pathlib import Path, PurePosixPath

from actor_sprites import GameResources, bitmap, image_url, sprites, sprite_layers
from pat_timing import PAT_SHA, Reader, read_actor
from shrine_mesh import background
from eft_info import point_materials

ROOT = Path(__file__).resolve().parents[1]
MOTIONS = [290,9010,9011,9019,40,41,1300,1310,210,0,1,2,9,10,11,18,19,20,30,31,32,35,36,37,120,121,131,200,201,211,212,1000,1100,1110,1500,1600,1700,1710,1720,1730,1740,3000,3009,1800,1801,1802,1809,2000,2001,2002,2003,2004,2005,2020,2025,2026,213,220,225,300,301,312,3910,3917]
SCRIPTS = {
    "th155.pak/131908b5.bin", "th155.pak/ce63a6e2.bin",
    "th155.pak/468d3037.bin", "th155b.pak/77689bc4.bin", "th155.pak/5c3ef194.bin",
    "th155b.pak/d51de161.bin", "th155b.pak/9365be9c.bin", "th155b.pak/6c21aae0.bin",
    "th155.pak/4398f3a3.bin",
    "th155b.pak/31896cb2.bin", "th155b.pak/7f3791a8.bin", "th155.pak/4d7c7fa9.bin",
    "th155b.pak/24ffc84a.bin", "th155.pak/6830677d.bin", "th155.pak/0d0ca812.bin",
    "th155.pak/1f25f22e.bin", "th155b.pak/de387d83.bin", "th155.pak/361a6a26.bin", "th155b.pak/d4647d08.bin", "th155.pak/67343ec3.bin", "th155b.pak/9411b2ca.bin",
    "th155b.pak/6f86aabe.bin", "th155b.pak/8debd698.bin", "th155b.pak/fbf40c97.bin",
    "th155.pak/a93a67bd.bin", "th155b.pak/f02f03d2.bin", "th155b.pak/fd6227a9.bin",
    "th155b.pak/9b2f308b.bin",
    "th155b.pak/07fcabc4.bin", "th155.pak/7ca19680.bin", "th155.pak/bdc10be7.bin",
    "th155b.pak/57951563.bin",
    "th155b.pak/c0562d7e.bin", "th155.pak/80b73cf8.bin", "th155.pak/b798bd3f.bin",
    "th155b.pak/f6cb92a1.bin",
    "th155.pak/3b445b07.bin", "th155b.pak/a5123f8c.bin", "th155b.pak/c2ae906a.bin",
    "th155b.pak/30f25ad1.bin",
    "th155.pak/3d3cbe56.bin", "th155b.pak/88126609.bin",
    "th155b.pak/9fbfcc21.bin",
    "th155b.pak/73dcdff8.bin",
    "th155b.pak/316a508d.bin",
    "th155b.pak/bd3d9534.bin",
}


def pattern(pak,name,motions):
    digest, stock=read_actor(pak,name)
    if digest!=PAT_SHA[name]:
        raise ValueError(f"unexpected {name} PAT")
    result=[]
    for motion in motions:
        takes=[]
        for take in stock[motion]:
            keys=[]
            end=0
            for key in take.keys:
                end+=100*key.duration
                shapes=[]
                for boxes in key.boxes:
                    rectangles=[]
                    for box in boxes:
                        if box.kind not in (0,1) or box.angle or (box.kind==1 and box.half_width!=box.half_height):
                            raise ValueError(f"unimplemented collision shape {name}/{motion}: {box}")
                        rectangles.append(list(box[1:5])+([box.kind] if box.kind else []))
                    shapes.append(rectangles)
                keys.append([end,*shapes,[*key.combat,key.flags[1]],key.points,key.flags[0]])
            cancel_level=(take.info>>16)&0xffff
            if cancel_level>=0x8000:cancel_level-=0x10000
            takes.append([int(take.loop),keys,end,cancel_level])
        result.append([motion,takes])
    return result


def spell_costs(resources, name):
    payload=resources.read(f"data/spell/{name}.csv")
    packed,size=struct.unpack_from("<II",payload,5)
    data=zlib.decompress(payload[13:])
    if payload[:5]!=b"TFCS\0" or len(payload)!=13+packed or len(data)!=size:
        raise ValueError("unexpected spell table")
    reader=Reader(data)
    rows=[[bytes(reader.read(reader.number(4))).decode("cp932") for _ in range(reader.number(4))]
          for _ in range(reader.number(4))]
    if reader.pos!=len(data) or rows[0][-1]!="sp" or rows[1][-1]!="i":
        raise ValueError("unexpected spell table schema")
    return [int(row[-1]) for row in rows[2:]]


def win_message_files(resources):
    """Keep the original roster, CSV row order and encoded message bytes."""
    from closure import Closure
    names=Closure(resources.read('data/script/name.nut')).functions[0][1]
    characters=[name.decode('ascii')for name in names[1:names.index(b'character_name_b')]]
    files={};csv_files={}
    for kind in ('rate','message'):
        for character in characters:
            path=f'data/win/{kind}/{character}.csv';payload=resources.read(path)
            packed,size=struct.unpack_from('<II',payload,5);data=zlib.decompress(payload[13:])
            if payload[:5]!=b'TFCS\0' or len(payload)!=13+packed or len(data)!=size:raise ValueError('unexpected result CSV')
            reader=Reader(data)
            for row in range(reader.number(4)):
                for cell in range(reader.number(4)):reader.read(reader.number(4))
            if reader.pos!=len(data):raise ValueError('trailing result CSV data')
            filename=f'/win-{kind}-{character}.bin';files[filename]=data;csv_files[path]=filename
    files['/win-csv-files.nut']=('return '+json.dumps(csv_files,separators=(',',':'))+';').encode()
    return files


def pack(game, native_graphics=False, select_menu=False):
    baseline=json.loads((ROOT/"evidence/version.json").read_text(encoding="utf8"))["files"]
    for name in ("th155.pak","th155b.pak"):
        with (game/name).open("rb") as stream:
            digest=hashlib.file_digest(stream,"sha256").hexdigest()
        if digest!=baseline[name]["sha256"]:
            raise ValueError(f"archive differs from the local baseline: {name}")
    files={}
    resources=GameResources(game)
    if native_graphics:
        files['/talk-font.bmp']=resources.read('data/font/talk_font.bmp')
        files['/font_host.nut']=(ROOT/'src/font_host.nut').read_bytes()
        files['/ui_render.nut']=(ROOT/'src/ui_render.nut').read_bytes()
        fonts={'data/font/talk_font.bmp':[0,'/talk-font.bmp']}
        for index,name in enumerate(('font_texture_outline24.bmp','font_texture_outline16_600.bmp','spell_font.bmp'),1):
            filename=f'/font-{index}.bmp';fonts['data/font/'+name]=[index,filename];files[filename]=resources.read('data/font/'+name)
        files['/font-files.nut']=('return '+json.dumps(fonts,separators=(',',':'))+';').encode()
    files['/marisa_shotFire.eft']=resources.read('data/effect/marisa_shotFire.eft')
    files['/recover.eft']=resources.read('data/effect/recover.eft')
    files['/dashFront.eft']=resources.read('data/effect/dashFront.eft')
    files['/dashLine.eft']=resources.read('data/effect/dashLine.eft')
    files['/kanzen_hyouiB.eft']=resources.read('data/effect/kanzen_hyouiB.eft')
    files['/stun_star.eft']=resources.read('data/effect/stun_star.eft')
    files['/hyoui_aura.eft']=resources.read('data/effect/hyoui_aura.eft')
    for name in ('low','mid','high','upper','front','under'):files['/hit_spark_'+name+'.eft']=resources.read('data/effect/hit_spark_'+name+'.eft')
    with (ROOT/"evidence/scripts.tsv").open(encoding="utf8") as stream:
        rows=list(csv.DictReader(stream,delimiter="\t"))
    for relative in sorted(SCRIPTS):
        pak, filename=relative.split("/")
        rid=filename.split(".")[0]
        row,=[r for r in rows if r["id"]==rid and r["archive"]==pak]
        data=resources.read(row["path"])
        if hashlib.sha256(data).hexdigest()!=row["sha256"]:
            raise ValueError(f"unexpected script {row['path']}")
        files["/"+filename]=data
    from extract_closure import extract
    for function,name in [('Update','update'),('ResetReserve','reset'),('ResetAllReserve','reset-all')]:
        files['/input-command-'+name+'.bin']=extract(files['/73dcdff8.bin'],function)
    files['/graphics-ShowActor.bin']=extract(resources.read('data/script/graphics.nut'),'ShowActor')
    for name in ("ground_reaction","reimu_volley","skill_host","battle_host","battle_world","camera_host","gauge_host","occult_power","trail_host","recovery_effect","player_free","round_host","screen_fade","graphics_visibility","effect_camera_host","result_message","input_command"):
        path=ROOT/"src"/(name+".nut")
        files["/"+path.name]=path.read_bytes()
    files.update(win_message_files(resources))
    names=["marisa","reimu"]
    requested=[MOTIONS+[9020,1211,1212,1222,1235,1750,2008,2009,3010,6010,3030,3031,3032,6030,2010,2011,2018,2028,2029],MOTIONS+[9020,1211,1212,1221,1222,1231,2007,2008,2009,3020,3030,2010,2011,2019,2028,2029]]
    if select_menu:
        for motions in requested:motions.extend([9000,9001,9002])
    pats=[pattern(game/"th155b.pak",name,m) for name,m in zip(names,requested)]
    seed=json.loads((ROOT/"evidence/idle.json").read_text())["replay"]["seed"]
    files["/stage.nut"]=("return "+json.dumps([861,pats,seed],separators=(",",":"))+";").encode()
    # Fixed reference teams use colors 0/1; slave palettes have an additional 100.
    palette_ids=[(100,1),(0,101)]
    visual=[sprites(resources,name,m+[8010,8011],ids,take_limits={2009:7} if name=="marisa" else None,native=native_graphics)
            for name,m,ids in zip(names,requested,palette_ids)]
    muzzle,=visual[0]['effects']['2009/4']
    if muzzle['resource']!='marisa_shotFire.eft':
        raise ValueError('unexpected muzzle effect reference')
    files['/effect-layer.nut']=('return '+json.dumps(muzzle['matrix'])+';').encode()
    materials,point_images=point_materials(resources,'data/effect/marisa_shotFire.eft',(0,1,2,3))
    for index,material in materials.items():
        material.update(geometry='billboard' if index=='2' else 'directional',animated=index=='0')
    image_slots={}
    for resource,image in point_images.items():
        image_slots[resource]=len(visual[0]['images'])
        visual[0]['images'].append(image_url(image))
    for material in materials.values():
        material['image']=image_slots[material['resource']]
    visual[0]['points']=materials
    directory=PurePosixPath("data/actor/status")
    geometry=[]
    for name in ("gauge","gauge_sp","combo"):
        data=resources.read(str(directory/(name+".pat")))
        motions=Reader(data).parse()
        atlas=sprite_layers(resources,directory,data,motions,[None])
        dimensions=[]
        for motion,takes in motions.items():
            entries=[]
            for take,frames in zip(takes,atlas["frames"][motion],strict=True):
                layer,=frames[0]
                entries.append([layer[3],take.keys[0].points])
            dimensions.append([motion,entries])
        geometry.append(dimensions)
        visual.append(atlas)
    costs=[spell_costs(resources,name) for name in names]
    cards=[]
    gauge_texture="data/actor/status/texture/gauge.png"
    textures=[[gauge_texture,2,0,*bitmap(resources.read(gauge_texture),None).size]]
    for name,values in zip(names,costs):
        for i in range(len(values)):
            path=f"data/spell/{name}_{i}.png"
            card=bitmap(resources.read(path),None)
            textures.append([path,4,len(cards),*card.size])
            cards.append(image_url(card))
    combo=visual.pop()
    visual.append({"images":cards})
    common_dir=PurePosixPath("data/actor/common")
    common=resources.read(str(common_dir/"common.pat"))
    visual.append(sprite_layers(resources,common_dir,common,[190,1010],[None],take_limits={190:3}))
    visual.append(combo)
    takes=Reader(common).parse()[190]
    files["/power-timing.nut"]=("return "+json.dumps([[take.loop and 1 or 0,
        [key.duration for key in take.keys]] for take in takes])+";").encode()
    files["/charge-timing.nut"]=("return "+json.dumps([[int(t.loop),[k.duration for k in t.keys]]
        for t in Reader(common).parse()[1010]])+";").encode()
    files["/hud-data.nut"]=("return "+json.dumps([geometry,costs,textures],separators=(",",":"))+";").encode()
    effect_dir=PurePosixPath('data/actor/effect')
    effect_pat=resources.read(str(effect_dir/'effect.pat'))
    effect_motions=Reader(effect_pat).parse()
    files['/effect-timing.nut']=('return '+json.dumps([[m,[[int(t.loop),[k.duration*100 for k in t.keys],
        sum(k.duration for k in t.keys)*100] for t in effect_motions[m]]] for m in (0,3,4,14,20,21,31,32,38,39,42,51,52,58,73,301,1000,1001,1003,1010)],separators=(',',':'))+';').encode()
    recovery_materials,recovery_images=point_materials(resources,'data/effect/recover.eft',(0,1,2,3))
    recovery_visual={'images':[],'points':recovery_materials}
    slots={}
    for resource,img in recovery_images.items():
        slots[resource]=len(recovery_visual['images']);recovery_visual['images'].append(image_url(img))
    for material in recovery_materials.values():material['image']=slots[material['resource']]
    visual.append(recovery_visual)
    visual.append(sprite_layers(resources,effect_dir,effect_pat,[301],[None]))
    change_materials,change_images=point_materials(resources,'data/effect/kanzen_hyouiB.eft',(0,1,2,4))
    change_visual={'images':[],'points':change_materials};slots={}
    for resource,img in change_images.items():
        slots[resource]=len(change_visual['images']);change_visual['images'].append(image_url(img))
    for material in change_materials.values():material['image']=slots[material['resource']]
    visual.append(change_visual)
    aura_materials,aura_images=point_materials(resources,'data/effect/hyoui_aura.eft',(0,1))
    aura_visual={'images':[],'points':aura_materials};slots={}
    for resource,img in aura_images.items():
        slots[resource]=len(aura_visual['images']);aura_visual['images'].append(image_url(img))
    for material in aura_materials.values():material['image']=slots[material['resource']]
    visual.append(aura_visual)
    visual.append(sprite_layers(resources,effect_dir,effect_pat,[0],[None],take_limits={0:2}))
    for name,indices in [('low',(0,1,3)),('mid',(0,1,3,4)),('high',(0,1,3,4)),('upper',(0,1,3,5)),('front',(0,1,3,4)),('under',(0,1,3,5))]:
        materials,images=point_materials(resources,'data/effect/hit_spark_'+name+'.eft',indices)
        slots={resource:i for i,resource in enumerate(images)}
        for material in materials.values():material['image']=slots[material['resource']]
        visual.append({'points':materials,'images':[image_url(image) for image in images.values()]})
        if name=='front':
            from eft_info import nhtex_image
            visual[-1]['ringImage']=len(visual[-1]['images'])
            visual[-1]['images'].append(image_url(nhtex_image(resources.read('data/effect/Texture/Effect/loop_fire0000.nhtex'))))
    visual.append(sprite_layers(resources,effect_dir,effect_pat,[20,21,73,1001,1003,1010],[None]))
    materials,images=point_materials(resources,'data/effect/stun_star.eft',(0,))
    slots={resource:i for i,resource in enumerate(images)}
    for material in materials.values():material['image']=slots[material['resource']]
    visual.append({'points':materials,'images':[image_url(image) for image in images.values()]})
    dash_texture=resources.read('data/effect/Texture/Effect/dash_wave0000.nhtex')
    dash_image=nhtex_image(dash_texture)
    visual.append({'images':[image_url(dash_image)]})
    materials,images=point_materials(resources,'data/effect/dashLine.eft',(0,))
    materials['0']['image']=0
    visual.append({'points':materials,'images':[image_url(next(iter(images.values())))]})
    files['/round_ko.eft']=resources.read('data/effect/round_ko.eft')
    materials,images=point_materials(resources,'data/effect/round_ko.eft',tuple(range(6)))
    for material in materials.values():material['image']=0
    visual.append({'points':materials,'images':[image_url(next(iter(images.values())))]})
    spell=sprite_layers(resources,effect_dir,effect_pat,[42],[None],native=native_graphics)
    defaults=[]
    for identity,layers in spell['dynamic'].items():
        _,take=map(int,identity.split('/'));record=layers[0]['keys'][0]
        defaults.append([take,[*record['texture'][1:],*record['parameters'][:2]]])
    files['/effect-dynamic.nut']=('return '+json.dumps(defaults,separators=(',',':'))+';').encode()
    visual.append(spell)
    for name,indices in [('round_'+str(n)+'_long',tuple(range(14))) for n in range(1,6)]+[('round_fight',(0,1,2,3,4,5,7))]:
        path='data/effect/'+name+'.eft';files['/'+name+'.eft']=resources.read(path)
        materials,images=point_materials(resources,path,indices)
        slots={resource:i for i,resource in enumerate(images)}
        for material in materials.values():material['image']=slots[material['resource']]
        visual.append({'points':materials,'images':[image_url(image) for image in images.values()]})
    files['/kanzen_hyoui.eft']=resources.read('data/effect/kanzen_hyoui.eft')
    materials,images=point_materials(resources,'data/effect/kanzen_hyoui.eft',(0,1,2))
    slots={resource:i for i,resource in enumerate(images)}
    for material in materials.values():material['image']=slots[material['resource']]
    visual.append({'points':materials,'images':[image_url(image) for image in images.values()]})
    for name in ('round_timeup','round_draw'):
        path='data/effect/'+name+'.eft';files['/'+name+'.eft']=resources.read(path)
        materials,images=point_materials(resources,path,(0,1))
        slots={resource:i for i,resource in enumerate(images)}
        for material in materials.values():material['image']=slots[material['resource']]
        visual.append({'points':materials,'images':[image_url(image) for image in images.values()]})
    if native_graphics:
        from talk_resources import runtime
        talk_files,talk_art=runtime(resources,len(visual));files.update(talk_files);visual.append(talk_art)
        if select_menu:
            from select_resources import prepare,localized
            select_files,select_art,select_sources=prepare(resources,len(visual))
            files.update(select_files);visual.extend(select_art)
            localized_files,localized_art,_=localized(resources,len(visual))
            files.update(localized_files);visual.extend(localized_art)
            files['/select_host.nut']=(ROOT/'src/select_host.nut').read_bytes()
            files['/parent_select.nut']=(ROOT/'src/parent_select.nut').read_bytes()
            files['/bgm-title.bin']=resources.read('data/actor/status/bgm_title.nut')
            files['/vs-scene.bin']=resources.read('data/script/scene/vs.nut')
    return {name:base64.b64encode(data).decode() for name,data in files.items()},visual,background(resources,native=native_graphics)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("game",type=Path)
    args=parser.parse_args()
    files,images,shrine=pack(args.game)
    dest=ROOT/"build/browser"
    html=(ROOT/"src/battle.html").read_text("utf8")
    for marker,value in [("/*RUNTIME*/",(dest/"runtime.js").read_text("utf8")),
                         ("/*FILES*/",json.dumps(files)),("/*SPRITES*/",json.dumps(images)),
                         ("/*SHRINE*/",json.dumps(shrine)),
                         ("/*BACKGROUND*/",(ROOT/"src/shrine.js").read_text("utf8")),
                         ("/*GAUGE*/",(ROOT/"src/gauge.js").read_text("utf8")),
                         ("/*TRAIL*/",(ROOT/"src/trail.js").read_text("utf8")),
                         ("/*EFFECT*/",(ROOT/"src/effect.js").read_text("utf8"))]:
        html=html.replace(marker,value.replace("</script","<\\/script"))
    notice=(ROOT/"reference/SQUIRREL3/COPYRIGHT").read_text(encoding="utf8")
    notice+='\nBullet 2.83.7 (2fb92bc40c16e4da5a9018479d4a8e1899702ab8)\n'+(ROOT/'reference/bullet-2.83.7/LICENSE.txt').read_text('utf8')
    html=html.replace("</html>", "<!-- Squirrel VM license\n"+notice+"\n-->\n</html>")
    (dest/"battle.html").write_text(html,encoding="utf8")
    print(dest/"battle.html")


if __name__=="__main__":
    main()
