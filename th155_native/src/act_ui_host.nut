// Static ACT1 bridge for the pinned tutorial layout. Preparation rejects
// other record types/timelines. The external retail global script owns UIBase,
// strings and cursor updates; embedded editor source is never executed.
local layouts=dofile("/act-ui-layouts.nut"),players=[];
class ActSprite extends ::manbow.Sprite {resource=null;}
class ActPlayer {
    visible=false;running=false;global=null;groups=null;sprites=null;
    constructor(layout) {
        groups={};sprites=[];
        foreach(node in layout.nodes) {
            local p=node.properties,object;
            if(p.resourceID<0)object={x=p.dst_x,y=p.dst_y,z=p.dst_z,visible=p.visible};
            else {
                local r=layout.resources[p.resourceID],texture=::manbow.Texture();
                texture.Load(r.stTextureName+".png");
                object=ActSprite();object.resource=r;
                object.Initialize(texture,r.src_x,r.src_y,r.src_width,r.src_height);
                local key=node.keys[0],m=key.modifier;
                object.x=key.properties.layerX;object.y=key.properties.layerY;
                object.ox=m.cor_x;object.oy=m.cor_y;
                object.filter=m.textureFilter;object.blend=m.blend;
                object.red=m.colorR/255.0;object.green=m.colorG/255.0;object.blue=m.colorB/255.0;
                object.alpha=m.alpha;
                sprites.append({object=object,parent=p.parentID,visible=p.visible});
            }
            groups[p.layerID] <- object;
            if(p.parentID>=0)groups[p.parentID][p.stName] <- object;
        }
        // ACT scripts address resource.title separately from gl.title.
        local resources={};
        foreach(id,resource in layout.resources)resources[resource.stName] <- resource;
        global={pl=this,resource=resources};
        foreach(node in layout.nodes)if(node.properties.parentID<0)
            global[node.properties.stName] <- groups[node.properties.layerID];
        ::manbow.CompileFile(layout.external_script,global);
        global.OnCreate();
    }
    function BeginStage(index) {
        if(index!=0 || running)throw "tutorial ACT boundary: invalid stage lifecycle";
        running=true;visible=true;
        // A static title precedes strings created by the external Init.
        foreach(row in sprites)row.object.ConnectRenderSlot(::graphics.slot.overlay,0);
        global.Init();Sync();
    }
    function EndStage() {
        running=false;visible=false;
        foreach(row in sprites)row.object.DisconnectRenderSlot();
    }
    function Sync() {
        foreach(row in sprites) {
            local parent=groups[row.parent],matrix=::manbow.Matrix();
            matrix.SetTranslation(parent.x,parent.y,parent.z);
            row.object.SetWorldTransform(matrix);
            row.object.visible=running && visible && parent.visible && row.visible;
        }
    }
    function Advance() {if(running){global.Update();Sync();}}
}
::NativeActUI <- {
    advance=function() {
        for(local i=players.len()-1;i>=0;--i)if(players[i]==null)players.remove(i);
        foreach(player in players)player.Advance();
    }
};
// The mainline ACT bridge also works without the optional plugin host.
if(!("libact"in getroottable()))::libact <- {};
::libact.LoadAct <- function(path) {
    if(!(path in layouts))throw "unprepared ACT layout: "+path;
    local player=ActPlayer(layouts[path]);players.append(player.weakref());
    return {pl=player,global=player.global};
};
