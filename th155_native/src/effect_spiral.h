// Finite kind5 spiral state:retail4fa3b0/4fa820 and three-column geometry.
// Bounded fixtures cover supplied affine parents;live root scheduling is separate.
#ifndef TH155_EFFECT_SPIRAL_H
#define TH155_EFFECT_SPIRAL_H
#include "effect_point.h"
#include "effect_emission.h"

struct EffectSpiral {
    unsigned age,phase,count,cursor,meshFlags,historyMask;
    int birth,hold,fade,total;
    float opacity,speed,travel,radius,angle,angularSpeed,width,radialOffset;
    EffectCurve::Clock radiusClock,offsetClock,widthClock;
    float rotation[3],matrix[16],path[2][64][3],shapeFactor;
    uint32_t colors[4];

    static bool supported(const unsigned char* p) {
        return EffectPoint::word(p)==332 && p[2]==5 &&
            (EffectPoint::dword(p+0xec)==9 || EffectPoint::dword(p+0xec)==17 || EffectPoint::dword(p+0xec)==0x3c) &&
            p[0xf9]>=2 && p[0xf9]<=p[0xfa] && p[0xfa]<=64 && p[0xfb]==1 && !p[0xfc] &&
            short(EffectPoint::word(p+0xa6))>=0 && short(EffectPoint::word(p+0xa8))>=0 &&
            short(EffectPoint::word(p+0xaa))>=0 &&
            short(EffectPoint::word(p+0xa6)+EffectPoint::word(p+0xa8)+EffectPoint::word(p+0xaa))>0 &&
            EffectPoint::real(p+0xac)==0 && EffectCurve::supported(p[0x110]) &&
            EffectCurve::supported(p[0x12c]) && EffectCurve::supported(p[0x138]);
    }
    static bool texturedSupported(const unsigned char* p){
        return supported(p) && EffectPoint::dword(p+8)>2 && !p[0x26] &&
            EffectPoint::real(p+0x1c)==0 && EffectPoint::real(p+0x20)==0;
    }
    EffectSpiral(const unsigned char* p,EffectRandomPool& random,const float* parent):
        age(0),phase(1),count(0),cursor(0),meshFlags(EffectPoint::dword(p+0xec)),birth(short(EffectPoint::word(p+0xa6))),
        hold(short(EffectPoint::word(p+0xa8))),fade(short(EffectPoint::word(p+0xaa))),total(short(birth+hold+fade)),
        opacity(1),speed(0),travel(0),radius(EffectPoint::real(p+0x108)),angle(0),angularSpeed(0),
        width(EffectPoint::real(p+0x130)),radialOffset(EffectPoint::real(p+0x124)),
        radiusClock(radius==EffectPoint::real(p+0x10c)?0:1,p[0x110],p[0x111],float(total),radius,EffectPoint::real(p+0x10c)),
        offsetClock(radialOffset==EffectPoint::real(p+0x128)?0:1,p[0x12c],p[0x12d],float(total),radialOffset,EffectPoint::real(p+0x128)),
        widthClock(width==EffectPoint::real(p+0x134)?0:1,p[0x138],p[0x139],float(total),width,EffectPoint::real(p+0x134)) {
        unsigned capacity=1;while(capacity<p[0xfa])capacity*=2;historyMask=capacity-1;
        shapeFactor=EffectPoint::real(p+0x114);
        for(unsigned i=0;i<4;++i)colors[i]=EffectPoint::dword(p+0x13c+4*i);
        angle=random.uniform(0,360);
        count=random.integer(p[0xf9],p[0xfa]);
        speed=random.uniform(EffectPoint::real(p+0x100),EffectPoint::real(p+0x104));
        angularSpeed=random.uniform(EffectPoint::real(p+0x11c),EffectPoint::real(p+0x120));
        rotation[0]=random.uniform(-float(p[0xf6]),float(p[0xf6]))+float(short(EffectPoint::word(p+0xf0)));
        rotation[1]=random.uniform(-float(p[0xf8]),float(p[0xf8]))+float(short(EffectPoint::word(p+0xf4)));
        rotation[2]=random.uniform(-float(p[0xf7]),float(p[0xf7]))+float(short(EffectPoint::word(p+0xf2)));
        float local[9];EffectMath::eulerMatrix(rotation,local);
        memcpy(matrix,parent,sizeof(matrix));memset(path,0,sizeof(path));
        for(unsigned row=0;row<3;++row)for(unsigned col=0;col<4;++col) {
            // 57e930/43a360 groups(Z+X)+(W+Y),including zero W.
            float value=local[3*row+2]*parent[8+col];value=value+local[3*row]*parent[col];
            float other=0.0f*parent[12+col];other=other+local[3*row+1]*parent[4+col];
            matrix[4*row+col]=value+other;
        }
    }
    bool advance(unsigned emitterTick,float spacingThreshold=1000000.0f) {
        if(phase==4)return false;
        radius=radiusClock.advance(1);radialOffset=offsetClock.advance(1);width=widthClock.advance(1);
        float previous[3];memcpy(previous,path[1][(cursor-1)&historyMask],sizeof(previous));
        // The stock emitter's update counter starts at one. Its first update
        // retains the initial history head; later updates decrement it.
        if(emitterTick>1)cursor=(cursor-1)&historyMask;
        unsigned next=(cursor+1)&historyMask;
        memcpy(path[1][cursor],path[1][next],sizeof(path[1][cursor]));
        path[1][cursor][2]=path[1][cursor][2]+speed;
        float radians=angle*0.01745329238474369f;
        path[0][cursor][0]=float(::sin(double(radians)))*radius;
        path[0][cursor][1]=float(::cos(double(radians)))*radius;
        path[0][cursor][2]=0;
        for(unsigned axis=0;axis<3;++axis)path[0][cursor][axis]=path[0][cursor][axis]+path[1][cursor][axis];
        float dx=path[0][cursor][0]-previous[0],dy=path[0][cursor][1]-previous[1],dz=path[0][cursor][2]-previous[2];
        float distance=dx*dx;distance=distance+dy*dy;distance=distance+dz*dz;
        distance=float(::sqrt(double(distance)));
        if(!age || distance>=spacingThreshold)for(unsigned h=0;h<2;++h)for(unsigned i=1;i<count;++i)
            memcpy(path[h][(cursor+i)&historyMask],path[h][cursor],sizeof(path[h][cursor]));
        travel=travel+speed;angle=angle+angularSpeed;
        ++age;phase=age<unsigned(birth)?1:age<unsigned(birth+hold)?2:age<unsigned(total)?3:4;
        opacity=phase==1?(1.f/float(birth))*float(age):phase==2?1.f:phase==3?1.f-(float(age)-float(birth)-float(hold))*(1.f/float(fade)):0;
        return phase!=4;
    }
    void position(unsigned index,float* output) const {
        unsigned at=(cursor+index)&historyMask;
        float factor=1;if(index){factor=shapeFactor/float(count);factor=factor*float(index);factor=factor+1;}
        float local[3];
        for(unsigned axis=0;axis<3;++axis) {
            float value=path[0][at][axis]-path[1][at][axis];value=value*factor;
            local[axis]=path[1][at][axis]+value;
        }
        for(unsigned axis=0;axis<3;++axis) {
            float value=local[1]*matrix[4+axis];value=value+local[0]*matrix[axis];
            value=value+local[2]*matrix[8+axis];output[axis]=value+matrix[12+axis];
        }
    }
    void vertices(unsigned index,const float* camera,float* positions,uint32_t* tint) const {
        float limit=float(age)-1;if(limit>float(count-1))limit=float(count-1);if(limit<0.00001f)limit=0.00001f;
        float fraction=float(index)/limit;if(fraction>1)fraction=1;
        float weight,first,last;
        if(!(meshFlags&8)){first=radialOffset;last=width;weight=fraction;}
        else if(fraction<0.5f){first=radialOffset;last=width;weight=fraction+fraction;}
        else{first=width;last=radialOffset;weight=fraction-0.5f;weight=weight+weight;}
        float thickness=(last-first)*weight;thickness=thickness+first;
        float center[3],offset[3]={0,0,0};position(index,center);
        unsigned a=(cursor+(index?index-1:index))&historyMask,b=(cursor+index+(index?0:1))&historyMask;
        float tangent[3];for(unsigned i=0;i<3;++i)tangent[i]=path[0][b][i]-path[0][a][i];
        float length=tangent[0]*tangent[0];length=length+tangent[1]*tangent[1];length=length+tangent[2]*tangent[2];
        if(!(!index && (meshFlags&16)) && float(::sqrt(double(length)))>0.00001f) {
            float world[3];
            for(unsigned axis=0;axis<3;++axis) {
                float value=tangent[1]*matrix[4+axis];value=value+tangent[0]*matrix[axis];
                value=value+tangent[2]*matrix[8+axis];world[axis]=value+0.0f;
            }
            EffectMath::normalize(world[0],world[1],world[2]);
            offset[0]=world[1]*camera[2]-world[2]*camera[1];
            offset[1]=world[2]*camera[0]-world[0]*camera[2];
            offset[2]=world[0]*camera[1]-world[1]*camera[0];
            EffectMath::normalize(offset[0],offset[1],offset[2]);
            for(unsigned axis=0;axis<3;++axis)offset[axis]=offset[axis]*thickness;
        }
        for(unsigned axis=0;axis<3;++axis){positions[axis]=center[axis];positions[3+axis]=center[axis]+offset[axis];positions[6+axis]=center[axis]-offset[axis];}
        for(unsigned i=0;i<2;++i) {
            uint32_t color=EffectPoint::interpolate(colors[2*i],colors[2*i+1],fraction);
            unsigned alpha=!index && (meshFlags&16)?0:unsigned(float(color>>24)*opacity);
            uint32_t packed=(alpha<<24)|((color&255)<<16)|(color&0xff00)|((color>>16)&255);
            tint[i]=packed;
        }
        tint[2]=tint[1];
    }
};

