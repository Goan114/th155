// Animated stage meshes supported by the TAK binding have one rigid bone.
// Upload its transposed clip matrix in the draw buffer. Keep the four dot
// products separate from the unskinned StageVS multiply-add sequence.
#include "native_render.hlsl"
Fragment RigidStageVS(Vertex input) {
    Fragment output;
    output.position=float4(dot(input.position,wvp[0]),dot(input.position,wvp[1]),
                           dot(input.position,wvp[2]),dot(input.position,wvp[3]));
    output.color=tint;
    output.uv=input.uv;
    return output;
}
