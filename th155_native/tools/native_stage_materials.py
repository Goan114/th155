"""Recover literal original stage material bindings by symbolic register flow.

Only constructors and resource/controller bindings are modeled. No original
script is executed and no unknown call is assigned a successful return value.
"""
from closure import Closure


class Object:
    def __init__(self,kind):self.kind=kind;self.fields={}


def material_bindings(raw):
    _,literals,ops=Closure(raw).functions[0]
    literals=[v.decode('cp932')if isinstance(v,bytes)else v for v in literals]
    env=Object('stage');root=Object('root');root.fields['manbow']=Object('manbow')
    registers={0:env};bindings=[]
    pc=0;steps=0
    while pc<len(ops):
        arg1,op,arg0,arg2,arg3=ops[pc];pc+=1;steps+=1
        if steps>10000:raise ValueError('Unbounded symbolic stage control flow')
        if op==1:registers[arg0]=literals[arg1]
        elif op==2:registers[arg0]=arg1
        elif op==3:registers[arg0]=None
        elif op==4:registers[arg0]=literals[arg1];registers[arg2]=literals[arg3]
        elif op==0x19:registers[arg0]=root
        elif op==0x1a:registers[arg0]=bool(arg1)
        elif op==0x0a:registers[arg0]=registers.get(arg1)
        elif op==0x21:registers[arg0]=[]if arg3==1 else Object('table')
        elif op==0x1c:pc+=arg1
        elif op==0x1d:
            left,right=registers.get(arg2),registers.get(arg0)
            assert isinstance(left,(int,float))and isinstance(right,(int,float)),'Unknown symbolic comparison'
            test={0:left>right,2:left>=right,3:left<right,4:left<=right}[arg3]
            if not test:pc+=arg1
        elif op==0x27:
            registers[arg0]=registers[arg1];registers[arg1]+=arg3 if arg3<128 else arg3-256
        elif op in [0x14,0x15]:
            left,right=registers.get(arg2),registers.get(arg1)
            registers[arg0]=(left//right if op==0x14 else left%right)if isinstance(left,int)and isinstance(right,int)and right else None
        elif op==9:
            owner=registers.get(arg2)
            registers[arg0]=owner.fields.get(literals[arg1],root.fields.get(literals[arg1])if owner is env else None)if isinstance(owner,Object)else None
        elif op==0x0e:
            owner=registers.get(arg1);key=registers.get(arg2)
            registers[arg0]=owner.fields.get(key,root.fields.get(key)if owner is env else None)if isinstance(owner,Object)else owner[key]if isinstance(owner,list)and isinstance(key,int)else None
        elif op==8:
            owner=registers.get(arg2);registers[arg0]=(owner,literals[arg1]);registers[arg3]=owner
        elif op in [0x0b,0x0d]:
            owner=registers.get(arg1);key=registers.get(arg2)
            if isinstance(owner,Object):owner.fields[key]=registers.get(arg3)
        elif op==6:
            function=registers.get(arg1);args=[registers.get(i)for i in range(arg2+1,arg2+arg3)];value=None
            if isinstance(function,tuple):
                owner,name=function
                if isinstance(owner,list)and name=='append':owner.append(args[0])
                elif isinstance(owner,Object):
                    if owner.kind=='manbow' and name in ['AnimationSet2D','AnimationSet3D','Animation2DProperty','AnimationController2D','AnimationController3D']:
                        value=Object(name)
                    elif name=='Create' and owner.kind=='AnimationSet2D' and args and isinstance(args[0],Object):
                        p=args[0].fields;owner.fields.setdefault('properties',{})[p.get('id',0)]=dict(p)
                    elif name=='Load' and owner.kind=='AnimationSet3D':owner.fields.setdefault('models',{})[args[0]]=args[1]
                    elif name in ['Init','SetAnimationSet'] and args:owner.fields['set']=args[0]
                    elif name=='SetMotion' and args:owner.fields['motion']=args[0]
                    elif name=='SetMaterialByName' and len(args)==2:
                        controller=args[1];model_set=owner.fields.get('set')
                        assert isinstance(controller,Object)and isinstance(model_set,Object),'Ambiguous original material binding'
                        animation_set=controller.fields.get('set');assert isinstance(animation_set,Object)
                        prop=animation_set.fields['properties'][controller.fields.get('motion',0)]
                        model=model_set.fields['models'][owner.fields['motion']]
                        bindings.append(dict(model=model,material=args[0],folder=prop['texture_name'],frame=prop['frame'],id=prop.get('id',0),is_loop=prop.get('is_loop',True)))
            if arg0!=255:registers[arg0]=value
    return bindings
