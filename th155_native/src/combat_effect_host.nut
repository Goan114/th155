// Direct EFTs have their own world lifetime,independent of calibrated VS.
// Native world phases emit every selected root before updating its particles.
return function() {
    local live=[];
    class DirectEffect extends ::manbow.Sprite {
        kind=7;width=1;height=1;identity=0;groupMask=0;handle=null;
        worldX=0.0;worldY=0.0;worldZ=0.0;updateFlags=0;alive=true;
        constructor(id,pos,flags,slot,order) {
            base.constructor();identity=id;groupMask=flags;
            if(pos!=null){worldX=pos.x;worldY=pos.y;worldZ=pos.z;}
            // Pool texture frames are sampled at creation. Emitter clocks
            // start later, in creation order with the PAT6 roots.
            handle=EffectHit.CreateDeferred(identity,worldX,worldY,worldZ);
            ::NativeUI.connect(this,order,0,slot);
        }
        function Packet(){return handle==null?format("[%d,[%.9g,%.9g,%.9g],[]]",identity-1000,worldX,worldY,worldZ):EffectHit.Snapshot(handle);}
        function Release(){alive=false;handle=null;DisconnectRenderSlot();}
    }
    ::NativeCombatEffects <- {
        roots=live,
        prepare=function() {
            foreach(o in live) {
                o.updateFlags=::NativeEffectMaskHost.UpdateFlags(o.groupMask,0);
                if(!o.alive || (o.updateFlags&1))continue;
                EffectHit.Prepare(o.handle);
            }
        },
        emit=function(){foreach(o in live)if(o.alive && !(o.updateFlags&1))EffectHit.Emit(o.handle);},
        updateParticles=function() {
            foreach(o in live)if(o.alive && !(o.updateFlags&1) && !EffectHit.UpdateParticles(o.handle))o.Release();
            for(local i=live.len()-1;i>=0;--i)if(!live[i].alive)live.remove(i);
        },
        clear=function(mask=-1) {
            foreach(o in live)if(o.groupMask&mask)o.Release();
            for(local i=live.len()-1;i>=0;--i)if(!live[i].alive)live.remove(i);
        }
    };
    return function(id,pos,args,slot,order,flags) {
        if(id<1000 || id>1006)throw "combat EFT resource is not prepared: "+id;
        if(args!=null)throw "combat EFT parameter object is not implemented";
        live.append(DirectEffect(id,pos,flags,slot,order));
    };
};
