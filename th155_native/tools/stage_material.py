"""Read original v17 material fields consumed by retail5670a0.

The two words after the version are skipped by that reader. Five strings,
64 material bytes and four32-bit parameters follow;no texture is fabricated.
"""
import struct


def material(stream):
    version=stream.uint()
    if version!=17:raise ValueError('unsupported stage material version: '+str(version))
    reserved=list(struct.unpack('<2I',stream.take(8)))
    names=[stream.string()for _ in range(5)]
    tail=stream.take(80)
    if stream.read(1):raise ValueError('trailing stage material data')
    return dict(version=version,reserved=reserved,strings=names,primary=names[1],secondary=names[4],
                color=list(struct.unpack_from('<4f',tail)),tail=tail)
