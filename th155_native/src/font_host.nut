// FontTexture/String interface used by the original talk text closures.
// Rendering remains the responsibility of the render-slot host.
return function(Part) {
    local files=dofile("/font-files.nut"),registry=::NativeUI;
    class FontTexture {
        handle=null;index=0;size=0;spacing=0;width=0;height=0;
        function Load(path) {
            local file=files[path];index=file[0];handle=NativeFontHost.Load(file[1]);
            local info=NativeFontHost.Info(handle);
            width=info[0];height=info[1];size=info[2];spacing=info[3];return true;
        }
    }
    class TextString extends Part {
        font=null;handle=null;vertical=false;normalizedLine=false;filter=1;
        outline=false;outline_threshold=0.0;outline_scale=2.0;glyphs=null;renderSequence=0;
        red2=1.0;green2=1.0;blue2=1.0;alpha2=1.0;
        function Initialize(texture) {
            font=texture;handle=NativeFontHost.Create(font.handle);kind=3;return true;
        }
        function SetVertical(value) {
            vertical=value;NativeFontHost.Flags(handle,vertical,normalizedLine);
        }
        function SetOutline(value) {outline=value;}
        function SetGradation(value) {normalizedLine=value;NativeFontHost.Flags(handle,vertical,normalizedLine);}
        function SetSpace(horizontal,line) {NativeFontHost.Space(handle,horizontal,line);}
        function SyncSize() {
            local m=NativeFontHost.Metrics(handle);width=length=m[0];height=m[1];cached=null;glyphs=null;
        }
        function Set(value) {NativeFontHost.Set(handle,value);SyncSize();}
        function Append(value) {NativeFontHost.Append(handle,value);SyncSize();}
        function ConnectRenderSlot(slot,order) {
            registry.connect(this,order,slot==::graphics.slot.front?1:("overlay"in ::graphics.slot && slot==::graphics.slot.overlay)?0.5:("ui"in ::graphics.slot && slot==::graphics.slot.ui)?-1:0,slot);
        }
        function DisconnectRenderSlot() {
            registry.disconnect(this);
        }
    }
    ::manbow.FontTexture <- FontTexture;
    ::manbow.String <- TextString;
    ::font <- {};loadfile("/bd3d9534.bin").call(::font);
    ::FontRenderPacket <- registry.packet;
};
