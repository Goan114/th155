// Direct hit EFT roots. Original point/trajectory kernels retain descriptor order.
#ifndef TH155_EFFECT_HIT_H
#define TH155_EFFECT_HIT_H
#include <string>
#include "effect_emission.h"
#include "effect_spark.h"
#include "effect_ring.h"

struct EffectHit {
    struct Emitter {
        EffectEmission clock;
        bool active;
        std::vector<EffectPoint> points;
        std::vector<EffectSpark> sparks;
        std::vector<EffectRing> rings;
        Emitter(unsigned index,const unsigned char* descriptor,float scale,EffectRandomPool& random):
            clock(index,descriptor,scale,random,false),active(true) {
            if(descriptor[2]==3)rings.push_back(EffectRing(descriptor,scale));
            else if(descriptor[2]==1) {
                const auto capacity=EffectPoint::word(descriptor+0xdc);points.reserve(capacity);
                // Retail prepares the base emitter texture and every pool
                // slot before initializing any root emission context.
                if(descriptor[0x26])for(unsigned slot=0;slot<=capacity;++slot){
                    unsigned frame=0,next=0;EffectPoint::initializeTextureFrames(descriptor,random,frame,next);
                }
            } else sparks.reserve(EffectPoint::word(descriptor+0xdc));
        }
        void emit(float x,float y,float z) {
            const unsigned char* p=clock.descriptor;
            if(p[2]==3)return;
            if(active) {
                bool spawn=clock.advance();active=clock.alive();
                if(active && spawn) {
                    for(unsigned i=0;i<p[0xe2];++i) {
                        if(p[2]==1) {
                            points.push_back(EffectPoint(clock.index,p,*clock.random,clock.scale,x,y,1,0,0,1));
                            points.back().z=points.back().z+z;
                        } else sparks.push_back(EffectSpark(p,*clock.random,clock.scale,x,y,1,z));
                    }
                    clock.finish();
                }
            }
        }
        bool update_particles() {
            if(clock.descriptor[2]==3) {
                if(rings.empty())return false;
                if(rings[0].advance())return true;
                rings.clear();return false;
            }
            for(unsigned i=0;i<points.size();) {
                if(points[i].advance())++i;else points.erase(points.begin()+i);
            }
            for(unsigned i=0;i<sparks.size();) {
                if(sparks[i].advance())++i;else sparks.erase(sparks.begin()+i);
            }
            return active || !points.empty() || !sparks.empty();
        }
        bool advance(float x,float y,float z){emit(x,y,z);return update_particles();}
    };
    unsigned id;
    unsigned embeddedBefore=0;
    bool initialized=false;
    float x,y,z;
    std::vector<Emitter> emitters;
    // Retain transport buffers across frames; no per-particle stream allocation.
    std::string text;
    std::vector<uint32_t> vertices;
    EffectHit(unsigned identity,float px,float py,float pz):id(identity),x(px),y(py),z(pz) {}
    template<class Read> bool load_reader(Read read,EffectRandomPool& random) {
        unsigned char header[36],descriptor[472];
        if(!read(header,36) || memcmp(header,"eft$",4))return false;
        emitters.reserve(header[4]);
        for(unsigned i=0;i<header[4];++i) {
            if(!read(descriptor,2))return false;
            unsigned size=EffectPoint::word(descriptor);
            if((size!=320 && size!=388 && size!=472) || !read(descriptor+2,size-2))return false;
            // Root factory 4ebf72 tests descriptor+4, not the editor byte +3.
            if(descriptor[4]&1)continue;
            unsigned kind=descriptor[2];
            if(kind==3) {
                if(header[5] || !EffectRing::texturedMeshSupported(descriptor))return false;
            } else {
                if(kind==1?!EffectPoint::supported(descriptor):kind!=7 || !EffectSpark::supported(descriptor))return false;
                if(!descriptor[0xe2] || descriptor[0xe2]>EffectPoint::word(descriptor+0xdc) ||
               !descriptor[0xe3] || descriptor[0xe3]!=descriptor[0xe4])return false;
            }
            emitters.push_back(Emitter(i,descriptor,EffectPoint::real(header+20),random));
        }
        return true;
    }
    void initialize() {
        for(auto& emitter:emitters)emitter.clock.initialize();
        initialized=true;
    }
    bool load(FILE* file,EffectRandomPool& random) {
        const bool ok=load_reader([file](void* out,unsigned n){return fread(out,1,n,file)==n;},random);
        if(ok)initialize();
        return ok;
    }
    bool load(const std::vector<unsigned char>& bytes,EffectRandomPool& random,bool defer=false) {
        size_t at=0;
        const bool ok=load_reader([&](void* out,unsigned n){if(n>bytes.size()-at)return false;memcpy(out,bytes.data()+at,n);at+=n;return true;},random);
        if(ok && !defer)initialize();
        return ok;
    }
    bool advance() {
        bool live=false;
        for(unsigned i=0;i<emitters.size();++i)if(emitters[i].advance(x,y,z))live=true;
        return live;
    }
    void emit(){for(auto& emitter:emitters)emitter.emit(x,y,z);}
    bool update_particles(){bool live=false;for(auto& emitter:emitters)if(emitter.update_particles())live=true;return live;}
};
#endif
