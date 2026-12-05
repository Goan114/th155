// A direct composition pass retains the original PS and global UV expression.
// Retail uses an intermediate texture; its quantization is not accepted here.
cbuffer CompositeConstants:register(b0) {
    row_major float4x4 wvp;
    float4 uv_wh0;
    float4 uv_wh1;
    float4 tint;
};
struct Vertex {float4 position:POSITION;float2 uv:TEXCOORD0;};
struct Fragment {
    float4 position:SV_POSITION;float4 color:COLOR0;
    float2 uv:TEXCOORD0;float2 global_uv:TEXCOORD1;float2 global_uv1:TEXCOORD2;
};
Fragment CompositeVS(Vertex input){
    Fragment output;output.position=mul(input.position,wvp);output.color=tint;
    output.uv=input.uv;output.global_uv=(input.position.xy+uv_wh0.xy)/uv_wh0.zw;
    output.global_uv1=(input.position.xy+uv_wh1.xy)/uv_wh1.zw;
    return output;
}
