// Packed BGR/HSV conversions4f42f0/4f44b0;retain byte quantization and hue wrap.
#ifndef TH155_EFFECT_COLOR_H
#define TH155_EFFECT_COLOR_H
#include <stdint.h>
#include <math.h>
namespace EffectColor {
inline uint32_t toHSV(uint32_t color){
    const int b=color&255,g=(color>>8)&255,r=(color>>16)&255;
    const int low=b<g?(b<r?b:r):(g<r?g:r),high=b>g?(b>r?b:r):(g>r?g:r);
    int degrees=0;
    if(high!=low){
        if(high==r)degrees=((g-b)*60/(high-low)+360)%360;
        else if(high==g)degrees=(b-r)*60/(high-low)+120;
        else degrees=(r-g)*60/(high-low)+240;
    }
    float hue=float(degrees)/360.f;hue=hue*256.f;
    float saturation=high?float(high-low)/float(high):0.f;saturation=saturation*255.f;
    return (color&0xff000000u)|unsigned(high)|(unsigned(saturation)<<8)|((unsigned(hue)&255)<<16);
}
inline unsigned byte(float value){return unsigned(value<0?0:value>255?255:value);}
inline uint32_t fromHSV(uint32_t color){
    const float s=float((color>>8)&255)/255.f,v=float(color&255)/255.f;
    float h=float((color>>16)&255)/255.f;h=h*359.999908447265625f;h=h/60.f;
    const float f=h-float(::floor(double(h)));
    const float p=(1.f-s)*v,q=(1.f-f*s)*v,t=(1.f-(1.f-f)*s)*v;
    float b,g,r;
    if(h<1.f){b=p;g=t;r=v;}else if(h<2.f){b=p;g=v;r=q;}
    else if(h<3.f){b=t;g=v;r=p;}else if(h<4.f){b=v;g=q;r=p;}
    else if(h<5.f){b=v;g=p;r=t;}else{b=q;g=p;r=v;}
    return (color&0xff000000u)|byte(b*255.f)|(byte(g*255.f)<<8)|(byte(r*255.f)<<16);
}
inline uint32_t shiftHue(uint32_t color,int delta){
    uint32_t hsv=toHSV(color);hsv=(hsv&0xff00ffffu)|(((unsigned((hsv>>16)&255)+unsigned(delta))&255)<<16);
    return fromHSV(hsv);
}
}
#endif
