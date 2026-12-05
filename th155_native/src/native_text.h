// String.Set/Append layout from retail 0x465a00/0x465a40 and 0x466060.
#ifndef TH155_NATIVE_TEXT_H
#define TH155_NATIVE_TEXT_H
#include "native_font.h"
#include <algorithm>
#include <cmath>
#include <string>
namespace NativeText {
struct String {
    const NativeFont::Font& font;
    float spacing=0,lineSpacing=0,cursorX=0,cursorY=0,width=0,height=0;
    bool verticalBounds=false,normalizedLine=false;
    std::vector<NativeFont::Vertex> vertices;
    explicit String(const NativeFont::Font& source):font(source){}
    void set(const std::string& text) {
        vertices.clear();cursorX=cursorY=width=height=0;append(text);
    }
    void append(const std::string& text) {
        float x=cursorX,y=cursorY,gap=spacing,scale=1,rubyStart=0;
        bool vertical=false;int mode=0;
        float lineSize=float(font.spacing)*2.0f+float(font.size);
        if(verticalBounds)width=lineSize;else height=lineSize;
        auto remaining=[&](size_t index)->unsigned {
            unsigned n=0;
            while(++index<text.size() && text[index]!=']') {
                if(static_cast<unsigned char>(text[index])>=0x81)++index;
                ++n;
            }
            return n;
        };
        for(size_t i=0;i<text.size() && text[i];++i) {
            unsigned key=static_cast<unsigned char>(text[i]);
            bool doubleByte=(key>=0x81 && key<=0x9f) || key>=0xe0;
            if(doubleByte) {
                key=(key<<8)|(i+1<text.size()?static_cast<unsigned char>(text[i+1]):0);++i;
            } else if(key=='\\') {
                unsigned escape=i+1<text.size()?static_cast<unsigned char>(text[++i]):0;
                if(escape=='n') {
                    float nextLine=float(font.size)+lineSpacing;
                    if(verticalBounds){height=(std::max)(height,x);width=nextLine+width;}
                    else {width=(std::max)(width,x);height=nextLine+height;}
                    x=0;y+=nextLine;
                } else if(escape=='R' || escape=='r') {
                    if(mode!=1){mode=1;rubyStart=x;}
                    ++i;
                } else if(escape=='T' || escape=='t') {
                    if(mode!=3) {
                        cursorX=float(font.size)+x+gap;cursorY=y;vertical=true;
                        float distance=float(font.size)*0.25f*float(remaining(i)+1)+1.0f;
                        y=distance+y;mode=3;
                    }
                    ++i;
                }
                continue;
            } else if(key=='|' && mode==1) {
                unsigned n=remaining(i);
                if(!n)throw std::runtime_error("empty ruby annotation");
                float delta=x-gap-rubyStart;
                delta-=(float(font.size)-spacing)*float(n)/2.0f;
                cursorX=x;cursorY=y;
                float distributed=float(std::ceil(double(delta/float(n))));
                gap=distributed;
                if(distributed<spacing/2.0f){gap=spacing/2.0f;distributed=delta;}
                x=distributed*0.5f+rubyStart;y=cursorY-float(font.size)/2.0f;
                scale=1.0f/2.0f;mode=2;continue;
            } else if(key==']' && (mode==2 || mode==3)) {
                x=cursorX;y=cursorY;gap=spacing;scale=1;vertical=false;mode=0;continue;
            }
            const NativeFont::Glyph* glyph=font.find(static_cast<uint16_t>(key));
            // The native FontTexture constructor clears its 65536 lookup words;
            // absent keys therefore select the font's first glyph.
            if(!glyph)glyph=&font.glyphs[0];
            size_t at=vertices.size();vertices.resize(at+4);
            float advance=NativeFont::quad(font,*glyph,x,y,scale,vertical,normalizedLine,vertices.data()+at)+gap;
            if(vertical)y-=advance;else x+=advance;
        }
        if(vertices.empty())width=height=0;
        else {
            float lastX=vertices.back().x;
            if(verticalBounds)height=(std::max)(height,lastX);else width=(std::max)(width,lastX);
        }
        cursorX=x;cursorY=y;
    }
};
}
#endif
