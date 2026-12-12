// Native D3D11 path: row-vector matrices and straight-color UNORM resources.
cbuffer DrawConstants : register(b0) {
    row_major float4x4 wvp;
    float4 tint;
    float4 drawOptions;
    float4 uiGradient;
    float4 uiOrigin;
};
cbuffer PostConstants : register(b1) {
    float4 parameters;
    float4 weights[2];
    float4 stride;
};
cbuffer EffectConstants : register(b2) {
    row_major float4x4 effectLocal;
};
Texture2D image : register(t0);
Texture2D glow : register(t1);
Texture2D flow : register(t2);
SamplerState linearRepeat : register(s0);
SamplerState linearClamp : register(s1);
SamplerState linearBorder : register(s2);
struct Vertex {float4 position:POSITION;float2 uv:TEXCOORD0;};
struct Fragment {float4 position:SV_POSITION;float4 color:COLOR0;float2 uv:TEXCOORD0;};
Fragment SpriteVS(Vertex input) {
    Fragment output;
    output.position=mul(input.position,wvp);
    output.color=tint;output.uv=input.uv;return output;
}
Fragment StageVS(Vertex input) {return SpriteVS(input);}
float4 SpritePS(Fragment input):SV_TARGET {
    return image.Sample(linearRepeat,input.uv)*input.color;
}
float4 MultiplyPS(Fragment input):SV_Target {
    // Retail basic textured package82fae0,technique5,pixel variant3.
    float4 value=image.Sample(linearRepeat,input.uv);
    float3 difference=mad(value.rgb,input.color.rgb,-1);
    float alpha=value.a*input.color.a;
    return float4(mad(alpha,difference,1),alpha);
}
float4 uiTexel(int2 p) {
    return saturate(round(image.Load(int3(p,0))*255)*(1.0/255.0));
}
float4 uiLinear(float2 uv,float2 size) {
    precise float2 pixel=uv*size-.5;
    int2 ij=int2(floor(pixel));
    float2 f=frac(pixel);
    float4 a=uiTexel(ij),b=uiTexel(ij+int2(1,0));
    float4 c=uiTexel(ij+int2(0,1)),d=uiTexel(ij+1);
    precise float4 top=a+(b-a)*f.x,bottom=c+(d-c)*f.x;
    return top+(bottom-top)*f.y;
}
float4 UiTintPS(Fragment input,uint primitiveIndex:SV_PrimitiveID):SV_TARGET {
    // The two triangles in the original full-client strip interpolate from
    // different X origins. Retain the float rounding at each setup step.
    uint width,height;image.GetDimensions(width,height);
    const float2 stepUV=1.0/float2(1280,720);
    float2 size=float2(width,height);
    precise float2 uv=input.position.xy*stepUV;
    if(primitiveIndex==1) {
        uv.x=(input.position.x-.5)*stepUV.x+drawOptions.y;
    }
    precise float4 color=uiLinear(uv,size)*input.color;
    if(color.a==1)color.rgb=round(saturate(color.rgb)*255)/255;
    return color;
}
float4 StencilPS(Fragment input):SV_TARGET {
    float4 color=image.Sample(linearRepeat,input.uv)*input.color;
    if(color.a==0)discard;
    return color;
}
uint4 loadByte(Texture2D sourceTex,int2 texelIndex,int2 size,bool repeatCoords) {
    // sampleByte wraps the base once; the only possible overrun is its +1 neighbour.
    int2 address=repeatCoords?int2(texelIndex.x==size.x?0:texelIndex.x,texelIndex.y==size.y?0:texelIndex.y):clamp(texelIndex,int2(0,0),size-1);
    return uint4(floor(sourceTex.Load(int3(address,0))*255+.5));
}
float4 sampleByte(Texture2D sourceTex,float2 coord,bool repeatCoords,bool evenWeights=false,uint productMask=0) {
    uint width,height;sourceTex.GetDimensions(width,height);int2 size=int2(width,height);
    // Preserve the rounded texel product across power-of-two boundaries.
    // Menu draws supply a runtime zero, as in UiInterpolatedPS below.
    precise float2 texel=asfloat(asuint(coord*float2(size)) ^ productMask);
    float2 fixedPoint=evenWeights?round((texel-.5)*256):floor((texel-.5)*256+.5);
    int2 base=int2(floor(fixedPoint/256)),fraction=int2(fixedPoint)-base*256;
    if(repeatCoords) {
        uint2 remainder=uint2(abs(base))%uint2(size);
        base=int2(base.x<0 && remainder.x>0?size.x-int(remainder.x):int(remainder.x),
                  base.y<0 && remainder.y>0?size.y-int(remainder.y):int(remainder.y));
    }
    uint4 a=(loadByte(sourceTex,base,size,repeatCoords)*(256-fraction.x)+loadByte(sourceTex,base+int2(1,0),size,repeatCoords)*fraction.x+128)>>8;
    uint4 b=(loadByte(sourceTex,base+int2(0,1),size,repeatCoords)*(256-fraction.x)+loadByte(sourceTex,base+int2(1,1),size,repeatCoords)*fraction.x+128)>>8;
    return float4((a*(256-fraction.y)+b*fraction.y+128)>>8)/255;
}
float4 ActorPS(Fragment input):SV_TARGET {
    float4 color=sampleByte(image,input.uv,true)*input.color;
    if(drawOptions.x!=0)color.rgb=floor(color.rgb*color.a*255+.5)/255;
    return color;
}
float4 BackgroundPS(Fragment input):SV_TARGET {
    float2 uv=mad(uiGradient.zw,input.position.y-.5,mad(uiGradient.xy,input.position.x-.5,uiOrigin.xy));
    return sampleByte(image,uv,true,true)*input.color;
}
struct EffectVertex {
    float4 position:POSITION;float4 color:COLOR0;
    float2 uv:TEXCOORD0;float2 previous:TEXCOORD1;float2 next:TEXCOORD2;float fraction:TEXCOORD3;
};
struct PointVertex {
    float4 position:POSITION;float4 color:COLOR0;
    float2 previous:TEXCOORD0;float2 current:TEXCOORD1;float2 next:TEXCOORD2;float fraction:TEXCOORD3;
};
struct PointFragment {float4 position:SV_Position;float4 color:TEXCOORD1;float2 uv:TEXCOORD0;};
struct BasicPointVertex {float4 position:POSITION;float4 color:COLOR0;float2 uv:TEXCOORD0;};
struct AnimatedPointFragment {
    float4 position:SV_Position;float4 color:COLOR0;
    float2 previous:TEXCOORD0;float2 current:TEXCOORD1;float2 next:TEXCOORD2;float3 weights:TEXCOORD3;
};
PointFragment PointVS(BasicPointVertex input) {
    PointFragment output;output.position=mul(input.position,wvp);
    output.color=input.color*tint;output.uv=input.uv;return output;
}
Fragment CircleVS(BasicPointVertex input) {
    Fragment output;output.position=mul(input.position,wvp);
    output.color=input.color*tint;output.uv=input.uv;return output;
}
AnimatedPointFragment AnimatedPointVS(PointVertex input) {
    AnimatedPointFragment output;output.position=mul(input.position,wvp);
    output.color=input.color;output.previous=input.previous;output.current=input.current;output.next=input.next;
    float t=input.fraction;output.weights.z=(t*t)*.5;
    float left=1-t;output.weights.y=left*t+.5;output.weights.x=(left*left)*.5;return output;
}
float4 PointPS(PointFragment input):SV_Target {
    return image.Sample(linearRepeat,input.uv)*input.color;
}
float4 AnimatedPointPS(AnimatedPointFragment input):SV_Target {
    float4 value=image.Sample(linearRepeat,input.current)*input.weights.y;
    value=mad(image.Sample(linearRepeat,input.previous),input.weights.x,value);
    value=mad(image.Sample(linearRepeat,input.next),input.weights.z,value);
    value*=input.color;value.rgb*=tint.rgb;return exp2(log2(abs(value))*tint.a);
}
struct EffectFragment {
    float4 position:SV_POSITION;float4 color:COLOR0;
    float2 uv:TEXCOORD0;float2 previous:TEXCOORD1;float2 next:TEXCOORD2;float fraction:TEXCOORD3;
};
EffectFragment EffectVS(EffectVertex input) {
    EffectFragment output;float4 q=float4(input.position.xyz,1);
    if(drawOptions.z>0) {
        float s=sin(input.position.w),c=cos(input.position.w);
        q=drawOptions.z==1?float4(s*input.position.x,c*input.position.z,input.position.y,1):
                          float4(s*input.position.x,input.position.y,c*input.position.z,1);
        q=mul(q,effectLocal);
    }
    output.position=mul(q,wvp);
    output.position.z=drawOptions.z>0?q.z/2560+.5:0;
    output.color=input.color*tint;output.uv=input.uv;output.previous=input.previous;
    output.next=input.next;output.fraction=input.fraction;return output;
}
EffectFragment WorldRingVS(EffectVertex input) {
    EffectFragment output;
    float s=sin(input.position.w),c=cos(input.position.w);
    // Retail polar-XZ ring shaders accumulate local Y,X,Z,then translation;
    // preserve their fused operations instead of the generic strict shader.
    precise float4 world=input.position.y*effectLocal[1];
    world=mad(s*input.position.x,effectLocal[0],world);
    world=mad(c*input.position.z,effectLocal[2],world);
    world=world+effectLocal[3];
    precise float4 clip=world.y*wvp[1];
    clip=mad(world.x,wvp[0],clip);
    clip=mad(world.z,wvp[2],clip);
    output.position=mad(world.w,wvp[3],clip);
    output.color=input.color*tint;output.uv=input.uv;output.previous=input.previous;
    output.next=input.next;output.fraction=input.fraction;return output;
}
float4 EffectPS(EffectFragment input):SV_TARGET {
    float4 value=drawOptions.y==2?float4(1,1,1,1):image.Sample(linearRepeat,input.uv);
    if(drawOptions.y==1) {
        float t=input.fraction;
        value=value*(.5+t*(1-t))+image.Sample(linearRepeat,input.previous)*(.5*(1-t)*(1-t))+
              image.Sample(linearRepeat,input.next)*(.5*t*t);
    }
    value*=input.color;
    if(drawOptions.x==6)value.rgb*=value.a;
    return value;
}
float4 PolarRingPS(EffectFragment input):SV_Target {
    // Retail packages80ac60/8160c8/813608/810bc8 retain the logarithmic
    // contrast path even for the supported unit-intensity/unit-contrast material.
    float4 value=drawOptions.y==2?float4(1,1,1,1):image.Sample(linearRepeat,input.uv);
    value*=input.color;
    return exp2(log2(abs(value))*tint.a);
}
float4 CartesianRingPS(EffectFragment input):SV_Target {
    // Retail type5/package7fbc40. Currently accepted materials have unit
    // intensity/contrast,zero mask offset and absent mask/flow textures.
    float mask=glow.Sample(linearClamp,input.previous).x+drawOptions.w;
    mask=saturate((mask-.46)*12.5);
    mask=(mask*mask)*mad(mask,-2,3);
    float2 uv=mad(flow.Sample(linearBorder,input.next).xy,uiOrigin.z,input.uv);
    float4 value=image.Sample(linearRepeat,uv);value.a*=mask;
    value*=input.color;
    // Masked screen particles scale RGB by the final coverage (including
    // vertex alpha) before the contrast operation. Other modes stay straight.
    if(drawOptions.x==6)value.rgb*=value.a;
    return exp2(log2(abs(value))*uiOrigin.w);
}
int4 multiplyByte(int4 value,int factor) {
    int4 product=value*factor;
    return (product+(product>>8)+128)>>8;
}
// Some SM4 backends lower mad to two separately rounded instructions.
// A screen coordinate here is an integer with at most 11 significant bits.
// Split the gradient so each partial product is exact, then recover the
// rounding errors of the product and sum before rounding the result once.
float2 uiScreenMad(float2 gradient,float coord,float2 origin) {
    precise float2 high=asfloat(asuint(gradient)&0xfffff800u);
    precise float2 low=gradient-high;
    precise float2 product=asfloat(asuint(gradient*coord)^asuint(drawOptions.z));
    precise float2 residual=(high*coord-product)+low*coord;
    precise float2 sum=product+origin;
    precise float2 part=sum-product;
    precise float2 error=(product-(sum-part))+(origin-part);
    return sum+(error+residual);
}
float4 UiInterpolatedPS(Fragment input,uint primitiveIndex:SV_PrimitiveID):SV_TARGET {
    uint width,height;image.GetDimensions(width,height);
    float2 xy=input.position.xy-.5;
    float2 uv;
    [branch] if(uiGradient.y!=0 || uiGradient.z!=0)
        uv=uiScreenMad(uiGradient.zw,xy.y,uiScreenMad(uiGradient.xy,xy.x,uiOrigin.xy));
    else
        uv=mad(uiGradient.zw,xy.y,mad(uiGradient.xy,xy.x,uiOrigin.xy));
    // Keep the texture-size multiply rounded to float before subtracting .5.
    // Some Windows drivers contract these operations even under /Gis/precise.
    // UI drawOptions.z is zero; the runtime bitwise dependency prevents that
    // contraction without changing the coordinates or adding a texture read.
    precise float2 pixel=asfloat(asuint(uv*float2(width,height)) ^ asuint(drawOptions.z))-.5;
    int2 ij=int2(floor(pixel));float2 f=frac(pixel);
    float4 a=uiTexel(ij),b=uiTexel(ij+int2(1,0));
    float4 c=uiTexel(ij+int2(0,1)),d=uiTexel(ij+1);
    float4 top=mad(b-a,f.x,a),bottom=mad(d-c,f.x,c);
    float4 color=mad(bottom-top,f.y,top)*input.color;
    int4 source=int4(round(saturate(color)*255));
    if(drawOptions.x==1) {
        int4 destination=int4(round(glow.Load(int3(int2(input.position.xy),0))*255));
        int3 rgb=multiplyByte(source,source.a).rgb+multiplyByte(destination,255-source.a).rgb;
        return float4(clamp(rgb,0,255),source.a)/255;
    }
    return float4(multiplyByte(source,source.a).rgb,source.a)/255;
}
float4 MenuParticlePS(Fragment input):SV_TARGET {
    float2 uv=mad(uiGradient.zw,input.position.y-.5,mad(uiGradient.xy,input.position.x-.5,uiOrigin.xy));
    int4 source=int4(round(saturate(sampleByte(image,uv,true,drawOptions.x!=0,asuint(drawOptions.z))*input.color)*255));
    int4 destination=int4(round(glow.Load(int3(int2(input.position.xy),0))*255));
    int3 contribution=multiplyByte(source,source.a).rgb;
    int3 rgb=drawOptions.x==2?contribution+destination.rgb:
             drawOptions.x==3?destination.rgb-contribution:
             contribution+multiplyByte(destination,255-source.a).rgb;
    return float4(clamp(rgb,0,255),source.a)/255;
}
float4 HudPS(Fragment input):SV_TARGET {
    uint width,height;image.GetDimensions(width,height);float2 size=float2(width,height);
    int4 source;
    if(drawOptions.y==2) {
        // Retail combo Number selects point filtering with filter2.
        source=int4(floor(image.Load(int3(int2(frac(input.uv)*size),0))*255+.5));
    } else {
    float2 p=floor((input.uv*size-.5)*256+.5)/256;
    float2 uv=(float2(p.x,floor(p.y))+.5)/size;
    float4 a=floor(image.Sample(linearRepeat,uv)*255+.5);
    float4 b=floor(image.Sample(linearRepeat,uv+float2(0,1/size.y))*255+.5);
    source=int4(floor(lerp(a,b,frac(p.y))+.5));
    }
    source.rgb=int3(clamp(floor(float3(source.rgb)*tint.rgb+.5),0,255));
    int alpha=int(floor(float(source.a)*tint.a+.5));
    int4 destination=int4(floor(glow.Load(int3(int2(input.position.xy),0))*255+.5));
    int4 contribution=multiplyByte(int4(source.rgb,255),alpha);
    int4 result=drawOptions.x==2?contribution+destination:
                drawOptions.x==3?destination-contribution:
                contribution+multiplyByte(destination,255-alpha);
    result.a=alpha;
    return float4(clamp(result,0,255))/255;
}
struct PostFragment {float4 position:SV_POSITION;float2 uv:TEXCOORD0;};
float4 MenuFadePS(PostFragment input):SV_TARGET {
    // Match render-target UNORM rounding,including exact half-way products.
    int4 tintByte=int4(round(saturate(parameters)*255));
    int3 pixel=int3(int2(input.position.xy),0);
    if(weights[0].y!=0)tintByte=int4(round(glow.Load(pixel)*255));
    int4 dst=int4(floor(image.Load(pixel)*255+.5));
    int4 color=multiplyByte(int4(tintByte.rgb,255),tintByte.a)+multiplyByte(dst,255-tintByte.a);
    // Retail Sprite and solid Rectangle both use ONE/ZERO for alpha.
    color.a=tintByte.a;
    return float4(min(color,255))/255;
}
PostFragment PostVS(uint id:SV_VertexID) {
    PostFragment output;
    output.uv=float2((id<<1)&2,id&2);
    output.position=float4(output.uv*float2(2,-2)+float2(-1,1),0,1);
    return output;
}
float4 ExtractPS(PostFragment input):SV_TARGET {
    // UNORM sampling scales bytes by the reciprocal before thresholding.
    // Explicit division by 255 changes half-way bright-pass values.
    float3 value=saturate((image.Sample(linearClamp,input.uv).rgb-parameters.x)*parameters.y);
    // The UNORM blend unit rounds RGB and alpha independently before multiplication.
    return float4(value,parameters.z);
}
struct BlurFragment {
    float4 position:SV_POSITION;
    float2 uv0:TEXCOORD0;float2 uv1:TEXCOORD1;
    float2 uv2:TEXCOORD2;float2 uv3:TEXCOORD3;
    float2 uv4:TEXCOORD4;float2 uv5:TEXCOORD5;
    float2 uv6:TEXCOORD6;float2 uv7:TEXCOORD7;
};
BlurFragment BlurVS(uint id:SV_VertexID) {
    // Offset before interpolation, on the original four-vertex strip.
    // Computing these offsets in the PS changes temporal bloom rounding.
    BlurFragment o;float2 uv=float2(id&1,id>>1);
    o.position=float4(uv*float2(2,-2)+float2(-1,1),.5,1);
    float2 halfStep=stride.xy*.5;
    o.uv0=uv-halfStep;o.uv1=mad(halfStep,-3,uv);
    o.uv2=mad(halfStep,-5,uv);o.uv3=mad(halfStep,-7,uv);
    o.uv4=mad(halfStep,-9,uv);o.uv5=mad(halfStep,-11,uv);
    o.uv6=mad(halfStep,-13,uv);o.uv7=mad(halfStep,-15,uv);
    return o;
}
float4 BlurPS(BlurFragment p):SV_TARGET {
    float2 step=stride.xy*8;
    float4 value=(image.Sample(linearBorder,p.uv1)+image.Sample(linearBorder,p.uv6+step))*weights[0].y;
    value=mad(weights[0].x,image.Sample(linearBorder,p.uv7+step)+image.Sample(linearBorder,p.uv0),value);
    value=mad(weights[0].z,image.Sample(linearBorder,p.uv2)+image.Sample(linearBorder,p.uv5+step),value);
    value=mad(weights[0].w,image.Sample(linearBorder,p.uv4+step)+image.Sample(linearBorder,p.uv3),value);
    value=mad(weights[1].x,image.Sample(linearBorder,p.uv4)+image.Sample(linearBorder,p.uv3+step),value);
    value=mad(weights[1].y,image.Sample(linearBorder,p.uv2+step)+image.Sample(linearBorder,p.uv5),value);
    value=mad(weights[1].z,image.Sample(linearBorder,p.uv6)+image.Sample(linearBorder,p.uv1+step),value);
    return mad(weights[1].w,image.Sample(linearBorder,p.uv0+step)+image.Sample(linearBorder,p.uv7),value);
}
float4 PresentPS(PostFragment input):SV_TARGET {
    float4 base=image.Sample(linearClamp,input.uv);
    return float4(base.rgb+parameters.w*sampleByte(glow,input.uv,false).rgb,base.a);
}
