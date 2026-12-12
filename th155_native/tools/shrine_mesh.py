"""Load the local bg01 v17 scene, material references and texture images."""
import base64
import hashlib
import io
import struct
from PIL import Image

from actor_sprites import bitmap
from eft_info import bc1_image, bc3_image
from pak_index import path_id
from stage_material import material


def encoded(data):
    return base64.b64encode(data).decode("ascii")


class Stream(io.BytesIO):
    def take(self, size):
        data = self.read(size)
        if len(data) != size:
            raise ValueError(f"truncated stage resource at {self.tell():#x}")
        return data

    def uint(self):
        return struct.unpack("<I", self.take(4))[0]

    def string(self):
        return self.take(self.uint()).decode("cp932")

    def expect(self, data):
        if self.take(len(data)) != data:
            raise ValueError(f"unexpected stage field ending at {self.tell():#x}")


def geometry(stream, retain_skin=False):
    stream.expect(b"\1")
    bounds=struct.unpack('<10f',stream.take(40))
    index_count = stream.uint()
    indices = stream.take(index_count * 2)
    vertex_count = stream.uint()
    positions = stream.take(vertex_count * 12)
    face_count = stream.uint()
    if face_count * 3 != index_count:
        raise ValueError("invalid triangle count")
    stream.take(face_count * 12)  # three adjacent triangle indices per face
    materials = [stream.string() for _ in range(stream.uint())]
    batches = []
    for _ in range(stream.uint()):
        start, first_vertex, vertices, faces = struct.unpack("<4I", stream.take(16))
        if stream.uint() != 1:
            raise ValueError("expected one material per draw")
        material = materials[stream.uint()]
        if start + faces * 3 > index_count or first_vertex + vertices > vertex_count:
            raise ValueError("draw exceeds mesh arrays")
        batches.append([start, faces * 3, material])
    if [stream.uint(), stream.uint(), stream.uint()] != [1, 0, vertex_count]:
        raise ValueError("expected one UV pair per vertex")
    uv = stream.take(vertex_count * 8)
    stream.expect(bytes(4))
    skin=None
    if stream.uint():
        if stream.uint() != vertex_count:
            raise ValueError("invalid skin vertex count")
        weights=stream.take(vertex_count * 16)
        bones=[]
        for _ in range(stream.uint()):
            name=stream.string()
            inverse=struct.unpack('<16f',stream.take(64))
            if retain_skin:bones.append(dict(name=name,inverse=list(inverse)))
        if retain_skin:skin=dict(weights=encoded(weights),bones=bones)
    stream.expect(bytes(4))
    result=dict(positions=encoded(positions), indices=encoded(indices), uv=encoded(uv), batches=batches,center=list(bounds[6:9]))
    if retain_skin:result['skin']=skin
    return result


def scene(data,root_matrix=None,nodes=None):
    stream = Stream(data)
    stream.expect(b"\x11" + bytes(31))
    meshes = []

    def node(parent,parent_index=-1):
        kind = stream.uint()
        stream.expect(bytes(15))
        if kind not in (0, 2, 3):
            raise ValueError(f"unexpected shrine node type {kind}")
        mesh = geometry(stream,retain_skin=nodes is not None) if kind == 2 else None
        name = stream.string()
        local = struct.unpack("<16f", stream.take(64))
        world = [sum(local[4*r+k]*parent[4*k+c] for k in range(4))
                 for r in range(4) for c in range(4)]
        index=-1
        if nodes is not None:
            index=len(nodes);nodes.append(dict(name=name,parent=parent_index,kind=kind,local=list(local)))
        if mesh:
            if nodes is not None:mesh['node']=index
            meshes.append(dict(name=name, matrix=world, **mesh))
        stream.expect(bytes(8))
        for _ in range(stream.uint()):
            node(world,index)

    # The stage root maps asset space to engine space before the camera transform.
    # These binary32 coefficients are shared by all retained bg01 mesh matrices.
    sine = 0.9999999403953552
    cosine = 3.5762786865234375e-7
    node(root_matrix if root_matrix is not None else [-1, 0, 0, 0, 0, cosine, sine, 0, 0, -sine, cosine, 0, 0, 0, 0, 1])
    if stream.read(1):
        raise ValueError("trailing shrine mesh data")
    return meshes


