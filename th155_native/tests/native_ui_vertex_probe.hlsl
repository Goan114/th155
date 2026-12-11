// Diagnostic actual-context UV words and sampled/tinted source words.
cbuffer Debug :register(b1){uint channel;};
Texture2D image:register(t0);SamplerState linearRepeat:register(s0);
struct Fragment {float4 position:SV_POSITION;float4 color:COLOR0;float2 uv:TEXCOORD0;};
float4 EncodeUVPS(Fragment input):SV_TARGET {
    uint4 color=asuint(input.color);uint mask=color.x^color.y^color.z^color.w;
    float4 sampled=image.Sample(linearRepeat,input.uv)*input.color;
    uint bits=channel==2?mask:channel<2?(asuint(channel?input.uv.y:input.uv.x)^mask):asuint(sampled[channel-3]);
    return float4(bits&255,(bits>>8)&255,(bits>>16)&255,bits>>24)/255.0;
}
