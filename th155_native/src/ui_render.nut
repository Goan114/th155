// Talk sprites and strings share one ordered slot. Keep weak registrations:
// dropping the last script owner must release its render object as in retail.
return function() {
    local connected=[],loads=[];
    return {
        connect=function(p,priority,slot=0,sourceSlot=null) {
            // Reconnection reinserts the node at its priority (retail VS GPU
            // order moves the refocused back portrait after the front pair).
            if(p.priority!=null)for(local i=connected.len()-1;i>=0;--i)if(connected[i]==p)connected.remove(i);
            connected.append(p.weakref());p.renderSequence=::NativeDrawOrderHost.Next();
            p.priority=priority;p.renderSlot=slot;
            p.renderSlotOrder=sourceSlot!=null?::NativeDrawOrderHost.Slot(sourceSlot):-1;
            p.renderSlotObject=sourceSlot;
        },
        disconnect=function(p) {
            for(local i=connected.len()-1;i>=0;--i)if(connected[i]==p)connected.remove(i);
            p.priority=null;
        },
        load=function(context,callback){loads.append([context,callback]);},
        addTexture=function(path,entry){::NativeUITexture(path,entry);},
        completeLoads=function() {
            local ready=loads;loads=[];foreach(item in ready)item[1].call(item[0]);
        },
        packet=function() {
            local result="[",comma="";
            // Squirrel array reads dereference weak entries automatically.
            for(local i=connected.len()-1;i>=0;--i)if(connected[i]==null)connected.remove(i);
            foreach(p in connected) {
                local nativeAnimation=p.kind==5 && "nativeController"in p && p.nativeController!=null;
                if(nativeAnimation && !p.nativeActive)continue;
                // Even at zero opacity a connected Sprite writes destination
                // alpha over its quad. Difficulty selection slides the title
                // items out this way, keeping RGB while clearing coverage.
                if(!p.visible || (p.alpha<=0 && p.kind!=5 && p.kind!=2) || ("nativeDynamic"in p && p.nativeDynamic?p.width==0:p.width<=0))continue;
                if(p.renderSlotObject!=null && "visible"in p.renderSlotObject && !p.renderSlotObject.visible)continue;
                local prefix=format("[%d,%d,%d,%.9g,%.9g,%.9g,%.9g,%.9g,%.9g,%.9g,%.9g,%.9g,%.9g,%.9g,%.9g,%.9g,%.9g,",
                    nativeAnimation?-5:p.kind==1?-8:p.kind==3?p.font.index:p.kind==4?-2:p.kind==5?-3:p.kind==6?-4:p.kind==7?-6:p.kind==8?-7:p.kind==9?-9:-1,p.priority,p.renderSequence,p.x,p.y,p.sx,p.sy,p.ox,p.oy,
                    p.matrix.sx,p.matrix.sy,p.matrix.x,p.matrix.y,p.red,p.green,p.blue,p.alpha);
                if(nativeAnimation) {
                    if(p.nativeDynamic)result+=comma+prefix+format("%d,%.9g,%.9g,%.9g,%.9g,1,0",p.nativeControllerId,p.left,p.top,p.width,p.height);
                    else result+=comma+prefix+format("%d,0,0,0,0,0,0",p.nativeControllerId);
                } else if(p.kind==5) {
                    result+=comma+prefix+format("%d,%d,%d,%d,%d,%d,0",p.atlas,p.bank,p.motion,p.keyTake,p.key,p.filter);
                } else if(p.kind==6) {
                    result+=comma+prefix+format("0,0,%.9g,%.9g,%.9g,%.9g,0",p.u,p.v,p.width,p.height);
                } else if(p.kind==8) {
                    result+=comma+prefix+"0,0,0,0,0,0,"+p.Packet();
                } else if(p.kind==7) {
                    local projection=::NativeEffectCamera.Projection();
                    if(projection==null)throw "combat EFT camera is not connected";
                    result+=comma+prefix+"0,0,0,0,0,0,["+p.Packet()+",[";
                    foreach(i,value in projection)result+=(i?",":"")+format("%.9g",value);
                    result+="]]";
                } else if(p.kind==4) {
                    result+=comma+prefix+format("%d,0,0,0,0,0,",p.atlas)+p.Packet();
                } else if(p.kind==1) {
                    result+=comma+prefix+format("%d,%d,%.9g,%.9g,%.9g,%.9g,[%d,%d,%d,%d,%d]",p.atlas,p.bank,p.u,p.v,p.width,p.height,p.filter,p.value,p.digits,p.interval,p.pad?1:0);
                } else if(p.kind==3) {
                    if(p.glyphs==null)p.glyphs=NativeFontHost.Packet(p.handle);
                    result+=comma+prefix+format("%d,%d,%.9g,%.9g,%d,%d,",p.vertical?1:0,p.outline?1:0,
                        p.outline_threshold,p.outline_scale,p.normalizedLine?1:0,p.filter)+p.glyphs;
                } else {
                    result+=comma+prefix+format("%d,%d,%d,%d,%d,%d,%d",p.atlas,p.bank,p.u,p.v,p.width,p.height,p.filter);
                }
                // Both font colours are independent VS constants,including
                // front-slot non-gradated text whose alpha can overshoot1.
                local extended=p.renderSlot<0 || p.kind==3;
                if(p.renderSlot || extended || p.renderSlotOrder>=0)result+=format(",%.9g,%.9g,%.9g",p.renderSlotOrder>=0?100+p.renderSlotOrder:p.renderSlot,p.matrix.xy,p.matrix.yx);
                if(extended) {
                    local m="raw"in p.matrix?p.matrix.raw:[p.matrix.sx,p.matrix.xy,0,0,p.matrix.yx,p.matrix.sy,0,0,0,0,1,0,p.matrix.x,p.matrix.y,0,1];
                    result+=",[[";
                    foreach(i,value in m)result+=(i?",":"")+format("%.9g",value);
                    local flag=0,owner=0;
                    if("is_write"in p && p.is_write){flag=1;owner=p.renderSequence;}
                    else if("stencil"in p && p.stencil!=null){flag=p.is_equal?2:3;owner=p.stencil.renderSequence;}
                    result+=format("],%d,%d,%d,[","shader"in p?p.shader:0,owner,flag);
                    if(p.kind==5 && p.takeData!=null && p.takeData.dynamic!=null) {
                        local d=p.takeData.dynamic;
                        if(p.nativeDynamic)result+=format("%d,%d,%.9g,%.9g,%.9g,%.9g,%d,%.9g,%.9g,1",d.atlas,d.bank,d.x,d.y,p.width,p.height,d.filter,p.left,p.top);
                        else{
                            result+=format("%d,%d,%.9g,%.9g,%.9g,%.9g,%d",d.atlas,d.bank,d.x,d.y,d.width,d.height,d.filter);
                            if(d.u!=0 || d.v!=0)result+=format(",%.9g,%.9g",d.u,d.v);
                        }
                    }
                    result+="],[";
                    foreach(i,name in ["red2","green2","blue2","alpha2"])
                        result+=(i?",":"")+format("%.9g",name in p?p[name]:p[["red","green","blue","alpha"][i]]);
                    result+="]";
                    if(p.kind==2 && p.blend!=1)result+=format(",%d",p.blend);
                    result+="]";
                }
                result+="]";
                comma=",";
            }
            return result+"]";
        }
    };
};
