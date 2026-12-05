// EFT quad particles, reconstructed from 0x50c020 and 0x50cd40.
// Descriptor families verified against the retail muzzle and recovery EFTs.
#ifndef TH155_EFFECT_POINT_H
#define TH155_EFFECT_POINT_H
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include "effect_curve.h"
#include "effect_random.h"
#include "effect_math.h"
#include "effect_color.h"

struct EffectPoint {
    unsigned emitter,age,phase;
    float x,y,z,dx,dy,dz,width,height,opacity;
    float lifetimeClock,absoluteClock;
    uint32_t color,colorNodes[3];
    unsigned char descriptor[472];
    float scale,nodes[6];
    int birth,hold,fade,total;
    EffectCurve::Clock speed;
    float u,v,textureTime;
    float auxiliaryU[2],auxiliaryV[2];
    unsigned textureFrame,textureNext,texturePrevious;
    EffectCurve::Clock pulse;
    EffectCurve::Clock rotation[3];
    float angles[3],verticalSpeed;
    float targetX,targetY,targetZ,wobble;
    float tangent[3];
    float sourcePhase;
    EffectRandomPool* randomSource;

    static unsigned word(const unsigned char* p) {return unsigned(p[0])|(unsigned(p[1])<<8);}
    static uint32_t dword(const unsigned char* p) {return uint32_t(p[0])|(uint32_t(p[1])<<8)|(uint32_t(p[2])<<16)|(uint32_t(p[3])<<24);}
    static float real(const unsigned char* p) {uint32_t bits=dword(p);float result;memcpy(&result,&bits,4);return result;}

    //5114fc/57e9f0: radial velocity in the plane perpendicular to context Z.
    //Keep the two cross products;substituting an orthogonal projection changes
    //the original arithmetic for nonunit,nonorthogonal affine contexts.
    static void projectedDirection(float px,float py,float pz,const float* matrix,float& vx,float& vy,float& vz){
        const float nx=matrix[8],ny=matrix[9],nz=matrix[10];
        const float cx=ny*pz-nz*py,cy=nz*px-nx*pz,cz=nx*py-ny*px;
        float squared=cx*cx;squared=squared+cy*cy;squared=squared+cz*cz;
        if(squared<=0.00001f){const uint32_t bits=0xffc00000;memcpy(&vx,&bits,4);vy=vz=vx;return;}
        vx=-(ny*cz-nz*cy);vy=-(nz*cx-nx*cz);vz=-(nx*cy-ny*cx);
        EffectMath::normalize(vx,vy,vz);
    }

