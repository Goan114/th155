// Script-visible camera properties;native helpers compute the actual cached
// view/projection matrices. Slots retain only weak camera bindings.
class NativeCamera {
    state=null;matrices=null;effectConnected=false;
    function _get(name){if(name in state)return state[name];throw null;}
    function _set(name,value){state[name]=value.tofloat();return value;}
    function ConnectRenderSlot(slot,priority){slot.camera <- this.weakref();slot.cameraPriority <- priority;}
    function GetViewMatrix(){local m=::manbow.Matrix();m.raw=clone matrices[0];m.Sync();return m;}
    function GetProjectionMatrix(){local m=::manbow.Matrix();m.raw=clone matrices[1];m.Sync();return m;}
    function GetViewProjectionMatrix(){local m=::manbow.Matrix();m.raw=clone matrices[2];m.Sync();return m;}
    function UpdateViewMatrix(){matrices[0]=Calculate()[0];matrices[2]=::NativeFontHost.MatrixMultiply(matrices[0],matrices[1]);}
    function UpdateProjectionMatrix(){matrices[1]=Calculate()[1];matrices[2]=::NativeFontHost.MatrixMultiply(matrices[0],matrices[1]);}
    function UpdateViewProjectionMatrix(){matrices=Calculate();}
}
class NativeCamera2D extends NativeCamera {
    constructor(){state={x=0.0,y=0.0,cx=0.0,cy=0.0,left=0.0,top=0.0,right=1280.0,bottom=720.0,
        width=1280.0,height=720.0,depth=1280.0,render_target_width=0.0,render_target_height=0.0,
        offset_x=0.0,offset_y=0.0};UpdateViewProjectionMatrix();}
    function Calculate(){return ::NativeCameraHost.Update2D(state);}
}
class NativeCamera3D extends NativeCamera {
    constructor(){state={width=1280.0,height=720.0,render_target_width=0.0,render_target_height=0.0,eye_x=0.0,eye_y=0.0,eye_z=0.0,
        at_x=0.0,at_y=0.0,at_z=1.0,up_x=0.0,up_y=-1.0,up_z=0.0,
        z_near=1.0,z_far=300000.0,fov=0.73195976,offset_x=0.0,offset_y=0.0};UpdateViewProjectionMatrix();}
    function Calculate(){return ::NativeCameraHost.Update3D(state);}
}
::manbow.Camera2D <- NativeCamera2D;
::manbow.Camera3D <- NativeCamera3D;
foreach(name in ["background3d_0","background3d_1","background3d_2","background2d_0","background2d_1"])
    if(!(name in ::graphics.slot))::graphics.slot[name] <- {};
