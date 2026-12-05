// Retail kind-3 ring curves (4f07b0, 4f1010, 4f29c0).
// Geometry remains in the polar coordinates consumed by the retail vertex shader.
#ifndef TH155_EFFECT_RING_H
#define TH155_EFFECT_RING_H
#include "effect_point.h"
#include "effect_emitter_clock.h"

struct EffectRing:EffectEmitterClock {
    unsigned segments;
    float inner,outer,middle;
    EffectCurve::Clock innerClock,outerClock,heightClock,angularClock,scaleXClock,scaleZClock;
    float height,angularSpeed,angle;
    float uOffset,vOffset,uStep,vStep,uvWidth,uvHeight;
    float textureOffset[3][2],textureStep[3][2],textureSize[3][2];
    float emitterRotation[3],emitterOffset[3];
    uint32_t colors[3],colorNodes[6];
    float softness;
    float geometry[9];
    float rotation[3],rotationNodes[3],rotationVelocity[3],rotationAge;
    EffectCurve::Clock rotationClocks[3];
    unsigned rotationAxis;
    float rotationBias;
    unsigned colorKind,colorParameter;
    bool billboard;


    // State support is independent of texture/shader support. Hit rings have
    // nonlinear radii/colors and fixed Euler rotation; their textured draw path
    // must be verified separately before enabling them in the battle renderer.
    static bool curvesSupported(const unsigned char* p,bool shaderExtras=false,bool spinning=false) {
        if(EffectPoint::word(p)!=388 || p[2]!=3 || (p[0xe0]!=64 && p[0xe0]!=32 && !(spinning && p[0xe0]==48)) ||
           !EffectPoint::word(p+0xaa) || (EffectPoint::dword(p+0xdc)>3 && EffectPoint::dword(p+0xdc)!=9 && !(spinning && EffectPoint::dword(p+0xdc)==0x200)) ||
           !EffectCurve::supported(p[0xec]) || !EffectCurve::supported(p[0xf8]) ||
           !EffectCurve::supported(p[0x104]) || !EffectCurve::supported(p[0x110]) ||
           !EffectCurve::supported(p[0x160]) || !EffectCurve::supported(p[0x138]) ||
           !EffectCurve::supported(p[0x144]) || p[0x12c] ||
           (EffectPoint::word(p+0x162)!=360 && !(spinning && EffectPoint::word(p+0x162)==180)) || p[0x164])return false;
        if(!shaderExtras && EffectPoint::real(p+0x17c)!=0)return false;
        const unsigned zero[]={0x16c,0x170};
        for(unsigned i=0;i<sizeof(zero)/sizeof(zero[0]);++i)
            if(!shaderExtras && EffectPoint::real(p+zero[i])!=0)return false;
        for(unsigned i=0;i<3;++i)
            if(EffectPoint::real(p+0x114+4*i)!=EffectPoint::real(p+0x120+4*i))return false;
        return true;
    }
    static bool supported(const unsigned char* p) {
        if(untexturedMeshSupported(p))return true;
        return EffectPoint::word(p)==388 && p[2]==3 && !EffectPoint::dword(p+8) &&
            EffectPoint::dword(p+0xdc)==1 && p[0xe0] &&
            !EffectPoint::word(p+0xa4) && EffectPoint::word(p+0xa6)>0 &&
            EffectPoint::word(p+0xaa)>0 &&
            !p[0xec] && !p[0xf8] && !p[0x160] &&
            EffectPoint::real(p+0xfc)==0 && EffectPoint::real(p+0x100)==0 &&
            EffectPoint::real(p+0x108)==0 && EffectPoint::real(p+0x10c)==0 &&
            EffectPoint::real(p+0x130)==1 && EffectPoint::real(p+0x134)==1 &&
            EffectPoint::real(p+0x13c)==1 && EffectPoint::real(p+0x140)==1 &&
            EffectPoint::word(p+0x162)==360 && !p[0x164] &&
            EffectPoint::real(p+0x16c)==0 && EffectPoint::real(p+0x170)==0 &&
            EffectPoint::real(p+0x17c)==0;
    }
    static bool untexturedMeshSupported(const unsigned char* p) {
        return curvesSupported(p) && !EffectPoint::dword(p+8) &&
            EffectPoint::dword(p+0xdc)<=1 && p[0xe0]==64 &&
            //Spell-break's alpha billboard shares the original ring stream;
            //12 original state/stop/vertex/matrix cases qualify technique2.
            (p[0xb0]==3 || (p[0xb0]==2 && EffectPoint::dword(p+0xdc)==1)) &&
            EffectPoint::real(p+0xfc)==0 && EffectPoint::real(p+0x100)==0 &&
            EffectPoint::real(p+0x108)==0 && EffectPoint::real(p+0x10c)==0 &&
            EffectPoint::real(p+0x114)==0 && EffectPoint::real(p+0x118)==0 && EffectPoint::real(p+0x11c)==0 &&
            EffectPoint::real(p+0xc4)==0 && EffectPoint::real(p+0xc8)==0 && EffectPoint::real(p+0xcc)==0;
    }
    static bool billboard32MeshSupported(const unsigned char* p){
        return curvesSupported(p) && p[0xe0]==32 && EffectPoint::dword(p+0xdc)==1 &&
            !p[0x26] && !EffectPoint::dword(p+0x3c) && !EffectPoint::dword(p+0x70) && p[0xb0]==3 &&
            EffectPoint::real(p+0xfc)==0 && EffectPoint::real(p+0x100)==0 &&
            EffectPoint::real(p+0x108)==0 && EffectPoint::real(p+0x10c)==0 &&
            EffectPoint::real(p+0x130)==1 && EffectPoint::real(p+0x134)==1 &&
            EffectPoint::real(p+0x13c)==1 && EffectPoint::real(p+0x140)==1;
    }
    static bool texturedMeshSupported(const unsigned char* p) {
        return curvesSupported(p) && p[0xe0]==64 &&
            EffectPoint::real(p+0xfc)==0 && EffectPoint::real(p+0x100)==0 &&
            EffectPoint::real(p+0x108)==0 && EffectPoint::real(p+0x10c)==0 &&
            EffectPoint::dword(p+8)>2 &&
            // Splash's attached billboard(type3) uses the same verified CPU
            // stream/matrix as type2. Keep its original flag3 and64 sectors.
            (EffectPoint::dword(p+0xdc)==0 || EffectPoint::dword(p+0xdc)==2 || EffectPoint::dword(p+0xdc)==3) && !p[0x26] &&
            !EffectPoint::dword(p+0x3c) && !EffectPoint::dword(p+0x70) &&
            EffectPoint::real(p+0xc)==0 && EffectPoint::real(p+0x10)==0 &&
            (EffectPoint::real(p+0x14)==1 || (EffectPoint::dword(p+0xdc)==3 && EffectPoint::real(p+0x14)==0.5f)) &&
            EffectPoint::real(p+0x18)==1;
    }
    static bool dashMeshSupported(const unsigned char* p) {
        return curvesSupported(p) && p[0xe0]==32 && !EffectPoint::dword(p+0xdc) &&
            EffectPoint::dword(p+8)>2 && !p[0x26] &&
            !EffectPoint::dword(p+0x3c) && !EffectPoint::dword(p+0x70) &&
            EffectPoint::real(p+0x14)==1 && (EffectPoint::real(p+0x18)==1 || EffectPoint::real(p+0x18)==0.5f);
    }
    static bool ellipseMeshSupported(const unsigned char* p) {
        // Static rotated texture with independently scaled radial axes.
        // Texture-transform pixel parity is tracked separately from ring state.
        return curvesSupported(p) && p[0xe0]==32 && !EffectPoint::dword(p+0xdc) &&
            EffectPoint::dword(p+8)>2 && p[0x26]==4 && p[0xb0]==3 &&
            !EffectPoint::dword(p+0x3c) && !EffectPoint::dword(p+0x70) &&
            EffectPoint::real(p+0xfc)==0 && EffectPoint::real(p+0x100)==0 &&
            EffectPoint::real(p+0x108)==0 && EffectPoint::real(p+0x10c)==0;
    }
    static bool chargeMeshSupported(const unsigned char* p){
        return curvesSupported(p) && EffectPoint::dword(p+8)>2 &&
            EffectPoint::dword(p+0xdc)==1 && p[0xe0]==64 && p[0xb0]==3 &&
            !p[0x26] && short(EffectPoint::word(p+0xa8))<0 &&
            EffectPoint::real(p+0xfc)==0 && EffectPoint::real(p+0x100)==0 &&
            EffectPoint::real(p+0x108)==0 && EffectPoint::real(p+0x10c)==0;
    }
    static bool cartesianMeshSupported(const unsigned char* p){
        if(!curvesSupported(p) || EffectPoint::dword(p+0xdc)!=9 || EffectPoint::dword(p+8)<=2 ||
           EffectPoint::word(p+0x24) || p[0x26] || EffectPoint::dword(p+0x3c) || EffectPoint::dword(p+0x70) ||
           EffectPoint::word(p+0x6c) || EffectPoint::real(p+0xfc)!=0 || EffectPoint::real(p+0x100)!=0 ||
           EffectPoint::real(p+0x108)!=0 || EffectPoint::real(p+0x10c)!=0)return false;
        for(unsigned i=0;i<4;++i)if(EffectPoint::real(p+0xb4+4*i)!=1)return false;
        return true;
    }
    static bool maskedWorldMeshSupported(const unsigned char* p){
        // Fallkick type4:fixed local-follow ring with changing height and a
        // scrolling secondary mask. The absent primary uses retail's fallback.
        return curvesSupported(p) && EffectPoint::dword(p+0xdc)==2 && p[0xe0]==32 && p[0xb0]==3 &&
            EffectPoint::dword(p+8)==3106983559u && EffectPoint::dword(p+0x3c)==566997932u &&
            !EffectPoint::dword(p+0x70) && !p[0x26] && !p[0x5a] && !p[0x8e] &&
            EffectPoint::real(p+0x108)==0 && EffectPoint::real(p+0x10c)==0;
    }
    static bool worldMeshSupported(const unsigned char* p){
        return curvesSupported(p) && !EffectPoint::dword(p+8) && !EffectPoint::dword(p+0x3c) && !EffectPoint::dword(p+0x70) &&
            !EffectPoint::dword(p+0xdc) && p[0xb0]==2 &&
            EffectPoint::real(p+0xfc)==0 && EffectPoint::real(p+0x100)==0 &&
            EffectPoint::real(p+0x108)==0 && EffectPoint::real(p+0x10c)==0;
    }
    static bool worldVolumeMeshSupported(const unsigned char* p){
        //Coin cyclone:96 original phase/color/radius/rotation cases pass.
        //UV mode2,180-degree tessellation and alternating half-sector draw
        //offset remain explicit visual debts;this is functional admission.
        if(curvesSupported(p,false,true) && (EffectPoint::dword(p+0xdc)==0x200 || !EffectPoint::dword(p+0xdc)) &&
           (p[0xe0]==32 || p[0xe0]==48) && p[0xb0]==2 && EffectPoint::dword(p+8)==431973485u &&
           !EffectPoint::dword(p+0x3c) && !EffectPoint::dword(p+0x70) && p[0x26]==2 &&
           EffectPoint::real(p+0x14)==.125f && EffectPoint::real(p+0x18)==.25f)return true;
        //All five tornado records share this world-volume stream. Their
        //original state,stop,CPU vertices and matrices passed60 cases.
        if(curvesSupported(p,true) && EffectPoint::dword(p+0xdc)==2 && p[0xe0]==32 && p[0xb0]==2 &&
           EffectPoint::dword(p+8)==3179033245u && !EffectPoint::dword(p+0x3c) && !EffectPoint::dword(p+0x70) &&
           !p[0x26] && EffectPoint::real(p+0x14)==.25f)return true;
        //Vacuum's original state,stop behavior,CPU mesh and matrix pass the
        //kind3 oracle. Its extra shader parameters retain a visual debt;they
        //do not change the implemented ring simulation or lifetime.
        return curvesSupported(p,true) && !EffectPoint::dword(p+0xdc) && p[0xe0]==32 && p[0xb0]==2 &&
            EffectPoint::dword(p+8)==255066868u && !EffectPoint::dword(p+0x3c) && !EffectPoint::dword(p+0x70) &&
            !p[0x26] && EffectPoint::real(p+0xc)==0 && EffectPoint::real(p+0x10)==0 &&
            EffectPoint::real(p+0x14)==1 && EffectPoint::real(p+0x18)==2 &&
            EffectPoint::real(p+0x16c)==2 && EffectPoint::real(p+0x170)==2 && EffectPoint::real(p+0x17c)==1;
    }
    static bool multiplicativeBillboardSupported(const unsigned char* p){
        return curvesSupported(p) && !p[0x26] && !EffectPoint::dword(p+0x3c) && !EffectPoint::dword(p+0x70) &&
            EffectPoint::dword(p+0xdc)==1 && p[0xe0]==64 && p[0xb0]==7 &&
            EffectPoint::real(p+0xfc)==0 && EffectPoint::real(p+0x100)==0 &&
            EffectPoint::real(p+0x108)==0 && EffectPoint::real(p+0x10c)==0;
    }
    explicit EffectRing(const unsigned char* p,float gameScale=1):EffectEmitterClock(p),segments(p[0xe0]),
        inner(EffectPoint::real(p+0xe4)*gameScale),outer(EffectPoint::real(p+0xf0)*gameScale),middle(0),
        innerClock(1,p[0xec],p[0xed],float(total),inner,EffectPoint::real(p+0xe8)*gameScale),
        outerClock(1,p[0xf8],p[0xf9],float(total),outer,EffectPoint::real(p+0xf4)*gameScale),
        heightClock(1,p[0x104],p[0x105],float(total),EffectPoint::real(p+0xfc)*gameScale,EffectPoint::real(p+0x100)*gameScale),
        angularClock(1,p[0x110],p[0x111],float(total),EffectPoint::real(p+0x108),EffectPoint::real(p+0x10c)),
        scaleXClock(1,p[0x138],p[0x139],float(total),EffectPoint::real(p+0x130),EffectPoint::real(p+0x134)),
        scaleZClock(1,p[0x144],p[0x145],float(total),EffectPoint::real(p+0x13c),EffectPoint::real(p+0x140)),
        height(EffectPoint::real(p+0xfc)*gameScale),angularSpeed(EffectPoint::real(p+0x108)),angle(0),
        uOffset(EffectPoint::real(p+0xc)),vOffset(EffectPoint::real(p+0x10)),
        uStep(EffectPoint::real(p+0x1c)),vStep(EffectPoint::real(p+0x20)),
        uvWidth(EffectPoint::real(p+0x14)),uvHeight(EffectPoint::real(p+0x18)),
        softness(EffectPoint::real(p+0x168)),colorKind(p[0x160]),colorParameter(p[0x161]),
        billboard((EffectPoint::dword(p+0xdc)&1)!=0) {
        rotationAge=0;
        for(unsigned i=0;i<6;++i)colorNodes[i]=EffectPoint::dword(p+0x148+4*i);
        for(unsigned i=0;i<3;++i)colors[i]=colorNodes[2*i];
        for(unsigned i=0;i<3;++i){rotationNodes[i]=EffectPoint::real(p+0x114+4*i);rotation[i]=0;}
        for(unsigned i=0;i<3;++i)rotationVelocity[i]=hold<0?EffectPoint::real(p+0x120+4*i):0;
        for(unsigned i=0;i<3;++i){emitterRotation[i]=EffectPoint::real(p+0xd0+4*i);emitterOffset[i]=EffectPoint::real(p+0xc4+4*i)*gameScale;}
        unsigned axis=(EffectPoint::dword(p+0xdc)&1)?2:1;
        rotationAxis=axis;rotationBias=-float(EffectPoint::word(p+0x162))*0.5f;
        for(unsigned i=0;i<3;++i)rotationClocks[i]=EffectCurve::Clock(1,p[0x12c],p[0x12d],float(total),rotationNodes[i],EffectPoint::real(p+0x120+4*i));
        rotationNodes[axis]=rotationNodes[axis]+rotationBias;
        memset(geometry,0,sizeof(geometry));
        for(unsigned layer=0;layer<3;++layer)for(unsigned axis=0;axis<2;++axis){
            textureOffset[layer][axis]=EffectPoint::real(p+0xc+52*layer+4*axis);
            textureStep[layer][axis]=EffectPoint::real(p+0x1c+52*layer+4*axis);
            textureSize[layer][axis]=EffectPoint::real(p+0x14+52*layer+4*axis);
        }
    }
    bool advance() {
        if(!advanceClock())return phase!=4;
        inner=innerClock.advance(1);outer=outerClock.advance(1);
        height=heightClock.advance(1);angularSpeed=angularClock.advance(1);
        angle=angle+angularSpeed;
        uOffset=uOffset+uStep;vOffset=vOffset+vStep;
        for(unsigned layer=0;layer<3;++layer)for(unsigned axis=0;axis<2;++axis)
            textureOffset[layer][axis]=textureOffset[layer][axis]+textureStep[layer][axis];
        memcpy(rotation,rotationNodes,sizeof(rotation));
        //4f0e21 initializes a finite vector curve;4f12d6 samples it before
        //adding the half-sector Euler offset. Indefinite holds use velocity.
        if(hold>=0){for(unsigned axis=0;axis<3;++axis)rotation[axis]=rotationClocks[axis].advance(1);
            rotation[rotationAxis]=rotation[rotationAxis]+rotationBias;}
        //4f0dc1..4f0e1f /4f133e..4f1394:for an indefinite hold,the end
        //Euler vector is velocity. Its absolute clock keeps running on fade.
        rotationAge=rotationAge+1;
        if(hold<0)for(unsigned axis=0;axis<3;++axis)rotation[axis]=rotation[axis]+rotationAge*rotationVelocity[axis];
        // Each native color clock samples before incrementing, like scalar curves.
        // 4f4170 normalizes each endpoint channel before the vector curve,
        // then converts back to bytes. Packed-byte interpolation rounds differently.
        for(unsigned i=0;i<3;++i)colors[i]=colorSample(colorNodes[2*i],colorNodes[2*i+1],colorKind,colorParameter,float(total),float(age-1));
        float difference=outer-inner;middle=difference*softness;middle=middle+inner;
        // 4f121d..4f12ce writes x/z radii and the ring's outer-band height.
        const float scaleX=scaleXClock.advance(1),scaleZ=scaleZClock.advance(1);
        geometry[0]=inner*scaleX;geometry[1]=0;geometry[2]=inner*scaleZ;
        geometry[3]=middle*scaleX;geometry[4]=height*softness;geometry[5]=middle*scaleZ;
        geometry[6]=outer*scaleX;geometry[7]=height;geometry[8]=outer*scaleZ;
        sampleOpacity();
        return phase!=4;
    }
    void vertices(unsigned segment,float* output) const {
        float angle=(360.0f/float(segments))*float(segment);
        angle=angle*0.01745329238474369f;
        const unsigned order[3]={1,2,0};
        for(unsigned i=0;i<3;++i) {
            unsigned n=order[i];
            memcpy(output+5*i,geometry+3*n,12);output[5*i+3]=angle;
            uint32_t color=colors[n],a=EffectColor::byte(float(color>>24)*opacity);
            color=(color&0xffffff)|(a<<24);
            // Native vertex color is RGBA bytes; descriptor colors are ARGB.
            color=(color&0xff00ff00)|((color&255)<<16)|((color>>16)&255);
            memcpy(output+5*i+4,&color,4);
        }
    }
    // Type-2 stream from 4f1620/4f33e0. Hit rings use the complete texture,
    // eight horizontal repeats, and radial UVs .5/0/1 for the three bands.
    void texturedVertices(unsigned segment,float* output) const {
        float polar[15];vertices(segment,polar);
        float u=uOffset,step=(8.0f/float(segments))*uvWidth;
        for(unsigned i=0;i<segment;++i)u=u+step;
        const float v[3]={0.5f,0,1};
        for(unsigned i=0;i<3;++i) {
            memcpy(output+7*i,polar+5*i,20);
            output[7*i+5]=u;output[7*i+6]=v[i]*uvHeight+vOffset;
        }
    }
    void emitterMatrix(float x,float y,float direction,float* output) const {
        float basis[9];EffectMath::eulerMatrix(emitterRotation,basis);
        for(unsigned r=0;r<3;++r) {
            output[4*r]=basis[3*r]*direction;
            output[4*r+1]=basis[3*r+1];output[4*r+2]=basis[3*r+2]*direction;output[4*r+3]=0;
        }
        output[12]=x+emitterOffset[0]*direction;output[13]=y+emitterOffset[1];
        output[14]=emitterOffset[2];output[15]=1;
    }
    void dashMatrix(float x,float y,float direction,float* output) const {
        float parent[16],local[9];emitterMatrix(x,y,direction,parent);
        EffectMath::eulerMatrix(rotation,local);
        for(unsigned r=0;r<3;++r) {
            for(unsigned c=0;c<3;++c) {
                float v=local[3*r+1]*parent[4+c];v=v+local[3*r]*parent[c];
                v=v+local[3*r+2]*parent[8+c];output[4*r+c]=v+0.0f;
            }
            output[4*r+3]=0;
        }
        memcpy(output+12,parent+12,16);
    }
    void matrix(float x,float y,float z,float* output) const {
        float rotated[9];EffectMath::eulerMatrix(rotation,rotated);
        const float basis[9]={1,0,0,0,billboard?-1.0f:1.0f,0,0,0,billboard?-1.0f:1.0f};
        for(unsigned row=0;row<3;++row) {
            for(unsigned column=0;column<3;++column) {
                float value=rotated[3*row+1]*basis[3+column];
                value=value+rotated[3*row]*basis[column];
                value=value+rotated[3*row+2]*basis[6+column];
                output[4*row+column]=value+0.0f;
            }
            output[4*row+3]=0;
        }
        output[12]=x;output[13]=y;output[14]=z;output[15]=1;
    }
    static void localMatrix(float x,float y,float* output) {
        // 4f12e5 applies -360/2 degrees on the billboard Z axis. 57e930
        // uses the retail quaternion polynomial, then retains translation.
        float angle=-180.0f*0.01745329238474369f;
        float sine,cosine;EffectMath::quaternionSinCos(angle*0.5f,sine,cosine);
        float twice=sine+sine,diagonal=1.0f-twice*sine,off=twice*cosine;
        const float matrix[16]={diagonal,-off,0,0,-off,-diagonal,0,0,0,0,-1,0,x,y,0,1};
        memcpy(output,matrix,sizeof(matrix));
    }
};
#endif