    static bool supported(const unsigned char* p) {
        const uint32_t flags=dword(p+0xec);
        // Master Spark/preparation/light records:original full-life state,
        // hue RNG,axes and CPU quads checked across attached affine poses.
        const unsigned capacity=word(p+0xdc);
        // Returning from a completed ending enables the title petal layer.
        // Its existing random disk/gravity/discrete-sheet path passes30 full
        // original state/RNG/axis/quad lifetimes,including attached poses.
        if(word(p)==472 && p[2]==1 && capacity==21 && flags==0x70140 &&
           p[0xf0]==2 && p[0xf8]==1 && !p[0xf9] && real(p+0x100)==0 &&
           p[0x158]==3 && !p[0x159] && p[0x15a]==0x61 &&
           p[0x26]==3 && p[0x27]==2 && p[0x28]==2 && !p[0x29] && p[0x2a]==1 && !p[0x2b] &&
           !p[0x16c] && !p[0x16d] && p[0x16e]==0x40)return true;
        // Staffroll B petals: existing circular/local-Z and sphere sources,
        // gravity,relative Euler clocks and discrete2x2 sheet. Both original
        // records pass60 full state/RNG/axis/quad lifetimes across affine poses.
        if(word(p)==472 && p[2]==1 && flags==0x10340 &&
           ((capacity==84 && p[0xf0]==0x22) || (capacity==21 && p[0xf0]==0x30)) &&
           p[0x158]==3 && p[0x159]==0x10 && p[0x15a]==1 &&
           p[0x26]==3 && p[0x27]==2 && p[0x28]==2 && !p[0x29] && p[0x2a]==1 && !p[0x2b] &&
           !p[0x16c] && !p[0x16d] && !p[0x16e] &&
           EffectCurve::supported(p[0x168]) && EffectCurve::supported(p[0x17c]) &&
           EffectCurve::supported(p[0x19c]) && EffectCurve::supported(p[0x1b0]) &&
           EffectCurve::supported(p[0x1bc]) && EffectCurve::supported(p[0x1c2]) && EffectCurve::supported(p[0x1c8]))return true;
        // Connected resource groups:firework hue/random2x2 billboards,
        // splash billboards,and local-follow gunfire direction planes.
        // Original full-state/axes/quads:60 pose/seed cases per resource.
        const bool firework=flags==0x10348 && (capacity==2 || capacity==4) && !p[0xf0] &&
            p[0x158]==3 && p[0x159]==0x10 && (p[0x15a]==1 || p[0x15a]==0x21) &&
            p[0x26]==3 && p[0x27]==2 && p[0x28]==2 && !p[0x29] && !p[0x2a] && !p[0x2b] && p[0x16c]==32;
        const bool splash=((flags==0x10140 && capacity==36 && p[0xf0]==0x30) ||
            (flags==0x1140 && capacity==1 && !p[0xf0])) &&
            p[0x158]==3 && p[0x159]==0x10 && p[0x15a]==1 && !p[0x26] && !p[0x16c];
        const bool gunfire=capacity==1 && !p[0xf0] && p[0x158]==0x13 && !p[0x159] && p[0x15a]==1 &&
            ((flags==0x40008 && !p[0x26]) || (flags==0x60148 && p[0x26]==1)) &&
            p[0x27]==2 && p[0x28]==2 && p[0x29]==2 && p[0x2a]==1 && !p[0x2b] && !p[0x16c];
        if(word(p)==472 && p[2]==1 && (firework || splash || gunfire) && !p[0x16d] && !p[0x16e] &&
           EffectCurve::supported(p[0x168]) && EffectCurve::supported(p[0x17c]) &&
           EffectCurve::supported(p[0x19c]) && EffectCurve::supported(p[0x1b0]) &&
           EffectCurve::supported(p[0x1bc]) && EffectCurve::supported(p[0x1c2]) && EffectCurve::supported(p[0x1c8]))return true;
        const bool mikoPreparation=(flags==0x348 && capacity==5 && p[0xf0]==0x10 && p[0x158]==0x33) ||
            (flags==0x308 && capacity==1 && !p[0xf0] && (p[0x158]==3 || p[0x158]==0x33)) ||
            (flags==0x344 && capacity==42 && p[0xf0]==0x72 && p[0x158]==0x13);
        // Original preRing's four records,including both rotating billboards:
        //120 complete pose/seed lifetimes checked with the geometry dispatch.
        if(word(p)==472 && p[2]==1 && mikoPreparation && p[0x159]==0x10 && p[0x15a]==1 && !p[0x26] &&
           !p[0x16c] && !p[0x16d] && !p[0x16e] &&
           EffectCurve::supported(p[0x168]) && EffectCurve::supported(p[0x17c]) &&
           EffectCurve::supported(p[0x19c]) && EffectCurve::supported(p[0x1b0]) &&
           EffectCurve::supported(p[0x1bc]) && EffectCurve::supported(p[0x1c2]) && EffectCurve::supported(p[0x1c8]))return true;
        // Miko warp uses the existing cylinder source and direction/tangent
        // planes;all three records match90 original whole-particle lifetimes.
        if(word(p)==472 && p[2]==1 && ((flags==0x308 && (capacity==2 || capacity==11)) || (flags==0x348 && (capacity==2 || capacity==5 || capacity==11))) &&
           p[0xf0]==0x72 && p[0x158]==0x33 && p[0x159]==0x10 && p[0x15a]==1 && !p[0x26] &&
           !p[0x16c] && !p[0x16d] && !p[0x16e] &&
           EffectCurve::supported(p[0x168]) && EffectCurve::supported(p[0x17c]) &&
           EffectCurve::supported(p[0x19c]) && EffectCurve::supported(p[0x1b0]) &&
           EffectCurve::supported(p[0x1bc]) && EffectCurve::supported(p[0x1c2]) && EffectCurve::supported(p[0x1c8]))return true;
        // Sun-ring's wandering cylinder particles retain their one-cycle
        // size pulse;the complete five-record resource passes150 leaf cases.
        if(word(p)==472 && p[2]==1 && flags==0x10344 && capacity==36 && p[0xf0]==0x72 &&
           p[0x158]==3 && p[0x159]==0x10 && p[0x15a]==1 && !p[0x26] &&
           !p[0x16c] && !p[0x16d] && p[0x16e]==1 && p[0x16f]==10 &&
           EffectCurve::supported(p[0x168]) && EffectCurve::supported(p[0x17c]) &&
           EffectCurve::supported(p[0x19c]) && EffectCurve::supported(p[0x1b0]) &&
           EffectCurve::supported(p[0x1bc]) && EffectCurve::supported(p[0x1c2]) && EffectCurve::supported(p[0x1c8]))return true;
        // Fallkick trail:relative-follow direction planes,backward anchor,
        // clamped sequential2x2 sheet;30 full original lifetimes checked.
        if(word(p)==472 && p[2]==1 && flags==0x68 && capacity==6 && !p[0xf0] &&
           p[0x158]==0x13 && p[0x159]==0x20 && p[0x15a]==1 &&
           p[0x26]==1 && p[0x27]==2 && p[0x28]==2 && p[0x29]==4 && p[0x2a]==1 && !p[0x2b] &&
           !p[0x16c] && !p[0x16d] && !p[0x16e] &&
           EffectCurve::supported(p[0x168]) && EffectCurve::supported(p[0x17c]) &&
           EffectCurve::supported(p[0x19c]) && EffectCurve::supported(p[0x1b0]))return true;
        // Reimu box tracers:relative Euler clocks,shared size nodes and an
        // optional random4x4 cell. All90 original pose/seed lifetimes match.
        if(word(p)==472 && p[2]==1 && !p[0xf0] &&
           ((flags==0x40108 && (capacity==2 || capacity==3)) || (flags==0x40308 && capacity==1)) &&
           p[0x158]==0x33 && p[0x159]==0x10 && p[0x15a]==1 &&
           (!p[0x26] || (p[0x26]==3 && p[0x27]==4 && p[0x28]==4 && p[0x29]==2 && p[0x2a]==1 && !p[0x2b])) &&
           !p[0x16c] && !p[0x16d] && !p[0x16e] &&
           EffectCurve::supported(p[0x168]) && EffectCurve::supported(p[0x17c]) &&
           EffectCurve::supported(p[0x19c]) && EffectCurve::supported(p[0x1b0]))return true;
        // Buster explosion:periodic three-node colour with the existing
        // expanding,rotating billboard geometry;original30 complete lifetimes.
        if(word(p)==472 && p[2]==1 && flags==0x140 && capacity==1 && p[0xf0]==0x30 &&
           p[0x158]==3 && p[0x159]==0x10 && p[0x15a]==0x51 && !p[0x26] &&
           !p[0x16c] && p[0x16d]==10 && p[0x16e]==0x50 && p[0x16f]==2 &&
           EffectCurve::supported(p[0x168]) && EffectCurve::supported(p[0x17c]) &&
           EffectCurve::supported(p[0x19c]) && EffectCurve::supported(p[0x1b0]))return true;
        // shion_vanish sphere billboards:full original state,axes and CPU
        // quads checked across all90 attached/unattached pose/seed cases.
        if(word(p)==472 && p[2]==1 && flags==0x340 && capacity==10 && p[0xf0]==0x30 &&
           p[0x158]==3 && p[0x159]==0x10 && p[0x15a]==1 && !p[0x26] &&
           !p[0x16c] && !p[0x16d] && !p[0x16e] &&
           EffectCurve::supported(p[0x168]) && EffectCurve::supported(p[0x17c]) &&
           EffectCurve::supported(p[0x19c]) && EffectCurve::supported(p[0x1b0]) &&
           EffectCurve::supported(p[0x1bc]) && EffectCurve::supported(p[0x1c2]) && EffectCurve::supported(p[0x1c8]))return true;
        const bool sparkBall=p[0x158]==3 && p[0x159]==0x10 && p[0x15a]==1 && p[0x16c]==127 && !p[0x16e] &&
            ((flags==0x108 && (capacity==3 || capacity==6)) || (flags==0x308 && (capacity==4 || capacity==7)));
        const bool sparkTangent=p[0x158]==0x33 && !p[0x159] && (p[0x15a]==1 || p[0x15a]==0x61) &&
            p[0x16c]==127 && !(p[0x16e]&~0x40) && ((flags==0xa08 && capacity==7) ||
            (flags==0xa48 && (capacity==3 || capacity==4 || capacity==5 || capacity==7)));
        const bool sparkPlane=p[0x158]==0x13 && p[0x159]==0x10 && (p[0x15a]==1 || p[0x15a]==0xa1) &&
            p[0x16c]==32 && !p[0x16e] && ((flags==0x348 && (capacity==5 || capacity==8)) ||
            (flags==0x148 && (capacity==2 || capacity==4)));
        if(word(p)==472 && p[2]==1 && !p[0xf0] && !p[0x26] && !p[0x16d] && (sparkBall || sparkTangent || sparkPlane) &&
           EffectCurve::supported(p[0x168]) && EffectCurve::supported(p[0x17c]) &&
           EffectCurve::supported(p[0x19c]) && EffectCurve::supported(p[0x1b0]) &&
           EffectCurve::supported(p[0x1bc]) && EffectCurve::supported(p[0x1c2]) && EffectCurve::supported(p[0x1c8]))return true;
        // Straight-hit direction planes:fixed line source with randomized
        // Euler axes,including a direction parallel to the camera.
        if(word(p)==472 && p[2]==1 && flags==0x60140 && capacity==3 && p[0xf0]==0x10 &&
           p[0x158]==0x13 && p[0x159]==0x10 && p[0x15a]==1 && !p[0x26] &&
           !p[0x16c] && !p[0x16d] && !p[0x16e] &&
           EffectCurve::supported(p[0x168]) && EffectCurve::supported(p[0x17c]) &&
           EffectCurve::supported(p[0x19c]) && EffectCurve::supported(p[0x1b0]) &&
           EffectCurve::supported(p[0x1bc]) && EffectCurve::supported(p[0x1c2]) && EffectCurve::supported(p[0x1c8]))return true;
        // Camera-facing petals use the existing wandering direction clock,
        // Euler quad axes and a random two-by-two texture cell at birth.
        if(word(p)==472 && p[2]==1 && (flags==0x10340 || flags==0x340) && word(p+0xdc)>0 &&
           p[0xf0]==0x30 && p[0x158]==3 && p[0x159]==0x10 && (p[0x15a]==1 || p[0x15a]==0x61) &&
           p[0x26]==3 && p[0x27]==2 && p[0x28]==2 && !p[0x29] && p[0x2a]==1 && !p[0x2b] &&
           !p[0x16c] && !p[0x16d] && !(p[0x16e]&~0x40) &&
           EffectCurve::supported(p[0x168]) && EffectCurve::supported(p[0x17c]) &&
           EffectCurve::supported(p[0x19c]) && EffectCurve::supported(p[0x1b0]) &&
           EffectCurve::supported(p[0x1bc]) && EffectCurve::supported(p[0x1c2]) && EffectCurve::supported(p[0x1c8]))return true;
        // Lay-line planes use the existing local-follow lifetime/state clocks.
        // The source-basis and anchor variants affect deferred draw geometry.
        if(word(p)==472 && p[2]==1 && flags==8 && !p[0xf0] &&
           p[0x158]==0x33 && p[0x159]==0x25 && (p[0x15a]==1 || p[0x15a]==2) &&
           (!p[0x26] || (p[0x26]==3 && p[0x27]==2 && p[0x28]==2 && !p[0x29] && p[0x2a]==1 && !p[0x2b])) &&
           !p[0x16c] && !p[0x16d] && !p[0x16e] &&
           EffectCurve::supported(p[0x168]) && EffectCurve::supported(p[0x17c]) &&
           EffectCurve::supported(p[0x19c]) && EffectCurve::supported(p[0x1b0]) &&
           EffectCurve::supported(p[0x1bc]) && EffectCurve::supported(p[0x1c2]) && EffectCurve::supported(p[0x1c8]))return true;
        // Local-follow charged-shot quads use existing lifetime,direction,
        // size/colour and relative Euler clocks. Their state kernels are
        // checked independently of deferred draw-axis/vertex differences.
        if(word(p)==472 && p[2]==1 && (flags==8 || flags==0x40148) && !p[0xf0] &&
           (p[0x158]==0x13 || p[0x158]==0x33) && (p[0x159]==0x10 || p[0x159]==0x20) && p[0x15a]==1 &&
           !p[0x26] && !p[0x16c] && !p[0x16d] && !p[0x16e] &&
           EffectCurve::supported(p[0x168]) && EffectCurve::supported(p[0x17c]) &&
           EffectCurve::supported(p[0x19c]) && EffectCurve::supported(p[0x1b0]) &&
           EffectCurve::supported(p[0x1bc]) && EffectCurve::supported(p[0x1c2]) && EffectCurve::supported(p[0x1c8]))return true;
        // Expanding billboards include the spell blossom's sequential1x2
        // sheet,plain flash,and optional randomized color-node hue.
        if(word(p)==472 && p[2]==1 && (flags==0x60140 || flags==0x60340 || (flags==0x100 && word(p+0xdc)==1)) && p[0xf0]==0x30 &&
           p[0x158]==3 && p[0x159]==0x10 && p[0x15a]==1 &&
           (!p[0x26] || (p[0x26]==1 && p[0x27]==1 && p[0x28]==2 && p[0x29]==20 && p[0x2a]==1 && !p[0x2b])) &&
           (!p[0x16c] || flags==0x60340) && !p[0x16d] && !p[0x16e] &&
           EffectCurve::supported(p[0x168]) && EffectCurve::supported(p[0x17c]) &&
           EffectCurve::supported(p[0x19c]) && EffectCurve::supported(p[0x1b0]) &&
           EffectCurve::supported(p[0x1bc]) && EffectCurve::supported(p[0x1c2]) && EffectCurve::supported(p[0x1c8]))return true;
        // PAT-attached finger flashes and their random-orientation streaks.
        // Factory bit2 is prepared by NativeEmbeddedContext,not by the point.
        if(word(p)==472 && p[2]==1 && word(p+0xdc)<=2 &&
           (flags==0x108 || flags==0x348) && (p[0xf0]==0 || p[0xf0]==0x30) &&
           (p[0x158]==3 || p[0x158]==0x13) && p[0x159]==0x10 && p[0x15a]==1 &&
           !p[0x26] && !p[0x16c] && !p[0x16d] && !p[0x16e])return true;
        // wallHit:fixed-direction planes and a non-interpolated two-cell
        // sheet with its own base UV and a clamped final cell.
        if(word(p)==472 && p[2]==1 && word(p+0xdc)==15 && flags==8 && !p[0xf0] &&
           p[0x158]==0x13 && !p[0x159] && p[0x15a]==1 && p[0x26]==1 &&
           p[0x27]==2 && p[0x28]==1 && p[0x29] && p[0x2a]==1 && !p[0x2b] &&
           !p[0x16c] && !p[0x16d] && !p[0x16e])return true;
        // Guard flashes and direction-aligned guard streaks share the local
        // source path;the streaks retain their birth tangent for later poses.
        if(word(p)==472 && p[2]==1 && flags==0x148 && (word(p+0xdc)==1 || word(p+0xdc)==3) &&
           ((p[0xf0]==0x30 && p[0x158]==3) || (!p[0xf0] && p[0x158]==0x33)) &&
           p[0x159]==0x10 && (p[0x15a]&15)==1 && !p[0x26] &&
           !p[0x16c] && !p[0x16d] && !p[0x16e])return true;
        // Verified charge billboards:local-follow sphere sources,rotating
        // camera-facing quads and the existing size/colour/direction clocks.
        if(word(p)==472 && p[2]==1 && word(p+0xdc)>0 &&
           (flags==0x140 || flags==0x148 || flags==0x348 || flags==0xb48 || flags==0x60348) && (p[0xf0]==0x30 || p[0xf0]==0x32) &&
           (p[0xf0]!=0x32 || (p[0xf8]==1 && !p[0xf9] && real(p+0x100)==0)) &&
           p[0x158]==3 && p[0x159]==0x10 && (p[0x15a]&15)==1 &&
           (!p[0x26] || (p[0x26]==3 && p[0x27]==2 && p[0x28]==2 && (p[0x29]==0 || p[0x29]==3) && p[0x2a]==1 && !p[0x2b])) &&
           !p[0x16c] && !p[0x16d] && !p[0x16e])return true;
        // Graze petals use the existing random direction,gravity,wobble and
        // relative Euler curves,with a random cell of the2x2 sheet.
        if(word(p)==472 && p[2]==1 && word(p+0xdc)==8 && flags==0x70340 &&
           p[0xf0]==0x30 && p[0x158]==3 && p[0x159]==0x10 && p[0x15a]==2 &&
           p[0x26]==3 && p[0x27]==2 && p[0x28]==2 && !p[0x29] && !p[0x2a] && !p[0x2b] &&
           !p[0x16c] && !p[0x16d] && !p[0x16e])return true;
        // Gun-flash planes:local source,relative Euler clock and optional
        // sequential2x2 sheet. Both point records match original full lifetimes.
        if(word(p)==472 && p[2]==1 && word(p+0xdc)==1 && !p[0xf0] &&
           (flags==0x40108 || flags==0x60148) && p[0x158]==0x13 && !p[0x159] && p[0x15a]==1 &&
           (!p[0x26] || (p[0x26]==1 && p[0x27]==2 && p[0x28]==2 && p[0x29]==2 && p[0x2a]==1 && !p[0x2b])) &&
           !p[0x16c] && !p[0x16d] && !p[0x16e])return true;
        // Character-select confirmation:two expanding flashes and a24-petal
        // fixed-radius circular source. Existing radial/size/colour clocks
        // execute these same descriptor paths;the EFT header supplies scale1.2.
        if(word(p)==472 && p[2]==1 && !p[0x16c] && !p[0x16d] && !p[0x16e] &&
           ((word(p+0xdc)==1 && flags==0x140 && p[0xf0]==0x30 &&
             p[0x158]==3 && p[0x159]==0x10 && p[0x15a]==1 && !p[0x26]) ||
            (word(p+0xdc)==24 && flags==0x60144 && p[0xf0]==0x72 &&
             p[0x158]==0x13 && !p[0x159] && p[0x15a]==1 &&
             p[0x26]==3 && p[0x27]==2 && p[0x28]==2 && !p[0x29] && p[0x2a]==1 && !p[0x2b])))return true;
        // Sheep bursts share random-angle circular/radial sphere sources,
        // frozen random sheets and the already reconstructed wobble clock.
        if(word(p)==472 && p[2]==1 && word(p+0xdc)>0 &&
           ((p[0xf0]==0x72 && (((flags==0x10b44 || flags==0x10944) && p[0xf8]==1 && p[0xf9]==2) || (flags==0x10344 && !p[0xf8] && !p[0xf9])) && real(p+0x100)==0) ||
            (p[0xf0]==0x73 && flags==0xb40)) &&
           p[0x158]==3 && p[0x159]==0x10 && (p[0x15a]&15)==1 &&
           (!p[0x26] || (p[0x26]==3 && p[0x27]==2 && p[0x28]==2 && !p[0x29] && (!p[0x2a] || flags==0x10344) && !p[0x2b])) &&
           !p[0x16c] && !p[0x16d] && !(p[0x16e]&~0x40))return true;
        // Shion's charge aura:two context-Z planes and a fixed-radius radial
        // sphere. All four original records passed120 full-lifetime cases.
        if(word(p)==472 && p[2]==1 && !p[0x16c] && !p[0x16d] && !p[0x16e] &&
           p[0x159]==0x10 && p[0x15a]==1 &&
           ((p[0xf0]==0x20 && (flags==0x300 || flags==0x340) && word(p+0xdc)==1 && p[0x158]==0x33 &&
             (!p[0x26] || (p[0x26]==1 && p[0x27]==2 && p[0x28]==2 && p[0x29]==5 && p[0x2a]==1 && !p[0x2b]))) ||
            (p[0xf0]==0x73 && ((flags==0x60344 && word(p+0xdc)==5) || (flags==0x10340 && word(p+0xdc)==14)) && p[0x158]==3 &&
             p[0x26]==3 && p[0x27]==2 && p[0x28]==2 && !p[0x29] && p[0x2a]==1 && !p[0x2b])))return true;
        // Global menu cursor petals: random sphere source,radial direction,
        // independent gravity,and the shared animated 2x2 petal sheet.
        if(word(p)==472 && p[2]==1 && word(p+0xdc)==3 && flags==0x70140 &&
           p[0xf0]==0x73 && p[0x158]==3 && !p[0x159] && p[0x15a]==1 &&
           p[0x26]==3 && p[0x27]==2 && p[0x28]==2 && !p[0x29] && p[0x2a]==1 && !p[0x2b] &&
           !p[0x16c] && !p[0x16d] && !p[0x16e])return true;
        // kanzen_hyoui.eft: two flower sheets and one plain expanding flash.
        if(word(p)==472 && p[2]==1 && p[0xf0]==0x30 &&
           ((flags==0x340 && (word(p+0xdc)==1 || word(p+0xdc)==8)) || (flags==0x300 && word(p+0xdc)==2)) &&
           p[0x158]==3 && p[0x159]==0x10 && p[0x15a]==1 &&
           (!p[0x26] || (p[0x26]==3 && p[0x27]==2 && p[0x28]==2 && !p[0x29] && p[0x2a]==1 && !p[0x2b])) &&
           !p[0x16c] && !p[0x16d] && !p[0x16e])return true;
        // ROUND/FIGHT screen quads: shared size nodes, delayed letters,
        // random directions and the FIGHT spark's relative Euler curves.
        if(word(p)==472 && p[2]==1 &&
           (word(p+0xdc)==1 || word(p+0xdc)==4 || word(p+0xdc)==8) &&
           (flags==0 || flags==0x100 || flags==0xa00 || flags==0x60340) &&
           (p[0xf0]==0 || p[0xf0]==0x10 || p[0xf0]==0x30) &&
           p[0x158]==3 && p[0x159]==0x10 && (p[0x15a]==1 || p[0x15a]==0x21 || p[0x15a]==0x71) &&
           !p[0x26] && !p[0x16c] && !p[0x16d] && (p[0x16e]==0 || p[0x16e]==0x20))return true;
        // round_ko.eft: six single-particle screen billboards.
        if(word(p)==472 && p[2]==1 && word(p+0xdc)==1 && !flags &&
           (p[0xf0]==0x10 || p[0xf0]==0x30) && p[0x158]==3 &&
           p[0x159]==0x10 && p[0x15a]==1 && !p[0x26] &&
           !p[0x16c] && !p[0x16d] && !p[0x16e])return true;
        // dashLine.eft: random XY disk, row-X velocity and independent sizes.
        if(word(p)==472 && p[2]==1 && word(p+0xdc)==15 && !flags && p[0xf0]==2 &&
           p[0xf8]==1 && !p[0xf9] && real(p+0x100)==0 &&
           p[0x158]==0x13 && p[0x159]==0x20 && p[0x15a]==1 && !p[0x26] &&
           !p[0x16c] && !p[0x16d] && !p[0x16e])return true;
        // stun_star.eft: a tilted circular source, local-Z velocity and
        // billboard stars with independent size curves and a rotating face.
        if(word(p)==472 && p[2]==1 && word(p+0xdc)==11 && flags==0x34c &&
           p[0xf0]==0x22 && !p[0xf8] && p[0xf9]==1 && real(p+0x100)==0 &&
           p[0x158]==3 && p[0x159]==0x10 && p[0x15a]==1 && !p[0x26] &&
           !p[0x16c] && !p[0x16d] && p[0x16e]==1 && p[0x16f]==10 &&
           real(p+0xd0)==15 && real(p+0xd4)==0 && real(p+0xd8)==0)return true;
        // Hit billboards and direction-aligned quads share constructor/curves.
        // Low dynamic modes remain outside this descriptor family.
        if(word(p)==472 && p[2]==1 && word(p+0xdc)==16 && (p[0xf0]==0x30 || p[0xf0]==0) &&
           (flags==0x40 || flags==0x140 || flags==0x40140 || flags==0x60140) &&
           (p[0x158]==3 || (p[0x158]==0x33 && p[0x15a]==2 && p[0xf0]==0)) &&
           p[0x159]==0x10 && (p[0x15a]==1 || p[0x15a]==2 || p[0x15a]==0x61 || p[0x15a]==0x91) &&
           (!p[0x26] || (p[0x26]==3 && p[0x27]==2 && p[0x28]==1 && !p[0x29] && !p[0x2b])) &&
           !p[0x16c] && !p[0x16d] && !(p[0x16e]&15))return true;
        const bool flower=word(p)==472 && p[2]==1 && word(p+0xdc)==2 &&
            p[0xf0]==0x10 && flags==0x60340 && p[0x26]==3 &&
            p[0x27]==2 && p[0x28]==2 && !p[0x29] && p[0x2a]==1 && !p[0x2b] &&
            p[0x158]==0x33 && p[0x159]==0x10 && (p[0x15a]==1 || p[0x15a]==0x41) &&
            !p[0x16c] && !p[0x16d] && !(p[0x16e]&15) &&
            real(p+0x170)==0 && real(p+0x174)==0 && real(p+0x180)==0 &&
            real(p+0x184)==0 && real(p+0x188)==0;
        if(flower)return true;
        if(word(p)==472 && p[2]==1 && p[0xf0]==0x10 && (flags==0x20148 || flags==0x60148) &&
           (word(p+0xdc)==7 || word(p+0xdc)==4) && p[0x26]==3 &&
           p[0x27]==2 && p[0x28]==2 && !p[0x29] && !p[0x2b] &&
           p[0x158]==3 && p[0x159]==0x10 && p[0x15a]==1 &&
           !p[0x16c] && !p[0x16d] && !p[0x16e] && real(p+0x18c)==0)return true;
        if(word(p)==472 && p[2]==1 && word(p+0xdc)==18 && flags==0x340 &&
           p[0xf0]==0x72 && !p[0xf8] && !p[0xf9] && real(p+0x100)==0 &&
           p[0x158]==3 && p[0x159]==0x10 && p[0x15a]==1 && p[0x26]==3 &&
           p[0x27]==2 && p[0x28]==2 && !p[0x29] && !p[0x2b] &&
           !p[0x16c] && !p[0x16d] && !p[0x16e])return true;
        const bool recovery=p[0xf0]==0x30 && (flags==0x100 || flags==0x300 || flags==0x40) &&
            p[0x158]==3 && p[0x159]==0x10 && p[0x15a]==1 && !p[0x26];
        if(word(p)==472 && p[2]==1 && dword(p+0xec)==0x10140 && p[0xf0]==0x45 &&
           word(p+0xdc)==14 && !p[0x16c] && !p[0x16d] && p[0x16e]==1 && p[0x16f]==7 &&
           real(p+0xd0)==0 && real(p+0xd4)==-90 && real(p+0xd8)==0)return true;
        return word(p)==472 && p[2]==1 && word(p+0xdc)<=2 && ((p[0xf0]==0 && flags==0) || recovery) &&
            word(p+0x14c)==word(p+0x14e) && word(p+0x150)==word(p+0x152) && word(p+0x154)==word(p+0x156) &&
            p[0x16c]==0 && p[0x16d]==0 && p[0x16e]==0 &&
            real(p+0x180)==0 && real(p+0x184)==0 && real(p+0x188)==0 && real(p+0x18c)==0 &&
            real(p+0x1a0)>=0 && real(p+0x1b4)>=0 &&
            (p[0x26]==0 || (p[0x26]==2 && p[0x27]==2 && p[0x28]==2 && p[0x29]==2 && !p[0x2b])) &&
            EffectCurve::supported(p[0x168]) && EffectCurve::supported(p[0x17c]) &&
            EffectCurve::supported(p[0x19c]) && EffectCurve::supported(p[0x1b0]);
    }

