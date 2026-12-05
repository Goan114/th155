// Shared native services used by the original VS and STORY initializers.
return function() {
    dofile("/actor_definition_host.nut").call(getroottable());
    ::manbow.World2D <- ::NativeWorldHost.World2D;
    ::manbow.Actor2DGroup <- ::NativeActorGroupHost.Actor2DGroup;
    dofile("/camera_host.nut").call(getroottable());
    dofile("/camera_types.nut");
    dofile("/stage3d_host.nut");
    // initialize.nut retains the original practice module even though its
    // battles enter through VS. battle_practice.Apply reads its value tables.
    if(!("practice"in getroottable())) {
        ::practice <- {};
        ::manbow.CompileFile("data/script/scene/practice.nut",::practice);
    }
    ::battle <- {};
    ::manbow.CompileFile("data/script/battle/battle.nut",::battle);
};
