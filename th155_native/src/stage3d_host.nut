// Original stage scripts own model instances,targets and filters. Registration
// is weak;each connected instance retains its own asset,transform and slot.
local data=dofile("/stage3d-data.nut"),models=[],target=null,filter=null;
local takeFiles=::NativeReplayHost.Readable("native-stage-takes.nut")?dofile("/native-stage-takes.nut"):{};
if("textures"in data)foreach(path,entry in data.textures)::NativeUI.addTexture(path,entry);
if("sequences"in data){
    ::NativeStageSequenceData <- data.sequences;
    if(!("NativeStageSequenceClasses"in getroottable())){
    local baseProperty=::manbow.Animation2DProperty,baseSet=::manbow.AnimationSet2D,baseController=::manbow.AnimationController2D;
    class SequenceProperty extends baseProperty {constructor(){is_loop=true;frame=null;}}
    class SequenceSet extends baseSet {
        function Create(p){
            if(!(p.texture_name in ::NativeStageSequenceData))return base.Create(p);
            if(typeof p.frame!="integer" || p.frame<=0)return false;
            local frames=::NativeStageSequenceData[p.texture_name],durations=[],points=[];
            foreach(frame in frames){durations.append(p.frame);points.append([]);}
            motions[p.id] <- [{atlas=frames[0][0],dynamic=null,durations=durations,points=points,loop=p.is_loop,stage_frames=frames}];
            return true;
        }
    }
    class SequenceController extends baseController {
        function SetKeyFrame(index){
            if(takeData==null || !("stage_frames"in takeData))return base.SetKeyFrame(index);
            if(index<0 || index>=takeData.durations.len())return false;
            key=index;elapsed=0;ended=false;return true;
        }
        function MaterialFrame(){return takeData.stage_frames[key];}
    }
    ::NativeStageSequenceClasses <- {property=SequenceProperty,set=SequenceSet,controller=SequenceController};
    }
    ::manbow.Animation2DProperty=::NativeStageSequenceClasses.property;
    ::manbow.AnimationSet2D=::NativeStageSequenceClasses.set;
    ::manbow.AnimationController2D=::NativeStageSequenceClasses.controller;
}
::NativeStage3D <- {
    Reset=function(){models.clear();target=null;filter=null;},
    Takes=function(){local result=[];foreach(m in models)if(m!=null && m.takeState!=null)result.append([m.asset.id,::NativeStageHost.TakeInfo(m.takeState)]);return result;},
    Packet=function() {
        local active=[];
        for(local i=models.len()-1;i>=0;--i)if(models[i]==null)models.remove(i);
        // bg23 connects background3d_alpha but renderer_vm never visits that slot.
        // The controller remains live for script updates.
        foreach(index,model in models)if(model.slot!=null && model.slot!=::graphics.slot.background3d_alpha){
            model.connection=index;active.append(model);
        }
        if(!active.len())return ",1,0";
        active.sort(function(a,b){
            local aa=a.layer,bb=b.layer;
            return aa!=bb?(aa<bb?-1:1):a.priority<b.priority?-1:a.priority>b.priority?1:a.connection<=>b.connection;
        });
        local materialRows=[],orderRows=[],matrixRows=[];
        foreach(instance,m in active){
            if("dynamic_meshes"in m.asset)foreach(mesh in m.asset.dynamic_meshes)
                if(!(mesh in m.materials) || m.materials[mesh]==null)throw "Original stage material controller is unbound";
            foreach(mesh,controller in m.materials){local frame=controller.MaterialFrame();materialRows.append([instance,mesh,frame[0],frame[1]]);}
            if(m.meshOrder!=null)orderRows.append([instance,m.meshOrder]);
            if(m.takeState!=null)foreach(row in ::NativeStageHost.TakeMatrices(m.takeState))matrixRows.append([instance,row]);
        }
        local animated=matrixRows.len()!=0,extended=animated || materialRows.len() || orderRows.len();
        local text=format(",%d,%d",animated?6:extended?5:4,active.len());
        foreach(m in active) {
            text+=format(",%d,%d,%d,%d,%d",m.asset.id,m.motion,m.take,m.sorted?1:0,m.slot==::graphics.slot.background3d_add?1:m.slot==::graphics.slot.background3d_1?2:m.slot==::graphics.slot.background3d_2?3:0);
            foreach(value in m.matrix)text+=format(",%.9g",value);
        }
        local f=filter==null?null:filter.ref(),t=target==null?null:target.ref();
        text+=format(",%d,%d,%d,%d,%d,%.9g,%.9g,%.9g,%.9g",t==null?0:t.width,t==null?0:t.height,
            f==null?0:f.width,f==null?0:f.height,f==null?0:f.passes,
            f==null?30.0:f.radius,f==null?0.0:f.strength,f==null?0.0:f.alpha,f==null?0.7:f.threshold);
        if(extended){
            text+=format(",%d",materialRows.len());foreach(row in materialRows)foreach(v in row)text+=format(",%d",v);
            text+=format(",%d",orderRows.len());foreach(row in orderRows){text+=format(",%d,%d",row[0],row[1].len());foreach(v in row[1])text+=format(",%d",v);}
            if(animated){text+=format(",%d",matrixRows.len());foreach(row in matrixRows){text+=format(",%d,%d",row[0],row[1][0]);for(local i=1;i<17;++i)text+=format(",%.9g",row[1][i]);}}
        }
        return text;
    }
};
class StageAnimationSet {
    entries=null;
    constructor(){entries={};}
    function Load(id,path,tak){entries[id] <- {asset=data.models[path],file=tak==null?null:takeFiles[tak]};return true;}
}
class StageController {
    set=null;asset=null;motion=0;take=0;matrix=null;slot=null;layer=0;priority=0;connection=0;sorted=false;updates=0;materials=null;meshOrder=null;takeState=null;speed=100;
    constructor(){materials={};matrix=[1,0,0,0,0,1,0,0,0,0,1,0,0,0,0,1];}
    function SetAnimationSet(value){set=value;}
    function SetMotion(id,t){local entry=set.entries[id];asset=entry.asset;motion=id;take=t;materials.clear();meshOrder=::NativeStageHost.MeshNodeOrder(asset.id);sorted=false;
        takeState=entry.file==null ? null : ::NativeStageHost.CreateTake(asset.id,entry.file,t);}
    function SetWorldTransform(value){matrix=clone value.raw;}
    function Update(){++updates;if(takeState!=null)::NativeStageHost.AdvanceTake(takeState,speed,matrix);}
    function ConnectRenderSlot(value,order){
        // The original render node has one connection;bg46 reconnects live
        // controllers after DisconnectRenderSlot without constructing new ones.
        for(local i=models.len()-1;i>=0;--i)if(models[i]==this)models.remove(i);
        layer=value==::graphics.slot.background3d_2?11:value==::graphics.slot.background3d_1?5:value==::graphics.slot.background3d_add?2:1;
        slot=value;priority=order;models.append(this.weakref());
    }
    function DisconnectRenderSlot(){slot=null;}
    function SortVertexNodeByName(){meshOrder=null;sorted=true;}
    function SortVertexNodeByMatrix(value){meshOrder=::NativeStageHost.MeshOrder(asset.id,asset.mesh_sort,matrix,value.raw);}
    function SortVertexNodeByMatrixAndName(value){meshOrder=::NativeStageHost.MeshOrderNamed(asset.id,asset.mesh_sort,matrix,value.raw);}
    function SetMaterialByName(name,controller){
        local key=::NativeStageHost.MaterialKey(name);
        foreach(mesh,names in asset.materials)if(names.find(key)!=null)materials[mesh] <- controller.weakref();
    }
}
class StageTarget {
    width=0;height=0;begin=null;end=null;
    function Create(w,h){width=w;height=h;return true;}
    function ConnectRenderSlot(slot,priority,isBegin){if(isBegin)begin=slot;else end=slot;target=this.weakref();}
}
class StageFilter {
    source=null;width=0;height=0;passes=1;radius=30.0;strength=2.0;alpha=0.2;threshold=0.7;slot=null;
    function InitBloom(value,w,p,r,s,a,t){source=value;width=w;height=value.height*w/value.width;passes=p;radius=r;strength=s;alpha=a;threshold=t;}
    function ConnectRenderSlot(value,priority){slot=value;filter=this.weakref();}
}
::manbow.AnimationSet3D <- StageAnimationSet;
::manbow.AnimationController3D <- StageController;
::manbow.RenderTarget <- StageTarget;
::manbow.Filter <- StageFilter;
// These are distinct command slots declared by retail graphics.nut. Stages
// retain the slot object they connect to;bg03/bg19 also use background3d_1.
foreach(name in ["background3d_0","background3d_1","background3d_2","background3d_3",
                 "background3d_alpha","background3d_add","background_begin","background_end"])::graphics.slot[name] <- {};