    static void initializeTextureFrames(const unsigned char* p,EffectRandomPool& random,
                                        unsigned& frame,unsigned& next) {
        const unsigned count=unsigned(p[0x27])*p[0x28];
        if(real(p+0xc)>=1 || real(p+0xc)<=-1)frame=random.integer(0,count-1);
        next=p[0x26]==3?random.integer(0,count-1):(frame+1)%count;
    }

    EffectPoint(unsigned index,const unsigned char* p,EffectRandomPool& random,float gameScale,float px,float py,
                float xx,float xy,float yx,float yy,float shapePhase=0,const float* parent=nullptr):
        emitter(index),age(0),phase(1),x(px),y(py),z(0),dx(xx),dy(xy),dz(0),
        width(0),height(0),opacity(1),lifetimeClock(0),absoluteClock(0),color(dword(p+0x15c)),scale(gameScale),
        birth(short(word(p+0x14c))),hold(short(word(p+0x150))),fade(short(word(p+0x154))),
        total(static_cast<unsigned short>(birth+hold+fade)),speed(1,p[0x17c],p[0x17d],float(total),real(p+0x170)*gameScale,real(p+0x174)*gameScale),
        u(real(p+0xc)),v(real(p+0x10)),textureTime(0),textureFrame(0),textureNext(0),texturePrevious(0),
        pulse((p[0x16e]&15)?3:0,0,0,float(p[0x16f]),0,1),
        verticalSpeed(0),
        targetX(0),targetY(0),targetZ(0),wobble(0),sourcePhase(shapePhase),randomSource(&random) {
        memcpy(descriptor,p,472);
        for(unsigned i=0;i<2;++i){auxiliaryU[i]=real(p+0x40+52*i);auxiliaryV[i]=real(p+0x44+52*i);}
        // Retail consumes fixed-range draws, too (0x50bfc0 / 0x50c329).
        birth=short(random.integer(birth,short(word(p+0x14e))));hold=short(random.integer(hold,short(word(p+0x152))));fade=short(random.integer(fade,short(word(p+0x156))));
        total=static_cast<unsigned short>(birth+hold+fade);
        if(p[0x26]) {
            initializeTextureFrames(p,random,textureFrame,textureNext);
            texturePrevious=textureFrame;
            if(u>=1 || u<=-1)u=0;
        }
        for(unsigned i=0;i<3;++i)colorNodes[i]=dword(p+0x15c+4*i);
        if(p[0x16c]) {
            const int hue=random.integer(-int(p[0x16c]),int(p[0x16c]));
            for(auto& node:colorNodes)node=EffectColor::shiftHue(node,hue);
        }
        float low=real(p+0x170),high=real(p+0x174),factor=real(p+0x180);
        if(factor>=0.00001f) {
            float range=low*factor;low=low+random.uniform(-range,range);
            range=high*factor;high=high+random.uniform(-range,range);
        }
        speed=EffectCurve::Clock(1,p[0x17c],p[0x17d],float(total),low*scale,high*scale);
        verticalSpeed=random.uniform(real(p+0x184),real(p+0x188))*scale;
        float localX=real(p+0xc4)*scale,localY=real(p+0xc8)*scale;
        float offsetX=localX*xx;offsetX=offsetX+localY*yx;
        float offsetY=localX*xy;offsetY=offsetY+localY*yy;
        x=x+offsetX;y=y+offsetY;z=real(p+0xcc)*scale;
        if(parent){
            //509610 already applied descriptor offset/Euler to the context.
            // The point initializer copies its translation without adding it twice.
            x=parent[12];y=parent[13];z=parent[14];
            dx=parent[0];dy=parent[1];dz=parent[2];
        }
        for(unsigned axis=0;axis<2;++axis) {
            if(axis && (dword(p+0xec)&0x100)) {memcpy(nodes+3,nodes,12);break;}
            unsigned base=axis?0x1a4:0x190;
            float factor=real(p+base+0x10);
            // Descriptor order is start/end/middle; native draw order is
            // start/middle/end (0x50c393, 0x50c3bd, 0x50c3e3).
            const unsigned order[3]={0,2,1};
            for(unsigned draw=0;draw<3;++draw) {
                unsigned n=order[draw];
                float value=real(p+base+4*n);
                if(factor>=0.00001f) {
                    float range=value*factor;
                    value=value+random.uniform(-range,range);
                }
                nodes[3*axis+n]=value;
            }
            if(dword(p+0xec)&0x200) {
                nodes[3*axis+2]+=nodes[3*axis];
                nodes[3*axis+1]+=nodes[3*axis+2];
            }
            for(unsigned n=0;n<3;++n)nodes[3*axis+n]*=scale;
        }
        width=nodes[0];height=nodes[3];
        if(p[0xf0]==2 || p[0xf0]==0x32) {
            // 511960 samples angle, transforms the XY direction, then samples
            // the disk radius. Keep that draw/arithmetic order (not area-uniform).
            float angle=p[0xf8]?random.uniform(float(short(word(p+0x104))),float(short(word(p+0x106)))):shapePhase+real(p+0x108);
            sourcePhase=angle;
            angle=angle*0.01745329238474369f;
            float vx=float(::sin(double(angle)))*real(p+0x10c),vy=float(::cos(double(angle)));
            //511960 uses the same plane selector for every circular source,
            //including random-direction modes02/32,not only12/22/72.
            float local[3]={vx,vy,0};
            switch(p[0xf9]){case 1:local[1]=0;local[2]=vy;break;case 2:local[0]=vy;local[1]=vx;break;
                case 3:local[0]=0;local[1]=vx;local[2]=vy;break;case 4:local[0]=vy;local[1]=0;local[2]=vx;break;
                case 5:local[0]=0;local[1]=vy;local[2]=vx;break;}
            float rx=local[1]*yx;rx=rx+local[0]*xx;rx=rx+local[2]*0.0f;rx=rx+0.0f;
            float ry=local[1]*yy;ry=ry+local[0]*xy;ry=ry+local[2]*0.0f;ry=ry+0.0f;
            float rz=local[1]*0.0f;rz=rz+local[0]*0.0f;rz=rz+local[2]*(xx<0?-1.0f:1.0f);rz=rz+0.0f;
            if(parent){
                float value[3];for(unsigned c=0;c<3;++c){value[c]=local[1]*parent[4+c];value[c]=value[c]+local[0]*parent[c];value[c]=value[c]+local[2]*parent[8+c];}
                rx=value[0];ry=value[1];rz=value[2];
            }
            float radius=real(p+0xfc)*scale;
            if(!(dword(p+0xec)&4))radius=random.uniform(0.00001f,radius);
            x=x+rx*radius;y=y+ry*radius;z=z+rz*radius;
            if(p[0xf0]==0x32){
                const float pi=3.1415927410125732f;
                float a=random.uniform(-pi,pi),b=random.uniform(-pi,pi);
                float sine=float(::sin(double(a)));dx=float(::cos(double(a)));
                dy=float(::sin(double(b)))*sine;dz=-(float(::cos(double(b)))*sine);
            }
        } else if(p[0xf0]==0x12 || p[0xf0]==0x22 || p[0xf0]==0x92) {
            //511960 transforms the circle through its supplied context at
            //4f5f70. Attached contexts already contain the emitter rotation;
            //unattached contexts must not acquire another local rotation.
            const float fallback[16]={xx,xy,0,0,yx,yy,0,0,0,0,xx<0?-1.0f:1.0f,0,0,0,0,1};
            const float* matrix=parent?parent:fallback;
            float angle=p[0xf8]?random.uniform(float(short(word(p+0x104))),float(short(word(p+0x106)))):shapePhase+real(p+0x108);
            sourcePhase=angle;
            angle=angle*0.01745329238474369f;
            float sine=float(::sin(double(angle)))*real(p+0x10c),cosine=float(::cos(double(angle)));
            float local[3]={sine,cosine,0};
            switch(p[0xf9]){case 1:local[1]=0;local[2]=cosine;break;case 2:local[0]=cosine;local[1]=sine;break;
                case 3:local[0]=0;local[1]=sine;local[2]=cosine;break;case 4:local[0]=cosine;local[1]=0;local[2]=sine;break;
                case 5:local[0]=0;local[1]=cosine;local[2]=sine;break;}
            float radius=real(p+0xfc)*scale;
            if(!(dword(p+0xec)&4))radius=random.uniform(0.00001f,radius);
            float position[3];
            for(unsigned col=0;col<3;++col) {
                float value=local[1]*matrix[4+col];value=value+local[0]*matrix[col];
                position[col]=value+local[2]*matrix[8+col];
                position[col]=position[col]*radius;
            }
            x=x+position[0];y=y+position[1];z=z+position[2];
            if(p[0xf0]==0x92)projectedDirection(position[0],position[1],position[2],matrix,dx,dy,dz);
            else {const unsigned row=p[0xf0]==0x12?4:8;dx=matrix[row];dy=matrix[row+1];dz=matrix[row+2];}
        } else if(p[0xf0]==0x33 || p[0xf0]==0x73 || p[0xf0]==0x93) {
            // 511de0 and direction branch51144a: two random angles,random
            // radius,then normalize the local radial offset before adding
            // the emitter's translation. The sphere does not rotate/scale
            // with the emitter's rows (unlike the circular source below).
            const float pi=3.1415927410125732f;
            float a=random.uniform(-pi,pi),b=random.uniform(-pi,pi);
            float sa=float(::sin(double(a))),vx=float(::cos(double(a)));
            float vy=float(::sin(double(b)))*sa,vz=-(float(::cos(double(b)))*sa);
            float radius=real(p+0xf8)*scale;
            if(!(dword(p+0xec)&4))radius=random.uniform(0.00001f,radius);
            vx=vx*radius;vy=vy*radius;vz=vz*radius;
            x=x+vx;y=y+vy;z=z+vz;
            if(p[0xf0]==0x33){
                // Position draws belong to511de0;direction3 independently
                // consumes the next two angles through50a8c0.
                float da=random.uniform(-pi,pi),db=random.uniform(-pi,pi);
                float sine=float(::sin(double(da)));dx=float(::cos(double(da)));
                dy=float(::sin(double(db)))*sine;dz=-(float(::cos(double(db)))*sine);
            }else if(p[0xf0]==0x93){
                const float fallback[16]={xx,xy,0,0,yx,yy,0,0,0,0,xx<0?-1.0f:1.0f,0,0,0,0,1};
                projectedDirection(vx,vy,vz,parent?parent:fallback,dx,dy,dz);
            }else {dx=vx;dy=vy;dz=vz;EffectMath::normalize(dx,dy,dz);}
        } else if(p[0xf0]==0x72) {
            // 511960: the circular source increments its persistent angle
            // before sampling. Direction mode 7 normalizes the radial offset.
            float angle=p[0xf8]?random.uniform(float(short(word(p+0x104))),float(short(word(p+0x106)))):shapePhase+real(p+0x108);
            sourcePhase=angle;
            angle=angle*0.01745329238474369f;
            float vx=float(::sin(double(angle)))*real(p+0x10c),vy=float(::cos(double(angle)));
            float local[3]={vx,vy,0};
            switch(p[0xf9]){case 1:local[1]=0;local[2]=vy;break;case 2:local[0]=vy;local[1]=vx;break;
                case 3:local[0]=0;local[1]=vx;local[2]=vy;break;case 4:local[0]=vy;local[1]=0;local[2]=vx;break;
                case 5:local[0]=0;local[1]=vy;local[2]=vx;break;}
            float rx=local[1]*yx;rx=rx+local[0]*xx;rx=rx+local[2]*0.0f;
            float ry=local[1]*yy;ry=ry+local[0]*xy;ry=ry+local[2]*0.0f;
            float rz=local[1]*0.0f;rz=rz+local[0]*0.0f;rz=rz+local[2]*(xx<0?-1.0f:1.0f);
            if(parent){
                float value[3];for(unsigned c=0;c<3;++c){value[c]=local[1]*parent[4+c];value[c]=value[c]+local[0]*parent[c];value[c]=value[c]+local[2]*parent[8+c];}
                rx=value[0];ry=value[1];rz=value[2];
            }
            float radius=real(p+0xfc)*scale;
            if(!(dword(p+0xec)&4))radius=random.uniform(0.00001f,radius);
            rx=rx*radius;ry=ry*radius;rz=rz*radius;
            x=x+rx;y=y+ry;z=z+rz;
            dx=rx;dy=ry;dz=rz;EffectMath::normalize(dx,dy,dz);
        } else if(p[0xf0]==0) {
            // Direction mode 0 copies row X of the emitter context (51129c).
            const float local[3]={real(p+0xd0),real(p+0xd4),real(p+0xd8)};
            if(!parent && (local[0]!=0 || local[1]!=0 || local[2]!=0)) {
                float matrix[9];EffectMath::eulerMatrix(local,matrix);
                dx=matrix[1]*yx;dx=dx+matrix[0]*xx;dx=dx+matrix[2]*0.0f;dx=dx+0.0f;
                dy=matrix[1]*yy;dy=dy+matrix[0]*xy;dy=dy+matrix[2]*0.0f;dy=dy+0.0f;
                dz=matrix[1]*0.0f;dz=dz+matrix[0]*0.0f;dz=dz+matrix[2]*(xx<0?-1.0f:1.0f);dz=dz+0.0f;
            }
        } else if(p[0xf0]==0x10) {dx=yx;dy=yy;dz=0;if(parent){dx=parent[4];dy=parent[5];dz=parent[6];}}
        //511657..511683 explicitly falls back to row Z for radial direction
        //on a point source (0x70),after logging the invalid combination.
        else if(p[0xf0]==0x20 || p[0xf0]==0x70) {dx=dy=0;dz=xx<0?-1.0f:1.0f;if(parent){dx=parent[8];dy=parent[9];dz=parent[10];}}
        else if(p[0xf0]==0x30) {
            // 511620 selects 5112ec -> 50a8c0 for direction mode 3.
            const float pi=3.1415927410125732f;
            float a=random.uniform(-pi,pi),b=random.uniform(-pi,pi);
            float sine=float(::sin(double(a)));
            dx=float(::cos(double(a)));
            dy=float(::sin(double(b)))*sine;
            dz=-(float(::cos(double(b)))*sine);
        } else if(p[0xf0]==0x45 || p[0xf0]==0x75) {
            //512360: fixed cones advance longitude and use the upper polar
            //angle. Random cones consume longitude first,then latitude.
            float longitude=p[0xf8]?random.uniform(float(short(word(p+0xfe))),float(short(word(p+0x100)))):shapePhase+real(p+0x104);
            float latitude=p[0xf8]?random.uniform(float(short(word(p+0xfa))),float(short(word(p+0xfc)))):float(short(word(p+0xfc)));
            if(!p[0xf8])sourcePhase=longitude;
            latitude=latitude*0.01745329238474369f;longitude=longitude*0.01745329238474369f;
            float radius=float(::sin(double(latitude)));
            float vx=float(::sin(double(longitude)))*radius;
            float vy=float(::cos(double(longitude)))*radius;vy=-vy;
            float vz=float(::cos(double(latitude)));
            const float fallback[16]={xx,xy,0,0,yx,yy,0,0,0,0,xx<0?-1.0f:1.0f,0,0,0,0,1};
            const float* matrix=parent?parent:fallback;
            float position[3];for(unsigned c=0;c<3;++c){position[c]=vy*matrix[4+c];position[c]=position[c]+vx*matrix[c];position[c]=position[c]+vz*matrix[8+c];}
            x=x+position[0];y=y+position[1];z=z+position[2];
            dx=position[0];dy=position[1];dz=position[2];EffectMath::normalize(dx,dy,dz);
            if(p[0xf0]==0x45){dx=0.0f-dx;dy=0.0f-dy;dz=0.0f-dz;}
        }
        //50c6db..50c788 selects a stable reference axis and caches the
        //normalized tangent once. Near X,use Z to avoid a zero cross product.
        const float referenceX=::fabs(dx)>0.8999999761581421f?0.0f:1.0f,referenceZ=referenceX==0?1.0f:0.0f;
        tangent[0]=dy*referenceZ-dz*0.0f;tangent[1]=dz*referenceX-dx*referenceZ;tangent[2]=dx*0.0f-dy*referenceX;
        EffectMath::normalize(tangent[0],tangent[1],tangent[2]);
        // 50c7e3..50c876 applies the signed birth displacement along the
        // sampled direction after adding the emitter translation. Preserve
        // the two multiplications: direction * displacement * EFT scale.
        const float displacement=real(p+0xf4);
        if(::fabs(displacement)>=0.00001f){
            x=x+(dx*displacement)*scale;
            y=y+(dy*displacement)*scale;
            z=z+(dz*displacement)*scale;
        }
        float starts[3],ends[3];
        for(unsigned axis=0;axis<3;++axis) {
            starts[axis]=float(short(word(p+0x1b8+6*axis)));
            ends[axis]=float(short(word(p+0x1ba+6*axis)));
            float range=float(short(word(p+0x1ca+4*axis)));
            if(range)starts[axis]=starts[axis]+random.uniform(-range,range);
            range=float(short(word(p+0x1cc+4*axis)));
            if(range)ends[axis]=ends[axis]+random.uniform(-range,range);
        }
        const unsigned relative[3]={0x20000,0x40000,0x40};
        for(unsigned axis=0;axis<3;++axis) {
            if(dword(p+0xec)&relative[axis])ends[axis]=ends[axis]+starts[axis];
            rotation[axis]=EffectCurve::Clock(starts[axis]==ends[axis]?0:1,p[0x1bc+6*axis],p[0x1bd+6*axis],
                float(total),starts[axis],ends[axis]);
            angles[axis]=starts[axis];
        }
        if(dword(p+0xec)&0x10000) {
            targetX=dx;targetY=dy;targetZ=dz;wobble=random.uniform(15,60);
        }
    }

