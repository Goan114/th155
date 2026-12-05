"""Strict ACT1 layout reader for the retained tutorial page's supported records.

No embedded script executes. Unknown flags, records, curves or versions fail.
"""
import hashlib,math,struct


class Reader:
    def __init__(self,raw):self.raw=raw;self.pos=0
    def take(self,n):
        if n<0 or self.pos+n>len(self.raw):raise ValueError('Truncated ACT record')
        out=self.raw[self.pos:self.pos+n];self.pos+=n;return out
    def u32(self):return struct.unpack('<I',self.take(4))[0]
    def flag(self):
        v=self.take(1)[0]
        if v not in [0,1]:raise ValueError('Unsupported ACT flag')
        return bool(v)
    def string(self):
        n=self.u32()
        if n>1048576:raise ValueError('Unbounded ACT string')
        return self.take(n)
    def properties(self):
        n=self.u32()
        if n>128:raise ValueError('Unbounded ACT schema')
        schema=[(self.string().decode('cp932'),self.u32())for _ in range(n)];values={}
        for k,t in schema:
            if k in values:raise ValueError('Duplicate ACT property')
            if t==0:values[k]=struct.unpack('<i',self.take(4))[0]
            elif t==1:
                values[k]=struct.unpack('<f',self.take(4))[0]
                if not math.isfinite(values[k]):raise ValueError('Nonfinite ACT property')
            elif t==2:values[k]=self.flag()
            elif t==3:values[k]=self.string().decode('cp932')
            else:raise ValueError('Unknown ACT property type')
        return values
    def bag(self):
        if not self.flag():raise ValueError('Inherited ACT schema is not supported')
        return self.properties()
    def script(self):
        if not self.flag():return None
        props=self.properties();raw=self.string()
        return dict(properties=props,bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest(),source_cp932=raw.decode('cp932'))


def parse(raw):
    r=Reader(raw)
    if r.take(4)!=b'ACT1' or r.u32()!=1 or r.u32()!=0:raise ValueError('Unsupported ACT header')
    root=r.bag();script=r.script();nodes=[];n=r.u32()
    if n>64:raise ValueError('Unbounded ACT layers')
    for _ in range(n):
        kind=r.u32()
        if kind!=0x79890bb2:raise ValueError('Unknown ACT layer type')
        node=dict(kind=kind,properties=r.bag(),keys=[]);count=r.u32()
        if count>64:raise ValueError('Unbounded ACT timeline')
        for _ in range(count):
            if r.u32()!=0x16cd8498:raise ValueError('Unknown ACT key type')
            key=dict(properties=r.bag())
            if r.flag():
                key['modifier_kind']=r.u32()
                if key['modifier_kind']!=0xbcd50c74:raise ValueError('Unknown ACT modifier')
                key['modifier']=r.bag()
            node['keys'].append(key)
        if r.u32()!=0:raise ValueError('ACT curves are not supported')
        node['script']=r.script();nodes.append(node)
    resources=[];count=r.u32()
    if count>64:raise ValueError('Unbounded ACT resources')
    for _ in range(count):resources.append(dict(kind=r.u32(),properties=r.bag()))
    if r.pos!=len(raw):raise ValueError('Trailing ACT bytes')
    return dict(root=root,script=script,nodes=nodes,resources=resources,bytes=r.pos,sha256=hashlib.sha256(raw).hexdigest())