// Share the actual pool with PAT6,whose emission and update phases are separate.
struct EffectSpiralPool {
    std::vector<EffectSpiral> particles;
    std::vector<unsigned> serials,liveSlots,freeSlots;
    unsigned nextSerial;
    explicit EffectSpiralPool(const unsigned char* descriptor):nextSerial(0) {
        particles.reserve(EffectPoint::word(descriptor+0xdc));
        serials.resize(EffectPoint::word(descriptor+0xdc));
        liveSlots.reserve(serials.size());freeSlots.reserve(serials.size());
        for(unsigned i=0;i<serials.size();++i)freeSlots.push_back(i);
    }
    void spawn(const unsigned char* descriptor,EffectRandomPool& random,const float* parent) {
            if(!freeSlots.empty()) {
                unsigned slot=freeSlots.front();freeSlots.erase(freeSlots.begin());
                EffectSpiral fresh(descriptor,random,parent);
                if(slot==particles.size())particles.push_back(fresh);
                else {
                    // Retail reuses both history objects without resetting
                    // their heads, and clears only the selected prefix.
                    fresh.cursor=particles[slot].cursor;
                    memcpy(fresh.path,particles[slot].path,sizeof(fresh.path));
                    for(unsigned h=0;h<2;++h)memset(fresh.path[h],0,fresh.count*3*sizeof(float));
                    particles[slot]=fresh;
                }
                serials[slot]=nextSerial++;liveSlots.push_back(slot);
            }
    }
    void update(unsigned emitterTick) {
        for(unsigned i=0;i<liveSlots.size();) {
            unsigned slot=liveSlots[i];
            if(particles[slot].advance(emitterTick,500.0f))++i;
            else {freeSlots.push_back(slot);liveSlots.erase(liveSlots.begin()+i);}
        }
    }
};
struct EffectSpiralEmitter:EffectSpiralPool {
    EffectEmission clock;
    EffectSpiralEmitter(const unsigned char* descriptor,EffectRandomPool& random):
        EffectSpiralPool(descriptor),clock(1,descriptor,1.0f,random){}
    void advance(const float* parent) {
        if(clock.advance()) {
            spawn(clock.descriptor,*clock.random,parent);
            // The real context redraws its interval even when the pool is full.
            clock.finish();
        }
        update(clock.age);
    }
};
#endif
