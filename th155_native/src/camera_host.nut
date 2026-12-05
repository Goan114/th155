// Shared camera services are available before a STORY stage loads. The same
// retail camera closures and view fields also drive the existing VS renderer.
return function() {
    local files={
        ["data/script/camera_2d.nut"]="/6830677d.bin",
        ["data/script/camera_3d.nut"]="/0d0ca812.bin"
    },shared="manbow"in getroottable()?::manbow:null;
    ::manbow <- {CompileFile=function(path,env){loadfile(files[path]).call(env);}};
    ::camera <- {};loadfile("/24ffc84a.bin").call(::camera);
    if(shared!=null)::manbow=shared;
    local c=::camera;
    c.camera2d={x=0.0,y=0.0,cx=c.center_x,cy=c.center_y,
        left=0.0,top=0.0,right=0.0,bottom=0.0,offset_x=0.0,offset_y=0.0};
    c.camera3d={eye_x=0.0,eye_y=0.0,eye_z=0.0,at_x=0.0,at_y=0.0,at_z=0.0,
        offset_x=0.0,offset_y=0.0,fov=0.0,z_far=0.0};
    // C++ derives the projection matrices from the committed view fields.
    c.camera2d.UpdateViewProjectionMatrix <- function(){};
    c.camera3d.UpdateViewProjectionMatrix <- function(){};
    return c;
};
