// Native ConnectCamera adds a weak camera callback at its render commit.
// The actor-slot camera commits before world EFT draws;menu/status EFTs have
// explicit screen projections. Keep committed constants when a camera dies.
::NativeEffectCamera <- {
    committed=null,
    Reset=function(){committed=null;::graphics.slot.actor.camera <- null;},
    Projection=function() {
        local slot=::graphics.slot.actor;
        local camera="camera"in slot?slot.camera:null;
        if(camera!=null && camera.effectConnected)committed=camera.matrices[2];
        return committed;
    },
    Packet=function() {
        local projection=Projection();if(projection==null)return "";
        local text="";foreach(v in projection)text+=format(",%.9g",v);return text;
    }
};
::manbow.effect.ConnectCamera <- function(camera){camera.effectConnected=true;};
