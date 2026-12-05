// String.Draw glyph shaders (VS table2,PS table6/7). Font atlases
// pack independent glyph masks in RGBA; vertex COLOR0 selects one channel.
cbuffer FontConstants : register(b0) {
    row_major float4x4 fontWVP;
    float4 fontColor;
    float4 fontColor2;
};
Texture2D fontImage : register(t0);
SamplerState fontSampler : register(s0);
Texture2D fontBackground : register(t1);
cbuffer FontSamplingConstants : register(b1) {float4 fontGradient;float4 fontOrigin;float4 fontSampleParams;};
cbuffer FontOutlineConstants : register(b0) {float2 fontOutline;};
struct FontVertex {
    float4 position:POSITION;
    float4 mask:COLOR0;
    float3 uv:TEXCOORD0;
};
struct FontFragment {
    float4 position:SV_POSITION;
    float4 mask:COLOR0;
    float4 color:COLOR1;
    float2 uv:TEXCOORD0;
};
FontFragment FontVS(FontVertex input) {
    FontFragment output;
    output.position=mul(input.position,fontWVP);
    output.mask=input.mask;output.color=fontColor;output.uv=input.uv.xy;
    return output;
}
FontFragment FontGradVS(FontVertex input) {
    FontFragment output=FontVS(input);
    output.color=fontColor+input.uv.z*(fontColor2-fontColor);
    return output;
}
float4 FontPS(FontFragment input):SV_TARGET {
    float4 sample=fontImage.Sample(fontSampler,input.uv);
    return float4(1,1,1,dot(input.mask,sample))*input.color;
}
float4 FontOutlinePS(FontFragment input):SV_TARGET {
    float coverage=dot(input.mask,fontImage.Sample(fontSampler,input.uv));
    if(coverage>=0.5) {
        coverage-=0.5;
        return float4(coverage+coverage,coverage+coverage,coverage+coverage,1)*input.color;
    } else return float4(0,0,0,(coverage-fontOutline.x)*fontOutline.y)*input.color;
}
uint4 fontTexel(int2 p,int2 size) {
    uint2 r=uint2(abs(p))%uint2(size);
    p=int2(p.x<0 && r.x>0?size.x-int(r.x):int(r.x),p.y<0 && r.y>0?size.y-int(r.y):int(r.y));
    return uint4(round(fontImage.Load(int3(p,0))*255));
}
float4 FontInterpolatedPS(FontFragment input):SV_TARGET {
    float2 uv=mad(fontGradient.zw,input.position.y-.5,mad(fontGradient.xy,input.position.x-.5,fontOrigin.xy));
    uint width,height;fontImage.GetDimensions(width,height);int2 size=int2(width,height);
    // The reference sampler rounds 8-bit filter weights to nearest-even.
    // Half-up rounding selects the adjacent weight for scaled menu text.
    float2 fixedPoint=round((uv*float2(size)-.5)*256);
    int2 p=int2(floor(fixedPoint/256)),f=int2(fixedPoint)-p*256;
    uint4 a=(fontTexel(p,size)*(256-f.x)+fontTexel(p+int2(1,0),size)*f.x+128)>>8;
    uint4 b=(fontTexel(p+int2(0,1),size)*(256-f.x)+fontTexel(p+1,size)*f.x+128)>>8;
    float4 sample=float4((a*(256-f.y)+b*f.y+128)>>8)/255;
    float coverage=dot(input.mask,sample);float4 color;
    if(fontSampleParams.z==0)color=float4(1,1,1,coverage)*input.color;
    else if(coverage>=.5) {coverage-=.5;color=float4(coverage+coverage,coverage+coverage,coverage+coverage,1)*input.color;}
    else color=float4(0,0,0,(coverage-fontSampleParams.x)*fontSampleParams.y)*input.color;
    // Retail UNORM output rounds half ties upward for gray CONFIG labels.
    int4 source=int4(floor(saturate(color)*255+0.5));int4 destination=int4(round(fontBackground.Load(int3(int2(input.position.xy),0))*255));
    int3 fg=source.rgb*source.a,bg=destination.rgb*(255-source.a);
    return float4(clamp(((fg+(fg>>8)+128)>>8)+((bg+(bg>>8)+128)>>8),0,255),source.a)/255;
}
