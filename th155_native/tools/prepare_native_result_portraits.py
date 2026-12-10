"""Fill original left/right result portrait definitions, retaining existing image aliases.
Only missing JSON definitions are added; original absent name images stay absent.
"""
import base64,hashlib,json,zlib
from pathlib import PurePosixPath
from pak_index import path_id

ROSTER="reimu marisa ichirin hijiri futo miko nitori koishi mamizou kokoro kasen mokou sinmyoumaru usami udonge doremy tenshi yukari jyoon".split()
# Historical registry contains generated path aliases only, no images or PAT data.
BASE85='c-qxj+it=z41MP-P@g~=8@(i<VtmQiL+M3Af--fjGzszVYZ9jo(2X+1G<&E@UDxqBjvXiL4so;_Cs7%#CRvro<@S(IrpFzkxJb*Y$j8SwXZ=Nk`f}G_4DMc5-%0&U<(;PTosfG{hsJPaaHT!ob31c2mh--H<Tq+up}(nR2|U;OG_0>g^Dorw)pCC>?Ft`>u={i`CgBse>%+4LIxsf3E54`TmoML=;Bkk;LqHb=muDVVGoB~q%-3u@B3Ayem{8*t^vA}1WZ<ii6KT7_=YkCti=X5eIEWb>f^)Dd;=spYH{N03p@!lDw#7Zx;?gC@z`+c~Wdpet%6#}WPJMMT@Gh?Ko|dQSWV#&jwfRrb6D@t9gs76xEW7vWUO*qe&c@EmzWUt8v*K{r&px8EOpE+EuS#b*f-Zt1SdMO^>0Jaj@U7qK_9^PZTaCCt0^=Y#i98NMUC9C<z-{Neh-ugG=dm-0Gt&zFLjHa<)-D$=@!lKjTZ=;DjISlk#RBoGPUlShD5AQ<jni4Reb7|Zcvlda!4T?UOWXYIDlvV+-O(-^;(;oI(g|DfyIA-kZ)gMqdS+AEG!GsY4=P0$=RBA!;ikFpvABq&(^q?B3poe|=HREj%n)1<?B#x=tr-^AN{YpU>YEc7Fal?Yy<9L$xUeZt7MPrbZJyXVC&B^o+cXbc%)T<YsF}p--V(3BOf}~+`}<25vB%W+skZl3E@FS#mj~NwMS#f%>^0OrT-6NyT;28>g4KUE$1o|*aT5j?SUsqi6M=UA%i5zSTe)C}T&Vw<RPSLk4_JMtIIbkx`R_kiW4n6Lj-$>q(KmA5ZWj'
BASE_REGISTRY=zlib.decompress(base64.b85decode(BASE85))
PATCH_HASHES={'result-portrait-ichirin-face_r.nut': '2c521e7c230df3dc83b905b48ea6947f549e6a7920b9d37ba86f130f00929ba5', 'result-portrait-hijiri-face_r.nut': '048f4416bbe2bc500be04eb7945ed3cf95a82fb54297138fbac2b22a8745a434', 'result-portrait-futo-face_r.nut': '05c4eb03119c2bd83dbf30c1e9dab48ed183f2cb3fe4ab0d4a33e97766055106', 'result-portrait-nitori-face_r.nut': '795d2cb1a9b8993546943e8c946f0722ba55875a6769eb6f1bf1669568890da0', 'result-portrait-koishi-face_r.nut': '513766a61727420bbb90a6810476dfdd123838be980ea350b96ec91858a9a0d9', 'result-portrait-kokoro-face_r.nut': 'a43b9b9eaa6205481df1315b7203a61999ad3930013bd83c844561f50a3d53a1', 'result-portrait-kasen-face_r.nut': 'd89b4e3846afa91f4a9780b0253a3eb8906749c7b855c42d6a854ee48cae6316', 'result-portrait-mokou-face_r.nut': '492e7f1fe60efec1ded5aa2f4f0af671dad48909faa6f4759d5db1012daf7140', 'result-portrait-sinmyoumaru-face_r.nut': 'cac3b4b9828d01b21d099c0f83166992f54247180b6efafe36049dc426ad46aa', 'result-portrait-usami-face_r.nut': 'c713fb215eec892b7bc5125040e2450571c36635ed994c3d1e04d659285350c1', 'result-portrait-udonge-face_r.nut': 'b5ac5f2e99929d792ea6e4fa7984825bf5d56084af532858882bb8c629611537', 'result-portrait-doremy-face_r.nut': '1dee97c4054a10541990844de518acb854da77326c670c60c6987eb266e8ac47', 'result-portrait-tenshi-face_r.nut': '9b6a912a4f39f537defc29737ff05b4ee43e7a901bf9f221ef518cbb8d0ad280', 'result-portrait-yukari-face_r.nut': '6d3a587e9a59df59cb6ab0367effff7a77b672c41a105272995dc033599050df', 'talk-animation-files.nut': '6e10de12ec2b9021e729957a3b4468789bda64892d34a1dd5460d37d7f60b053'}


def prepare(resources):
    import re
    from talk_resources import expression
    from prepare_native_story_transition_portraits import extend
    text=re.sub(r'\\x([0-9a-fA-F]{2})',lambda m:chr(int(m[1],16)),BASE_REGISTRY.decode('ascii'))
    known=set(re.findall(r'\["([^"\r\n]+)"\]',text))
    files={};definitions={};sources={};images=set();absent=set()
    for who in ROSTER:
        for variant in ['face','face_r']:
            path=f'data/event/pic/{who}/{variant}.pat'
            raw=resources.read(path);data=json.loads(raw.decode('cp932'))
            sources[path]=dict(sha256=hashlib.sha256(raw).hexdigest(),bytes=len(raw),reused=path in known)
            if path not in known:
                name=f'result-portrait-{who}-{variant}.nut';files[name]=('return '+expression(data)+';').encode('ascii');definitions[path]='/'+name
            for take in data['take']:
                if take['is_child']:continue
                for layer in take['layer']:
                    for element in layer['element']:
                        image=str(PurePosixPath(path).parent/element['name'])
                        if path_id(image.encode('cp932'))in resources.files:images.add(image)
                        else:absent.add(image)
    files['talk-animation-files.nut']=extend(BASE_REGISTRY,definitions)
    return files,dict(definitions=definitions,sources=sources,referenced_existing_images=sorted(images),original_absent_images=sorted(absent))


def apply(resources,bank):
    from prepare_native_story_transition_portraits import strings
    files,report=prepare(resources)
    assert set(report['referenced_existing_images'])<=strings(bank/'talk-textures.nut')
    for name,raw in files.items():
        assert hashlib.sha256(raw).hexdigest()==PATCH_HASHES[name],name
        path=bank/name
        if path.exists()and path.read_bytes()==raw:continue
        temporary=path.with_name(name+'.result-portrait.tmp');temporary.write_bytes(raw);temporary.replace(path)
    return report