    static uint32_t interpolate(uint32_t a,uint32_t b,float weight) {
        uint32_t value=0;
        for (unsigned n=0;n<4;++n) {
            int first=int((a>>(8*n))&255),last=int((b>>(8*n))&255);
            float scaled=float(last-first)*weight;
            int channel=int(scaled+float(first));
            value|=(uint32_t(channel)&255)<<(8*n);
        }
        return value;
    }

    // 510500 transforms local-follow centers with the current emitter context.
    // World-coordinate particles keep their birth transform after it moves.
    void drawPosition(float* output,const float* attachment=nullptr) const {
        if(attachment && (dword(descriptor+0xec)&8)) {
            for(unsigned c=0;c<3;++c){float value=y*attachment[4+c];value=value+x*attachment[c];
                value=value+z*attachment[8+c];output[c]=value+attachment[12+c];}
        } else {output[0]=x;output[1]=y;output[2]=z;}
    }

    bool hasAxes() const {
        // 50ff40/50e740 dispatch by geometry,not particle flags. Every
        // billboard retains its Euler axes,including rotating plain sources.
        return (descriptor[0x158]&15)==2 || descriptor[0x158]==3 || descriptor[0x158]==0x13 || descriptor[0x158]==0x33 ||
            descriptor[0xf0]==0x72 || descriptor[0xf0]==0x73 || descriptor[0xf0]==0x22 ||
            descriptor[0xf0]==0x10 || word(descriptor+0xdc)==16;
    }
    void axes(float* output,const float* attachment=nullptr) const {
        // Geometry 0x33: direction plus its perpendicular form the basis;
        // rotation is applied before selecting width/height axes (50e740).
        float basis[9],rotation[9];
        if((descriptor[0x158]>>4)==0) {
            const float camera[9]={1,0,0,0,-1,0,0,0,-1};memcpy(basis,camera,sizeof(basis));
        } else if((descriptor[0x158]>>4)==1) {
            float direction[3]={dx,dy,dz};
            if(attachment && (dword(descriptor+0xec)&8))for(unsigned i=0;i<3;++i){
                float value=dy*attachment[4+i];value=value+dx*attachment[i];direction[i]=value+dz*attachment[8+i];
            }
            // 4f47c0 normalizes camera at-eye;the connected actor Camera2D
            // looks along -Z.4f7f60 crosses the particle direction with it.
            float side[3]={direction[1]*-1.0f-direction[2]*0.0f,
                direction[2]*0.0f-direction[0]*-1.0f,direction[0]*0.0f-direction[1]*0.0f};
            float square=side[0]*side[0];square=square+side[1]*side[1];square=square+side[2]*side[2];
            if(square>0.00001f)EffectMath::normalize(side[0],side[1],side[2]);
            const float frame[9]={direction[0],direction[1],direction[2],side[0],side[1],side[2],0,0,-1};memcpy(basis,frame,sizeof(basis));
        } else {
            float direction[3]={dx,dy,dz},side[3]={tangent[0],tangent[1],tangent[2]};
            if(attachment && (dword(descriptor+0xec)&8))for(unsigned i=0;i<3;++i){
                float value=dy*attachment[4+i];value=value+dx*attachment[i];direction[i]=value+dz*attachment[8+i];
                value=tangent[1]*attachment[4+i];value=value+tangent[0]*attachment[i];side[i]=value+tangent[2]*attachment[8+i];
            }
            const float bx=side[0],by=side[1],bz=side[2],vx=direction[0],vy=direction[1],vz=direction[2];
            float ax=by*vz-bz*vy,ay=bz*vx-bx*vz,az=bx*vy-by*vx;
            EffectMath::normalize(ax,ay,az);
            const float frame[9]={ax,ay,az,bx,by,bz,vx,vy,vz};memcpy(basis,frame,sizeof(basis));
        }
        float squared=angles[0]*angles[0];squared=squared+angles[1]*angles[1];squared=squared+angles[2]*angles[2];
        if(squared<=0.00001f) {
            for(unsigned i=0;i<6;++i)output[i]=basis[i]*(i<3?width:height);
            return;
        }
        EffectMath::eulerMatrix(angles,rotation);
        for(unsigned row=0;row<2;++row)for(unsigned column=0;column<3;++column) {
            // 57e930 calls43a360:pair Z+X and W+Y before the final sum.
            // Sequential Y+X+Z happens to agree for planar directions,but
            // changes the rotated 3D quad by a binary32 unit.
            float value=rotation[3*row+2]*basis[6+column];
            value=value+rotation[3*row]*basis[column];
            float other=0.0f;other=other+rotation[3*row+1]*basis[3+column];
            value=value+other;
            output[3*row+column]=value*(row?height:width);
        }
    }