def background(resources, native=False, model="data/background/bg01/bg01.msh", root_matrix=None, material_textures=None):
    meshes = scene(resources.read(model),root_matrix=root_matrix)
    textures, texture_ids = [], {}
    unbound_materials=[]
    for mesh in meshes:
        mesh['material_names']=sorted({batch[2]+'.mat'for batch in mesh['batches']})
        for batch in mesh["batches"]:
            material_path=batch[2]+'.mat'
            if path_id(material_path.encode('cp932'))not in resources.files:
                if not native:raise KeyError(material_path)
                # Retail retains an empty material object when its MAT load
                # fails. Its texture slots remain null;do not invent a bitmap
                # or copy the uninitialized material color words.
                if None not in texture_ids:texture_ids[None]=len(textures);textures.append(None)
                batch[2]=texture_ids[None];unbound_materials.append(material_path);continue
            mat = material(Stream(resources.read(material_path)))
            name = mat['primary']
            # Some original stages leave the second texture slot empty.
            # Keep the declared first texture;no substitute image is needed.
            secondary=mat['secondary']
            if secondary and secondary != name:
                raise ValueError("unexpected additional shrine texture")
            if material_textures and material_path in material_textures:
                declared=material_textures[material_path]
                assert declared.endswith('.dds');name=declared[:-4]
            if name not in texture_ids:
                dds = name + ".dds"
                if path_id(dds.encode("cp932")) in resources.files:
                    payload = resources.read(dds)
                    if native and payload[:4]==b'DDS ' and payload[84:88] in (b'DXT1',b'DXT3',b'DXT5'):
                        height,width=struct.unpack_from('<II',payload,12)
                        format,block={b'DXT1':(71,8),b'DXT3':(74,16),b'DXT5':(77,16)}[payload[84:88]]
                        levels=max(1,struct.unpack_from('<I',payload,28)[0])
                        if levels>max(width,height).bit_length():raise ValueError('invalid stage DDS level count')
                        size=sum(((max(1,width>>i)+3)//4)*((max(1,height>>i)+3)//4)*block for i in range(levels))
                        pixels=payload[128:128+size]
                        if len(pixels)!=size:
                            raise ValueError('truncated native stage DDS')
                        texture_ids[name]=len(textures)
                        textures.append(dict(width=width,height=height,format=format,pixels=encoded(pixels),
                                             resource=dds,source_sha256=hashlib.sha256(payload).hexdigest()))
                        batch[2]=texture_ids[name]
                        continue
                    decoder = {b'DXT1': bc1_image, b'DXT5': bc3_image}.get(payload[84:88])
                    # The isolated retail stage runs on llvmpipe. Its BC palette
                    # rounds differently from the WARP references for fighter effects.
                    image = decoder(payload, mesa=True) if decoder else Image.open(io.BytesIO(payload)).convert("RGBA")
                else:
                    # Retail567750 tries DDS,PNG,then BMP. Archived .bmp
                    # resources use the same original TFBM payload decoder.
                    path=next((name+ext for ext in ['.png','.bmp']if path_id((name+ext).encode('cp932'))in resources.files),None)
                    if path is None:raise ValueError('Original stage texture unresolved: '+name)
                    image = bitmap(resources.read(path), None)
                output = io.BytesIO()
                image.save(output, "PNG")
                texture_ids[name] = len(textures)
                textures.append("data:image/png;base64," + encoded(output.getvalue()))
            batch[2] = texture_ids[name]
    return dict(meshes=meshes, textures=textures,unbound_materials=sorted(set(unbound_materials)))