    //50b323..50b349 propagates an emitter stop only to indefinite particles.
    //Finite particles finish their own lifetimes after emission stops.
    void stop(){if(hold<0 && phase<3)phase=3;}
    bool advance() {
        if (phase==4) return false;
        const unsigned char* p=descriptor;
        if(p[0x26]==1 || p[0x26]==2 || (p[0x26]==3 && p[0x29])) {
            textureTime=textureTime+1.0f/float(p[0x29]);
            if(textureTime>=1) {
                textureTime=textureTime-1;texturePrevious=textureFrame;textureFrame=textureNext;
                const unsigned cells=p[0x27]*p[0x28];
                textureNext=p[0x26]==3?randomSource->integer(0,cells-1):
                    p[0x26]==1 && p[0x2a]?(textureNext+1<cells?textureNext+1:cells-1):(textureNext+1)%cells;
            }
        }
        if(p[0x26]) {
            //50bcf3 adds the retained base U in every key mode. Only the
            //random-frame sentinel(abs(U)>=1) is cleared during construction.
            float baseU=real(p+0xc);if(baseU>=1 || baseU<=-1)baseU=0;
            u=float(textureFrame%p[0x27])*real(p+0x14)+baseU;
            v=float(textureFrame/p[0x27])*real(p+0x18)+real(p+0x10);
        }else if(!p[0x26]){u=u+real(p+0x1c);v=v+real(p+0x20);}
        if(dword(p+0x3c) || dword(p+0x70))for(unsigned i=0;i<2;++i){
            auxiliaryU[i]=auxiliaryU[i]+real(p+0x50+52*i);
            auxiliaryV[i]=auxiliaryV[i]+real(p+0x54+52*i);
        }
        width=EffectCurve::threePoint(p[0x19c],p[0x19d],float(total),lifetimeClock,nodes[0],nodes[1],nodes[2]);
        height=(dword(p+0xec)&0x100)?width:
            EffectCurve::threePoint(p[0x1b0],p[0x1b1],float(total),lifetimeClock,nodes[3],nodes[4],nodes[5]);
        if(p[0x16e]&15) {float multiplier=pulse.advance(1);width=width*multiplier;height=height*multiplier;}
        float position;
        //50d009..50d087:an explicit color period replaces the lifetime
        // curve with a triangle wave. Keep division,doubling and subtraction
        // order;this is independent of the size-pulse descriptor bits.
        if(p[0x16d]){
            position=absoluteClock/float(p[0x16d]);position=position+position;
            while(position>=2.f)position=position-2.f;
            if(position>=1.f){position=position-1.f;position=1.f-position;}
        }else position=EffectCurve::evaluate(p[0x168],p[0x169],float(total),lifetimeClock,0,1);
        uint32_t first,last;float weight;
        if (position<0.5f) {first=colorNodes[0];last=colorNodes[2];weight=position*2.0f;}
        else {first=colorNodes[2];last=colorNodes[1];weight=position-0.5f;weight=weight+weight;}
        color=interpolate(first,last,weight);
        float velocity=speed.advance(1.0f);
        x=x+velocity*dx;y=y+velocity*dy;z=z+velocity*dz;
        for(unsigned axis=0;axis<3;++axis)angles[axis]=rotation[axis].advance(1);
        if(dword(p+0xec)&0x10000) {
            EffectMath::approachDirection(dx,dy,dz,targetX,targetY,targetZ);
            wobble=wobble-1;
            if(wobble<=0) {
                float latitude=randomSource->uniform(-75,75),longitude=randomSource->uniform(-180,180);
                latitude=latitude*0.01745329238474369f;longitude=longitude*0.01745329238474369f;
                float radius=float(::sin(double(latitude)));
                float vx=radius*float(::sin(double(longitude)));
                float vy=radius*float(::cos(double(longitude)));vy=-vy;
                float vz=float(::cos(double(latitude)));
                float nx=dx,ny=dy,nz=dz;EffectMath::normalize(nx,ny,nz);
                float ax=0,ay=1,az=0;
                if(::fabs(double(ny))>0.9f){ax=1;ay=0;}
                float rx=dy*az-dz*ay,ry=dz*ax-dx*az,rz=dx*ay-dy*ax;
                EffectMath::normalize(rx,ry,rz);
                float sx=ry*dz-rz*dy,sy=rz*dx-rx*dz,sz=rx*dy-ry*dx;
                EffectMath::normalize(sx,sy,sz);
                targetX=vy*rx;targetX=targetX+vx*sx;targetX=targetX+vz*dx;
                targetY=vy*ry;targetY=targetY+vx*sy;targetY=targetY+vz*dy;
                targetZ=vy*rz;targetZ=targetZ+vx*sz;targetZ=targetZ+vz*dz;
                EffectMath::normalize(targetX,targetY,targetZ);
                wobble=randomSource->uniform(10,30);
            }
        }
        if(verticalSpeed || real(p+0x18c)) {y=y+verticalSpeed;verticalSpeed=verticalSpeed+real(p+0x18c);}
        ++age;
        //50b503..50b706:negative signed hold means an indefinite plateau.
        //The absolute clock continues,but the lifetime curve clock freezes.
        absoluteClock=absoluteClock+1;
        if(phase!=2 || hold>=0)lifetimeClock=lifetimeClock+1;
        if(phase<3){
            phase=1;
            if(lifetimeClock>=float(birth)){
                phase=2;
                if(hold>=0 && lifetimeClock>=float(birth+hold))phase=3;
            }
        }
        if(phase==3 && lifetimeClock>=float(birth+fade+(hold>=0?hold:0)))phase=4;
        if (phase==1) opacity=birth>0 ? (1.0f/float(birth))*lifetimeClock : 1.0f;
        else if (phase==2) opacity=1.0f;
        else if (phase==3) {
            if(fade>0){float remaining=lifetimeClock-float(birth);if(hold>=0)remaining=remaining-float(hold);
                float fraction=remaining*(1.0f/float(fade));opacity=1.0f-fraction;}
            else opacity=1.0f;
        } else opacity=0;
        return phase!=4;
    }
};
#endif
