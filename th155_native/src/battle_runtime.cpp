#include <cstdarg>
#include <cstdio>
#include <string>
#include <cstddef>
#include <utility>

#include <squirrel.h>
#include <sqstdaux.h>
#include <sqstdblob.h>
#include <sqstdio.h>
#include <sqstdmath.h>
#include <sqstdstring.h>
#include <sqstdsystem.h>
#ifdef __EMSCRIPTEN__
#include <emscripten.h>
#else
#include <windows.h>
#include <mmsystem.h>
#include "native_asset_io.h"
#define EMSCRIPTEN_KEEPALIVE
#endif
#include "battle_runtime.h"
#include "effect_random.h"
#ifndef __EMSCRIPTEN__
#include "native_replay_effects.h"
#endif
#include "effect_curve.h"
#include "effect_point.h"
#include "effect_emission.h"
#include "effect_jobs.h"
#include "native_effect_mask.h"
#include "effect_ring.h"
#include "effect_hit.h"
#ifdef TH155_TEST_EFFECT_SCHEDULE
#include "../tests/hit_window_state_dump.h"
#endif
#include "effect_stun.h"
#include "contact_point.h"
#include "native_csv.h"
#include "native_camera_vm.h"
#ifndef __EMSCRIPTEN__
#include "native_font_vm.h"
#include "native_replay_vm.h"
#include "native_audio_vm.h"
#include "native_fade_vm.h"
#include "native_text_input.h"
#include "native_world_vm.h"
#include "native_actor_group_vm.h"
#include "native_actor_manager_vm.h"
#include "native_actor_proc_group_vm.h"
#include "native_animation_controller_vm.h"
#include "native_sensor_vm.h"
#include "native_vector_vm.h"
#include "native_stage_vm.h"
#include "native_actor_contact_vm.h"
#include "native_player_input_vm.h"
#include "native_input_command_vm.h"
#ifdef TH155_TEST_FUNCTION_TRACE
#include "../tests/native_function_trace.h"
#endif
#ifdef TH155_TEST_SCRIPT_STATE_AUDIT
#include "../tests/native_script_state_audit.h"
#endif
#endif
#include <new>

#ifndef __EMSCRIPTEN__
std::shared_ptr<th155::NativePlayerInput> native_player_input_handle(HSQUIRRELVM v,SQInteger at) {
    return NativePlayerInputVM::handle(v,at).input;
}
#endif

namespace {
HSQUIRRELVM vm = 0;
HSQOBJECT terminateCallback={OT_NULL};
SQInteger set_terminate_function(HSQUIRRELVM v) {
    const auto type=sq_gettype(v,2);
    if(type!=OT_NULL && type!=OT_CLOSURE && type!=OT_NATIVECLOSURE)
        return sq_throwerror(v,"termination callback must be a function or null");
    HSQOBJECT next;sq_getstackobj(v,2,&next);sq_addref(v,&next);
    sq_release(v,&terminateCallback);terminateCallback=next;return 1;
}
void close_session() {
    if(!vm)return;
    // Release owns the last callback. Clear it before invoking, since the
    // original battle.Release clears this registration from inside itself.
    const SQInteger top=sq_gettop(vm);
    HSQOBJECT callback=terminateCallback;sq_resetobject(&terminateCallback);
    if(!sq_isnull(callback)) {
        sq_pushobject(vm,callback);sq_pushroottable(vm);
        sq_call(vm,1,SQFalse,SQTrue);
        sq_settop(vm,top);sq_release(vm,&callback);
    }
    sq_release(vm,&terminateCallback);sq_resetobject(&terminateCallback);
#ifndef __EMSCRIPTEN__
#ifdef TH155_TEST_FUNCTION_TRACE
    NativeFunctionTrace::shutdown(vm);
#endif
    th155::native_replay_effects().reset();
    NativeActorVM::shutdown(vm);
    NativeAnimationControllerVM::shutdown();
    NativeInputCommandVM::shutdown(vm);
    NativeActorGroupVM::shutdown(vm);
    NativeTextInputVM::reset();
#endif
    sq_close(vm);vm=0;
#ifndef __EMSCRIPTEN__
    th155::native_embedded_world().reset();
#endif
}
bool battleEnded=false;
bool windowModePending=false,windowFullscreen=false,windowVsync=true;
th155::NativeRawInput rawInput;
const char* inputActions[]={"left","right","up","down","b0","b1","b2","b3","b4","b5","b10","t0","t1","t2"};
const int inputBits[]={1,2,4,8,16,32,64,128,256,512,1024,48,96,192};
int inputBindings[2][2][14];
int inputDeviceIds[2]={-1,-1};
SQInteger input_assign(HSQUIRRELVM v){SQInteger side,id;sq_getinteger(v,2,&side);sq_getinteger(v,3,&id);inputDeviceIds[side]=id;return 0;}
SQInteger input_active(HSQUIRRELVM v){sq_pushbool(v,rawInput.active);return 1;}
SQInteger input_key(HSQUIRRELVM v){sq_pushinteger(v,th155::native_first_key(rawInput));return 1;}
SQInteger input_pad(HSQUIRRELVM v){sq_pushinteger(v,th155::native_first_pad_button(rawInput));return 1;}
SQInteger input_pad_count(HSQUIRRELVM v){sq_pushinteger(v,SQInteger(rawInput.pads.size()));return 1;}
SQInteger input_system_mask(HSQUIRRELVM v){SQInteger id;sq_getinteger(v,2,&id);sq_pushinteger(v,th155::native_system_mask(rawInput,id));return 1;}
SQInteger input_set_bindings(HSQUIRRELVM v) {
    const SQInteger top=sq_gettop(v);
    for(int kind=0;kind<2;++kind) {
        sq_pushstring(v,kind?"pad":"key",-1);
        if(SQ_FAILED(sq_get(v,2)))return sq_throwerror(v,"configuration input table is missing");
        const SQInteger array=sq_gettop(v);
        for(int side=0;side<2;++side) {
            sq_pushinteger(v,side);if(SQ_FAILED(sq_get(v,array)))return sq_throwerror(v,"configuration player bindings are missing");
            const SQInteger table=sq_gettop(v);
            for(int action=0;action<14;++action) {
                SQInteger code=-1;sq_pushstring(v,inputActions[action],-1);
                if(SQ_SUCCEEDED(sq_get(v,table))){sq_getinteger(v,-1,&code);sq_pop(v,1);}
                inputBindings[kind][side][action]=code;
            }
            sq_pop(v,1);
        }
        sq_settop(v,top);
    }
    return 0;
}
SQInteger set_window_mode(HSQUIRRELVM vm) {
    SQBool fullscreen,vsync;sq_getbool(vm,2,&fullscreen);sq_getbool(vm,3,&vsync);
    windowFullscreen=fullscreen!=0;windowVsync=vsync!=0;windowModePending=true;return 0;
}
SQInteger end_battle(HSQUIRRELVM) {battleEnded=true;return 0;}
#ifndef __EMSCRIPTEN__
SQInteger window_time_ms(HSQUIRRELVM vm){sq_pushinteger(vm,SQInteger(timeGetTime()));return 1;}
SQInteger window_sleep_ms(HSQUIRRELVM vm) {
    SQInteger ms;
    sq_getinteger(vm,2,&ms);
    if(ms<0)return sq_throwerror(vm,"negative sleep duration");
    Sleep(static_cast<DWORD>(ms));
    return 0;
}
#ifdef TH155_TEST_EFFECT_SCHEDULE
SQInteger load_effect_schedule(HSQUIRRELVM vm){const SQChar* path;sq_getstring(vm,2,&path);EffectSchedule::load(path);return 0;}
SQInteger effect_schedule_context(HSQUIRRELVM vm){
    SQInteger v[6];for(unsigned i=0;i<6;++i)sq_getinteger(vm,i+2,v+i);
    sq_pushinteger(vm,EffectSchedule::context(v[0],v[1],v[2],v[3],v[4],v[5]));return 1;
}
SQInteger finish_effect_schedule(HSQUIRRELVM vm){sq_pushinteger(vm,EffectSchedule::finish());return 1;}
SQInteger load_late_window(HSQUIRRELVM vm){const SQChar* path;sq_getstring(vm,2,&path);EffectSchedule::load_late_window(path);return 0;}
SQInteger set_late_window_frame(HSQUIRRELVM vm){SQInteger frame;sq_getinteger(vm,2,&frame);EffectSchedule::set_late_frame(unsigned(frame));return 0;}
SQInteger finish_late_window(HSQUIRRELVM vm){sq_pushinteger(vm,EffectSchedule::finish_late_window());return 1;}
SQInteger load_mixed_window(HSQUIRRELVM vm){const SQChar* path;sq_getstring(vm,2,&path);EffectSchedule::load_mixed_window(path);return 0;}
SQInteger set_mixed_window_frame(HSQUIRRELVM vm){SQInteger frame;sq_getinteger(vm,2,&frame);EffectSchedule::set_mixed_frame(unsigned(frame));return 0;}
SQInteger finish_mixed_window(HSQUIRRELVM vm){sq_pushinteger(vm,EffectSchedule::finish_mixed_window());return 1;}
SQInteger load_point_window(HSQUIRRELVM vm){const SQChar* path;sq_getstring(vm,2,&path);EffectSchedule::load_point_window(path);return 0;}
SQInteger begin_point_operation(HSQUIRRELVM vm){
    SQInteger v[4];for(unsigned i=0;i<4;++i)sq_getinteger(vm,i+2,v+i);
    EffectSchedule::begin_point_operation(v[0],v[1],v[2],v[3]);return 0;
}
SQInteger end_point_operation(HSQUIRRELVM){EffectSchedule::end_point_operation();return 0;}
SQInteger finish_point_window(HSQUIRRELVM vm){sq_pushinteger(vm,EffectSchedule::finish_point_window());return 1;}
SQInteger load_hit_window(HSQUIRRELVM vm){const SQChar* path;SQInteger first;sq_getstring(vm,2,&path);sq_getinteger(vm,3,&first);EffectSchedule::load_hit_window(path,unsigned(first));return 0;}
SQInteger set_hit_window_frame(HSQUIRRELVM vm){SQInteger frame;sq_getinteger(vm,2,&frame);EffectSchedule::set_hit_frame(unsigned(frame));return 0;}
SQInteger finish_hit_window(HSQUIRRELVM vm){
    auto owner=static_cast<EffectHit*>(EffectSchedule::hit_window().owner);
    unsigned count=EffectSchedule::finish_hit_window();dump_hit_window_state(*owner,count);
    sq_pushinteger(vm,count);return 1;
}
#endif
#endif
std::string result;
EffectRandomPool effectRandom;
EffectJobs effectJobs;
th155::NativeEffectMask effectMask,refreshMask;
#ifndef __EMSCRIPTEN__
// Direct hits and PAT6 roots share one creation-ordered dispatch list in
// retail. Walk each embedded prefix once, before the corresponding direct
// root. The final VM call drains the remaining roots and ends the phase.
template<void (th155::NativeEmbeddedRoot::*operation)()>
void run_embedded_phase(unsigned through=~0u) {
    static unsigned visited=0;
    if(through!=~0u && through<=visited)return;
    auto& roots=th155::native_embedded_world().roots;
    auto i=visited?roots.upper_bound(visited):roots.begin();
    for(;i!=roots.end() && i->first<=through;++i) {
#ifdef TH155_TEST_EFFECT_TRACE
        auto& root=*i->second;
        const unsigned phase=operation==&th155::NativeEmbeddedRoot::prepare?10:operation==&th155::NativeEmbeddedRoot::emit?11:12;
        EffectTrace::Scope observed(i->first,phase,0,0xffffffff,root.flags,unsigned(root.stopped));
#endif
        (i->second.get()->*operation)();
    }
    visited=through==~0u?0:through;
}
SQInteger embedded_effect_prepare(HSQUIRRELVM){run_embedded_phase<&th155::NativeEmbeddedRoot::prepare>();return 0;}
SQInteger embedded_effect_emit(HSQUIRRELVM){run_embedded_phase<&th155::NativeEmbeddedRoot::emit>();return 0;}
SQInteger embedded_effect_update(HSQUIRRELVM){run_embedded_phase<&th155::NativeEmbeddedRoot::update>();return 0;}
SQInteger embedded_effect_observe(HSQUIRRELVM v){const SQChar* name;sq_getstring(v,2,&name);th155::native_embedded_world().observe(name);return 0;}
SQInteger embedded_effect_snapshot(HSQUIRRELVM v){
    using NativeWorldVM::integer;auto& world=th155::native_embedded_world();sq_newarray(v,0);
    for(const auto& item:world.observations){const auto& o=*item.second;sq_newtable(v);
        integer(v,"id",o.id);integer(v,"updates",o.updates);integer(v,"end_reason",o.end_reason);integer(v,"stopped",o.stopped);
        sq_pushstring(v,"emitters",-1);sq_newarray(v,0);
        for(const auto& e:o.emitters){sq_newtable(v);integer(v,"index",e.index);integer(v,"kind",e.kind);integer(v,"births",e.births);integer(v,"retired",e.retired);integer(v,"peak",e.peak);integer(v,"live",e.live);integer(v,"active_updates",e.active_updates);integer(v,"draws",e.draws);integer(v,"ended",e.ended);sq_arrayappend(v,-2);}
        sq_newslot(v,-3,SQFalse);sq_arrayappend(v,-2);
    }return 1;
}
SQInteger replay_effect_reset(HSQUIRRELVM){th155::native_replay_effects().reset();return 0;}
SQInteger replay_common_create(HSQUIRRELVM v){SQInteger motion,take;sq_getinteger(v,2,&motion);sq_getinteger(v,3,&take);sq_pushinteger(v,th155::native_replay_effects().create_common(unsigned(motion),unsigned(take)));return 1;}
SQInteger replay_common_update(HSQUIRRELVM v){SQInteger id,key;sq_getinteger(v,2,&id);sq_getinteger(v,3,&key);th155::native_replay_effects().update_common(unsigned(id),unsigned(key));return 0;}
SQInteger replay_common_release(HSQUIRRELVM v){SQInteger id;sq_getinteger(v,2,&id);th155::native_replay_effects().release_common(unsigned(id));return 0;}
SQInteger replay_common_commit(HSQUIRRELVM v){
    SQInteger id;SQFloat x,y,direction;SQBool visible;sq_getinteger(v,2,&id);sq_getfloat(v,3,&x);sq_getfloat(v,4,&y);sq_getfloat(v,5,&direction);sq_getbool(v,6,&visible);
    th155::native_replay_effects().commit_common(unsigned(id),x,y,direction,visible!=0);return 0;
}
SQInteger replay_effect_select(HSQUIRRELVM v){
    SQInteger id,character,motion,take;sq_getinteger(v,2,&id);sq_getinteger(v,3,&character);sq_getinteger(v,4,&motion);sq_getinteger(v,5,&take);
    th155::native_replay_effects().select(unsigned(id),unsigned(character),unsigned(motion),unsigned(take));return 0;
}
SQInteger replay_effect_update(HSQUIRRELVM v){SQInteger id,key;sq_getinteger(v,2,&id);sq_getinteger(v,3,&key);th155::native_replay_effects().update(unsigned(id),unsigned(key));return 0;}
SQInteger replay_effect_commit(HSQUIRRELVM v){
    SQInteger id;SQFloat x,y,direction;SQBool visible;sq_getinteger(v,2,&id);sq_getfloat(v,3,&x);sq_getfloat(v,4,&y);sq_getfloat(v,5,&direction);sq_getbool(v,6,&visible);
    th155::native_replay_effects().commit(unsigned(id),x,y,direction,visible!=0);return 0;
}
#endif
SQInteger set_effect_mask(HSQUIRRELVM vm){SQInteger value;sq_getinteger(vm,2,&value);effectMask.set(std::uint32_t(value));return 0;}
SQInteger get_effect_mask(HSQUIRRELVM vm){sq_pushinteger(vm,SQInteger(effectMask.value));return 1;}
SQInteger filter_effect_mask(HSQUIRRELVM vm){SQInteger group,flags;sq_getinteger(vm,2,&group);sq_getinteger(vm,3,&flags);sq_pushinteger(vm,SQInteger(refreshMask.flags(std::uint32_t(group),std::uint32_t(flags))));return 1;}

SQInteger configure_effect_random(HSQUIRRELVM vm) {
    SQInteger seed,count;
    if (SQ_FAILED(sq_getinteger(vm,2,&seed)) || SQ_FAILED(sq_getinteger(vm,3,&count))) return SQ_ERROR;
    if (count<1 || count>255) return sq_throwerror(vm,"effect random pool size must be 1..255");
    effectRandom.configure(uint32_t(seed),unsigned(count));
    return 0;
}

SQInteger next_effect_random(HSQUIRRELVM vm) {
    if (!effectRandom.configured()) return sq_throwerror(vm,"effect random pool is not configured");
    sq_pushinteger(vm,SQInteger(effectRandom.next16()));
    return 1;
}

SQInteger raw_effect_random(HSQUIRRELVM vm) {
    if (!effectRandom.configured()) return sq_throwerror(vm,"effect random pool is not configured");
    uint64_t value=effectRandom.nextRaw();
    sq_newarray(vm,0);
    sq_pushinteger(vm,SQInteger(uint32_t(value)));
    sq_arrayappend(vm,-2);
    sq_pushinteger(vm,SQInteger(uint32_t(value>>32)));
    sq_arrayappend(vm,-2);
    return 1;
}

SQInteger integer_effect_random(HSQUIRRELVM vm) {
    SQInteger low,high;
    if (SQ_FAILED(sq_getinteger(vm,2,&low)) || SQ_FAILED(sq_getinteger(vm,3,&high))) return SQ_ERROR;
    if (!effectRandom.configured()) return sq_throwerror(vm,"effect random pool is not configured");
    if (high<low) return sq_throwerror(vm,"effect random range is reversed");
    sq_pushinteger(vm,effectRandom.integer(int(low),int(high)));
    return 1;
}

SQInteger float_effect_random(HSQUIRRELVM vm) {
    SQFloat low,high;
    if (SQ_FAILED(sq_getfloat(vm,2,&low)) || SQ_FAILED(sq_getfloat(vm,3,&high))) return SQ_ERROR;
    if (!effectRandom.configured()) return sq_throwerror(vm,"effect random pool is not configured");
    sq_pushfloat(vm,effectRandom.uniform(low,high));
    return 1;
}

void effect_random_method(HSQUIRRELVM vm,const char* name,SQFUNCTION method,SQInteger count,const char* types) {
    sq_pushstring(vm,name,-1);
    sq_newclosure(vm,method,0);
    sq_setparamscheck(vm,count,types);
    sq_setnativeclosurename(vm,-1,name);
    sq_newslot(vm,-3,SQFalse);
}

void register_effect_random(HSQUIRRELVM vm) {
    sq_pushstring(vm,"EffectRandom",-1);
    sq_newtable(vm);
    effect_random_method(vm,"Configure",configure_effect_random,3,".ii");
    effect_random_method(vm,"Next16",next_effect_random,1,".");
    effect_random_method(vm,"Raw",raw_effect_random,1,".");
    effect_random_method(vm,"Integer",integer_effect_random,3,".ii");
    effect_random_method(vm,"Float",float_effect_random,3,".nn");
    sq_newslot(vm,-3,SQFalse);
}

void contact_box(HSQUIRRELVM vm,SQInteger array,SQInteger index,float* values) {
    sq_pushinteger(vm,index);sq_get(vm,array);
    for(int k=0;k<4;++k){sq_pushinteger(vm,k);sq_get(vm,-2);sq_getfloat(vm,-1,values+k);sq_pop(vm,1);}
    values[4]=0;
    if(sq_getsize(vm,-1)>4){sq_pushinteger(vm,4);sq_get(vm,-2);sq_getfloat(vm,-1,values+4);sq_pop(vm,1);}
    sq_pop(vm,1);
}

SQInteger collision_contact(HSQUIRRELVM vm) {
    float x,y,dir,bx,by,bdir,sx,sy;
    sq_getfloat(vm,3,&x);sq_getfloat(vm,4,&y);sq_getfloat(vm,5,&dir);
    sq_getfloat(vm,7,&bx);sq_getfloat(vm,8,&by);sq_getfloat(vm,9,&bdir);
    sq_getfloat(vm,10,&sx);sq_getfloat(vm,11,&sy);
    float cosine=1.0f,sine=0.0f;
    const bool rotated=sq_gettop(vm)==12;
    if(rotated){float angle;sq_getfloat(vm,12,&angle);cosine=float(cos(double(angle)));sine=float(sin(double(angle)));}
    float sumX=0,sumY=0,sumZ=0;unsigned count=0;
    for(SQInteger i=0;i<sq_getsize(vm,2);++i) {
        float a[5];contact_box(vm,2,i,a);
        float aw=a[0]*sx,ah=a[1]*sy,ax=x+dir*a[2]*sx,ay=y+a[3]*sy;
        if(rotated){float lx=a[2]*sx,ly=a[3]*sy;ax=x+dir*(lx*cosine-ly*sine);ay=y+(lx*sine+ly*cosine);}
        for(SQInteger j=0;j<sq_getsize(vm,6);++j) {
            float b[5];contact_box(vm,6,j,b);
            float hx=bx+bdir*b[2],hy=by+b[3];
            // The world's contact query first overlaps the shape AABBs.
            // Its callback distance<=1 gate does not expand that query box.
            float boxWidth=a[4]?aw:rotated?fabsf(cosine)*aw+fabsf(sine)*ah:aw;
            float boxHeight=a[4]?aw:rotated?fabsf(sine)*aw+fabsf(cosine)*ah:ah;
            if(fabsf(ax-hx)>=boxWidth+b[0] || fabsf(ay-hy)>=boxHeight+(b[4]?b[0]:b[1]))continue;
            btVector3 point;
            if(contact_point(aw,ah,ax,ay,dir,b[0],b[1],hx,hy,bdir,point,cosine,sine,int(a[4]),int(b[4]))) {
                sumX+=point.x();sumY+=point.y();sumZ+=point.z();++count;
            }
        }
    }
    if(!count){sq_pushnull(vm);return 1;}
    // Retail 49bb34..49bb53 sums all accepted witnesses and multiplies by 1/N.
    float reciprocal=1.0f/count;
    sq_newtable(vm);
    sq_pushstring(vm,"x",-1);sq_pushfloat(vm,sumX*reciprocal);sq_newslot(vm,-3,SQFalse);
    sq_pushstring(vm,"y",-1);sq_pushfloat(vm,sumY*reciprocal);sq_newslot(vm,-3,SQFalse);
    sq_pushstring(vm,"z",-1);sq_pushfloat(vm,sumZ*reciprocal);sq_newslot(vm,-3,SQFalse);
    return 1;
}

SQInteger evaluate_effect_curve(HSQUIRRELVM vm) {
    SQInteger kind,parameter;
    SQFloat duration,time,low,high;
    if (SQ_FAILED(sq_getinteger(vm,2,&kind)) || SQ_FAILED(sq_getinteger(vm,3,&parameter)) ||
        SQ_FAILED(sq_getfloat(vm,4,&duration)) || SQ_FAILED(sq_getfloat(vm,5,&time)) ||
        SQ_FAILED(sq_getfloat(vm,6,&low)) || SQ_FAILED(sq_getfloat(vm,7,&high))) return SQ_ERROR;
    if (!EffectCurve::supported(unsigned(kind)) || parameter<0 || parameter>255)
        return sq_throwerror(vm,"unsupported effect curve");
    sq_pushfloat(vm,EffectCurve::evaluate(unsigned(kind),unsigned(parameter),duration,time,low,high));
    return 1;
}

SQInteger sample_effect_curve(HSQUIRRELVM vm) {
    SQInteger kind,parameter;
    SQFloat duration,time,start,end,middle;
    if (SQ_FAILED(sq_getinteger(vm,2,&kind)) || SQ_FAILED(sq_getinteger(vm,3,&parameter)) ||
        SQ_FAILED(sq_getfloat(vm,4,&duration)) || SQ_FAILED(sq_getfloat(vm,5,&time)) ||
        SQ_FAILED(sq_getfloat(vm,6,&start)) || SQ_FAILED(sq_getfloat(vm,7,&end)) ||
        SQ_FAILED(sq_getfloat(vm,8,&middle))) return SQ_ERROR;
    if (!EffectCurve::supported(unsigned(kind)) || parameter<0 || parameter>255)
        return sq_throwerror(vm,"unsupported effect curve");
    sq_pushfloat(vm,EffectCurve::threePoint(unsigned(kind),unsigned(parameter),duration,time,start,end,middle));
    return 1;
}

char effectCurveClockTag;
SQInteger release_effect_clock(SQUserPointer memory,SQInteger) {
    static_cast<EffectCurve::Clock*>(memory)->~Clock();
    return 0;
}

SQInteger create_effect_clock(HSQUIRRELVM vm) {
    SQInteger mode,kind,parameter;
    SQFloat duration,low,high;
    if (SQ_FAILED(sq_getinteger(vm,2,&mode)) || SQ_FAILED(sq_getinteger(vm,3,&kind)) ||
        SQ_FAILED(sq_getinteger(vm,4,&parameter)) || SQ_FAILED(sq_getfloat(vm,5,&duration)) ||
        SQ_FAILED(sq_getfloat(vm,6,&low)) || SQ_FAILED(sq_getfloat(vm,7,&high))) return SQ_ERROR;
    if (mode<0 || mode>3 || kind==3 || !EffectCurve::supported(unsigned(kind)) || parameter<0 || parameter>255 || duration<0)
        return sq_throwerror(vm,"unsupported effect clock");
    void* memory=sq_newuserdata(vm,sizeof(EffectCurve::Clock));
    new(memory) EffectCurve::Clock(unsigned(mode),unsigned(kind),unsigned(parameter),duration,low,high);
    sq_settypetag(vm,-1,&effectCurveClockTag);
    sq_setreleasehook(vm,-1,release_effect_clock);
    return 1;
}

SQInteger advance_effect_clock(HSQUIRRELVM vm) {
    SQUserPointer memory,tag;
    SQFloat delta;
    if (SQ_FAILED(sq_getuserdata(vm,2,&memory,&tag)) || SQ_FAILED(sq_getfloat(vm,3,&delta))) return SQ_ERROR;
    if (tag!=&effectCurveClockTag) return sq_throwerror(vm,"expected effect clock");
    sq_pushfloat(vm,static_cast<EffectCurve::Clock*>(memory)->advance(delta));
    return 1;
}

void register_effect_curve(HSQUIRRELVM vm) {
    sq_pushstring(vm,"EffectCurve",-1);
    sq_newtable(vm);
    effect_random_method(vm,"Evaluate",evaluate_effect_curve,7,".iinnnn");
    effect_random_method(vm,"ThreePoint",sample_effect_curve,8,".iinnnnn");
    effect_random_method(vm,"CreateClock",create_effect_clock,7,".iiinnn");
    effect_random_method(vm,"AdvanceClock",advance_effect_clock,3,".un");
    sq_newslot(vm,-3,SQFalse);
}

char effectPointTag;
// EFT records have their own sizes; kanzen_hyouiB interleaves point and ring records.
bool read_effect_point(FILE* file,SQInteger index,unsigned char* header,unsigned char* descriptor) {
    if(fread(header,1,36,file)!=36 || memcmp(header,"eft$",4) || index<0 || index>=header[4])return false;
    for(SQInteger record=0;record<index;++record) {
        unsigned char size[2];
        if(fread(size,1,2,file)!=2 || EffectPoint::word(size)<4 ||
           fseek(file,EffectPoint::word(size)-2,SEEK_CUR))return false;
    }
    return fread(descriptor,1,472,file)==472 && EffectPoint::supported(descriptor);
}
SQInteger release_effect_point(SQUserPointer memory,SQInteger) {
#ifdef TH155_TEST_EFFECT_TRACE
    EffectTrace::forget(memory);
#endif
    static_cast<EffectPoint*>(memory)->~EffectPoint();
    return 0;
}

SQInteger create_effect_point(HSQUIRRELVM vm) {
    SQInteger index;
    SQFloat values[6];
    if (SQ_FAILED(sq_getinteger(vm,2,&index))) return SQ_ERROR;
    for (unsigned n=0;n<6;++n) if (SQ_FAILED(sq_getfloat(vm,n+3,&values[n]))) return SQ_ERROR;
    unsigned char header[36],descriptor[472];
    FILE* file=fopen("/marisa_shotFire.eft","rb");
    if (!file) return sq_throwerror(vm,"missing muzzle EFT");
    bool ok=read_effect_point(file,index,header,descriptor);
    fclose(file);
    if (!ok || !EffectPoint::supported(descriptor)) return sq_throwerror(vm,"unsupported point emitter");
    void* memory=sq_newuserdata(vm,sizeof(EffectPoint));
    new(memory) EffectPoint(unsigned(index),descriptor,effectRandom,EffectPoint::real(header+20),
        values[0],values[1],values[2],values[3],values[4],values[5]);
    sq_settypetag(vm,-1,&effectPointTag);
    sq_setreleasehook(vm,-1,release_effect_point);
    return 1;
}

EffectPoint* get_effect_point(HSQUIRRELVM vm) {
    SQUserPointer memory,tag;
    if (SQ_FAILED(sq_getuserdata(vm,2,&memory,&tag)) || tag!=&effectPointTag) {
        sq_throwerror(vm,"expected effect point");return 0;
    }
    return static_cast<EffectPoint*>(memory);
}

SQInteger advance_effect_point(HSQUIRRELVM vm) {
    EffectPoint* point=get_effect_point(vm);
    if (!point) return SQ_ERROR;
#ifdef TH155_TEST_EFFECT_SCHEDULE
    const bool late=EffectSchedule::begin_late_advance(point);
#endif
    sq_pushbool(vm,point->advance());
#ifdef TH155_TEST_EFFECT_SCHEDULE
    if(late)EffectSchedule::end_late_operation();
#endif
    return 1;
}

SQInteger snapshot_effect_point(HSQUIRRELVM vm) {
    EffectPoint* p=get_effect_point(vm);
    if (!p) return SQ_ERROR;
    sq_newarray(vm,0);
    const SQInteger integers[3]={SQInteger(p->emitter),SQInteger(p->age),SQInteger(p->phase)};
    for (unsigned n=0;n<3;++n) {sq_pushinteger(vm,integers[n]);sq_arrayappend(vm,-2);}
    const float values[9]={p->x,p->y,p->z,p->dx,p->dy,p->dz,p->width,p->height,p->opacity};
    for (unsigned n=0;n<9;++n) {sq_pushfloat(vm,values[n]);sq_arrayappend(vm,-2);}
    sq_pushinteger(vm,SQInteger(p->color));sq_arrayappend(vm,-2);
    sq_pushfloat(vm,p->u);sq_arrayappend(vm,-2);
    sq_pushfloat(vm,p->v);sq_arrayappend(vm,-2);
    if(p->hasAxes()) {
        float axes[6];p->axes(axes);
        for(unsigned i=0;i<6;++i){sq_pushfloat(vm,axes[i]);sq_arrayappend(vm,-2);}
    }
    return 1;
}

SQInteger inspect_effect_point(HSQUIRRELVM vm) {
    EffectPoint* p=get_effect_point(vm);
    if(!p)return SQ_ERROR;
    sq_newarray(vm,0);
    const unsigned integers[]={effectRandom.cursor(),p->phase,unsigned(p->birth),unsigned(p->hold),unsigned(p->fade),unsigned(p->total)};
    for(unsigned i=0;i<6;++i){sq_pushinteger(vm,integers[i]);sq_arrayappend(vm,-2);}
    const float values[]={float(p->age),p->opacity,p->nodes[0],p->nodes[1],p->nodes[2],p->nodes[3],p->nodes[4],p->nodes[5],
        p->x,p->y,p->z,p->dx,p->dy,p->dz,p->width,p->height,p->u,p->v};
    for(unsigned i=0;i<18;++i){sq_pushfloat(vm,values[i]);sq_arrayappend(vm,-2);}
    sq_pushinteger(vm,SQInteger(p->color));sq_arrayappend(vm,-2);
    if(p->hasAxes()) {
        for(unsigned i=0;i<3;++i){sq_pushfloat(vm,p->angles[i]);sq_arrayappend(vm,-2);}
        float axes[6];p->axes(axes);
        for(unsigned i=0;i<6;++i){sq_pushfloat(vm,axes[i]);sq_arrayappend(vm,-2);}
    }
    return 1;
}

char effectEmissionTag;
SQInteger release_effect_emission(SQUserPointer memory,SQInteger) {
    static_cast<EffectEmission*>(memory)->~EffectEmission();return 0;
}
SQInteger create_effect_emission_from(HSQUIRRELVM vm,const char* path,SQInteger indexSlot=2,bool completePool=false,bool defer=false) {
    SQInteger index;if(SQ_FAILED(sq_getinteger(vm,indexSlot,&index)))return SQ_ERROR;
    unsigned char header[36],descriptor[472];
    FILE* file=fopen(path,"rb");
    if(!file)return sq_throwerror(vm,"missing emission EFT");
    bool ok=read_effect_point(file,index,header,descriptor);
    fclose(file);
    if(!ok || !EffectPoint::supported(descriptor) ||
       !descriptor[0xe2] || descriptor[0xe2]>EffectPoint::word(descriptor+0xdc) ||
       !descriptor[0xe3] || descriptor[0xe3]>descriptor[0xe4])
        return sq_throwerror(vm,"unsupported effect emission clock");
    // Each complete actor initializes its emitter texture animation and
    // every reserved point slot before the first emission (4edec9,50b350).
#ifdef TH155_TEST_EFFECT_SCHEDULE
    const unsigned late=EffectSchedule::begin_late_point_load(path,unsigned(index));
#endif
#ifdef TH155_TEST_EFFECT_TRACE
    const unsigned traceRoot=EffectTrace::new_root();
    fprintf(stderr,"RNG_ROOT %u %u %s %d\n",EffectTrace::state().frame.load(),traceRoot,path,int(index));
#endif
    if(completePool && descriptor[0x26]) {
        for(unsigned slot=0;slot<=EffectPoint::word(descriptor+0xdc);++slot) {
#ifdef TH155_TEST_EFFECT_TRACE
            EffectTrace::Scope observed(traceRoot,slot?3:6,0,slot?slot-1:0xffffffff);
#endif
            unsigned frame=0,next=0;
            EffectPoint::initializeTextureFrames(descriptor,effectRandom,frame,next);
        }
    }
    void* memory=sq_newuserdata(vm,sizeof(EffectEmission));
#ifdef TH155_TEST_EFFECT_TRACE
    EffectTrace::Scope observed(traceRoot,4);
    EffectTrace::owner(memory,traceRoot);
#endif
    new(memory)EffectEmission(unsigned(index),descriptor,EffectPoint::real(header+20),effectRandom,!defer);
#ifdef TH155_TEST_EFFECT_SCHEDULE
    if(late){EffectSchedule::register_late_emitter(memory,late);EffectSchedule::end_late_operation();}
#endif
    sq_settypetag(vm,-1,&effectEmissionTag);sq_setreleasehook(vm,-1,release_effect_emission);return 1;
}
SQInteger create_effect_emission(HSQUIRRELVM vm) {return create_effect_emission_from(vm,"/marisa_shotFire.eft",2,true);}
SQInteger create_recovery_emission(HSQUIRRELVM vm) {return create_effect_emission_from(vm,"/recover.eft");}
SQInteger create_team_change_emission(HSQUIRRELVM vm) {return create_effect_emission_from(vm,"/kanzen_hyouiB.eft");}
SQInteger create_aura_emission(HSQUIRRELVM vm) {return create_effect_emission_from(vm,"/hyoui_aura.eft");}
SQInteger create_dash_line_emission(HSQUIRRELVM vm) {return create_effect_emission_from(vm,"/dashLine.eft");}
SQInteger create_round_ko_emission(HSQUIRRELVM vm) {return create_effect_emission_from(vm,"/round_ko.eft");}
SQInteger create_named_emission(HSQUIRRELVM vm) {
    const SQChar* path;if(SQ_FAILED(sq_getstring(vm,2,&path)))return SQ_ERROR;
    SQBool completePool=SQFalse;
    if(sq_gettop(vm)==4 && SQ_FAILED(sq_getbool(vm,4,&completePool)))return SQ_ERROR;
    return create_effect_emission_from(vm,path,3,completePool!=SQFalse);
}
SQInteger emit_effect_points(HSQUIRRELVM vm) {
    SQUserPointer memory,tag;SQFloat values[6];
    if(SQ_FAILED(sq_getuserdata(vm,2,&memory,&tag)) || tag!=&effectEmissionTag)return sq_throwerror(vm,"expected effect emission clock");
    for(unsigned n=0;n<6;++n)if(SQ_FAILED(sq_getfloat(vm,n+3,&values[n])))return SQ_ERROR;
    EffectEmission* emitter=static_cast<EffectEmission*>(memory);
#ifdef TH155_TEST_EFFECT_SCHEDULE
    const bool late=EffectSchedule::begin_late_emit(emitter);
#endif
    SQInteger occupied=0;
    if(sq_gettop(vm)==9 && SQ_FAILED(sq_getinteger(vm,9,&occupied)))return SQ_ERROR;
    const unsigned capacity=EffectPoint::word(emitter->descriptor+0xdc);
    sq_newarray(vm,0);
    if(emitter->advance()) {
        // Retail 50bf20 stops at the end of the free list. Even a full
        // pool still resamples the next interval after the emission attempt.
        for(unsigned n=0;n<emitter->descriptor[0xe2] && unsigned(occupied)+n<capacity;++n) {
            void* point=sq_newuserdata(vm,sizeof(EffectPoint));
            new(point)EffectPoint(emitter->index,emitter->descriptor,effectRandom,emitter->scale,
                values[0],values[1],values[2],values[3],values[4],values[5],emitter->shapePhase);
#ifdef TH155_TEST_EFFECT_SCHEDULE
            EffectSchedule::register_late_point(point,emitter);
#endif
            if(emitter->descriptor[0xf0]==0x72 || emitter->descriptor[0xf0]==0x22)
                emitter->shapePhase=emitter->shapePhase+EffectPoint::real(emitter->descriptor+0x108);
            sq_settypetag(vm,-1,&effectPointTag);sq_setreleasehook(vm,-1,release_effect_point);
            sq_arrayappend(vm,-2);
        }
        emitter->finish();
    }
#ifdef TH155_TEST_EFFECT_SCHEDULE
    if(late)EffectSchedule::end_late_operation();
#endif
    return 1;
}
SQInteger prepare_named_emission(HSQUIRRELVM vm) {
    const SQChar* path;if(SQ_FAILED(sq_getstring(vm,2,&path)))return SQ_ERROR;
    return create_effect_emission_from(vm,path,3,true,true);
}
SQInteger start_effect_emission(HSQUIRRELVM vm) {
    SQUserPointer memory,tag;
    if(SQ_FAILED(sq_getuserdata(vm,2,&memory,&tag)) || tag!=&effectEmissionTag)return sq_throwerror(vm,"expected prepared effect emitter");
#ifdef TH155_TEST_EFFECT_TRACE
    EffectTrace::Scope observed(EffectTrace::root(memory),4);
#endif
    static_cast<EffectEmission*>(memory)->initialize();return 0;
}
SQInteger effect_emitter_alive(HSQUIRRELVM vm) {
    SQUserPointer memory,tag;
    if(SQ_FAILED(sq_getuserdata(vm,2,&memory,&tag)) || tag!=&effectEmissionTag)return sq_throwerror(vm,"expected effect emission clock");
    sq_pushbool(vm,static_cast<EffectEmission*>(memory)->alive()?SQTrue:SQFalse);return 1;
}

struct EffectEmissionJob {
    EffectEmission* emitter;float values[6];bool emitting;
    std::vector<void*> points;
    void run() {
        if(!emitting)return;
        for(void* memory:points) {
#ifdef TH155_TEST_EFFECT_TRACE
            EffectTrace::Scope observed(EffectTrace::root(emitter),1,unsigned(memory),0xffffffff,0,255);
#endif
            new(memory)EffectPoint(emitter->index,emitter->descriptor,effectRandom,emitter->scale,
                values[0],values[1],values[2],values[3],values[4],values[5],emitter->shapePhase);
            if(emitter->descriptor[0xf0]==0x72 || emitter->descriptor[0xf0]==0x22)
                emitter->shapePhase+=EffectPoint::real(emitter->descriptor+0x108);
        }
#ifdef TH155_TEST_EFFECT_TRACE
        EffectTrace::Scope observed(EffectTrace::root(emitter),5);
#endif
        emitter->finish();
    }
};
SQInteger emit_effect_batch(HSQUIRRELVM vm) {
    const SQInteger count=sq_getsize(vm,2);std::vector<EffectEmissionJob> jobs(count);
    SQBool parallel=SQTrue;if(sq_gettop(vm)==3)sq_getbool(vm,3,&parallel);
    sq_newarray(vm,0);const SQInteger output=sq_gettop(vm);
    // Allocate and retain every Squirrel userdata on the calling thread. The
    // dispatched callbacks only construct plain C++ particle state in it.
    for(SQInteger i=0;i<count;++i) {
        sq_pushinteger(vm,i);sq_get(vm,2);SQInteger row=sq_gettop(vm);
        sq_pushinteger(vm,0);sq_get(vm,row);SQUserPointer memory,tag;
        if(SQ_FAILED(sq_getuserdata(vm,-1,&memory,&tag)) || tag!=&effectEmissionTag)return sq_throwerror(vm,"expected batch effect emitter");
        sq_pop(vm,1);auto& job=jobs[i];job.emitter=static_cast<EffectEmission*>(memory);
        for(unsigned k=0;k<6;++k){sq_pushinteger(vm,k+1);sq_get(vm,row);sq_getfloat(vm,-1,job.values+k);sq_pop(vm,1);}
        sq_pushinteger(vm,7);sq_get(vm,row);SQInteger occupied;sq_getinteger(vm,-1,&occupied);sq_pop(vm,1);
        job.emitting=job.emitter->advance();sq_newarray(vm,0);
        if(job.emitting) {
            const unsigned capacity=EffectPoint::word(job.emitter->descriptor+0xdc);
            for(unsigned n=0;n<job.emitter->descriptor[0xe2] && unsigned(occupied)+n<capacity;++n) {
#ifdef TH155_TEST_EFFECT_TRACE
                void* observedPoint=sq_newuserdata(vm,sizeof(EffectPoint));
                EffectTrace::owner(observedPoint,EffectTrace::root(job.emitter));
                job.points.push_back(observedPoint);
#else
                job.points.push_back(sq_newuserdata(vm,sizeof(EffectPoint)));
#endif
                sq_settypetag(vm,-1,&effectPointTag);sq_setreleasehook(vm,-1,release_effect_point);sq_arrayappend(vm,-2);
            }
        }
        sq_arrayappend(vm,output);sq_pop(vm,1);
    }
    effectJobs.run(unsigned(count),[](void* p,unsigned i){static_cast<EffectEmissionJob*>(p)[i].run();},jobs.data(),parallel!=0);
    return 1;
}
SQInteger advance_effect_batch(HSQUIRRELVM vm) {
    SQBool parallel=SQTrue;if(sq_gettop(vm)==3)sq_getbool(vm,3,&parallel);
    const SQInteger count=sq_getsize(vm,2);std::vector<EffectPoint*> points(count);std::vector<unsigned char> alive(count);
    for(SQInteger i=0;i<count;++i) {
        sq_pushinteger(vm,i);sq_get(vm,2);SQUserPointer memory,tag;
        if(SQ_FAILED(sq_getuserdata(vm,-1,&memory,&tag)) || tag!=&effectPointTag)return sq_throwerror(vm,"expected batch effect point");
        points[i]=static_cast<EffectPoint*>(memory);sq_pop(vm,1);
    }
    struct Batch {std::vector<EffectPoint*>& points;std::vector<unsigned char>& alive;} batch={points,alive};
    effectJobs.run(unsigned(count),[](void* p,unsigned i){auto& b=*static_cast<Batch*>(p);
#ifdef TH155_TEST_EFFECT_TRACE
        float age=float(b.points[i]->age);unsigned ageBits;memcpy(&ageBits,&age,4);
        EffectTrace::Scope observed(EffectTrace::root(b.points[i]),2,unsigned(b.points[i]),0xffffffff,ageBits,b.points[i]->phase);
#endif
        b.alive[i]=b.points[i]->advance()?1:0;},&batch,parallel!=0);
    for(SQInteger i=count;i>0;--i)if(!alive[i-1])sq_arrayremove(vm,2,i-1);
    return 0;
}

void register_effect_point(HSQUIRRELVM vm) {
    sq_pushstring(vm,"EffectPoint",-1);
    sq_newtable(vm);
    effect_random_method(vm,"Create",create_effect_point,8,".innnnnn");
    effect_random_method(vm,"Advance",advance_effect_point,2,".u");
    effect_random_method(vm,"Snapshot",snapshot_effect_point,2,".u");
    effect_random_method(vm,"Inspect",inspect_effect_point,2,".u");
    effect_random_method(vm,"CreateEmitter",create_effect_emission,2,".i");
    effect_random_method(vm,"CreateRecoveryEmitter",create_recovery_emission,2,".i");
    effect_random_method(vm,"CreateTeamChangeEmitter",create_team_change_emission,2,".i");
    effect_random_method(vm,"CreateAuraEmitter",create_aura_emission,2,".i");
    effect_random_method(vm,"CreateDashLineEmitter",create_dash_line_emission,2,".i");
    effect_random_method(vm,"CreateRoundKOEmitter",create_round_ko_emission,2,".i");
    effect_random_method(vm,"CreateEmitterFrom",create_named_emission,-3,".sib");
    effect_random_method(vm,"PrepareEmitterFrom",prepare_named_emission,3,".si");
    effect_random_method(vm,"StartEmitter",start_effect_emission,2,".u");
    effect_random_method(vm,"Emit",emit_effect_points,-8,".unnnnnni");
    effect_random_method(vm,"EmitBatch",emit_effect_batch,-2,".ab");
    effect_random_method(vm,"AdvanceBatch",advance_effect_batch,-2,".ab");
    effect_random_method(vm,"EmitterAlive",effect_emitter_alive,2,".u");
    sq_newslot(vm,-3,SQFalse);
}

char effectRingTag;
SQInteger release_effect_ring(SQUserPointer memory,SQInteger) {
    static_cast<EffectRing*>(memory)->~EffectRing();return 0;
}
SQInteger create_untextured_ring_from(HSQUIRRELVM vm,const char* path,unsigned index) {
    unsigned char header[36],descriptor[472];FILE* file=fopen(path,"rb");
    if(!file)return sq_throwerror(vm,"missing untextured ring EFT");
    bool ok=fread(header,1,sizeof(header),file)==sizeof(header) && !memcmp(header,"eft$",4) && index<header[4];
    for(unsigned i=0;ok && i<=index;++i) {
        ok=fread(descriptor,1,4,file)==4;
        const unsigned size=ok?EffectPoint::word(descriptor):0;
        ok=ok && size>=4 && size<=sizeof(descriptor) && fread(descriptor+4,1,size-4,file)==size-4;
    }
    fclose(file);
    if(!ok || header[5] || !EffectRing::untexturedMeshSupported(descriptor))return sq_throwerror(vm,"unsupported untextured ring");
    void* memory=sq_newuserdata(vm,sizeof(EffectRing));new(memory)EffectRing(descriptor,EffectPoint::real(header+20));
    sq_settypetag(vm,-1,&effectRingTag);sq_setreleasehook(vm,-1,release_effect_ring);return 1;
}
SQInteger create_effect_ring(HSQUIRRELVM vm) {
    // kanzen_hyouiB contains three 1d8-byte point records before its 184-byte ring.
    unsigned char descriptor[388];
    FILE* file=fopen("/kanzen_hyouiB.eft","rb");
    if(!file)return sq_throwerror(vm,"missing team change EFT");
    bool ok=fseek(file,36+3*472,SEEK_SET)==0 && fread(descriptor,1,sizeof(descriptor),file)==sizeof(descriptor);
    fclose(file);
    if(!ok || !EffectRing::supported(descriptor))return sq_throwerror(vm,"unsupported team change ring");
    void* memory=sq_newuserdata(vm,sizeof(EffectRing));new(memory)EffectRing(descriptor);
    sq_settypetag(vm,-1,&effectRingTag);sq_setreleasehook(vm,-1,release_effect_ring);return 1;
}
SQInteger create_dash_ring(HSQUIRRELVM vm) {
    unsigned char descriptor[388];FILE* file=fopen("/dashFront.eft","rb");
    if(!file)return sq_throwerror(vm,"missing dash ring EFT");
    bool ok=fseek(file,36,SEEK_SET)==0 && fread(descriptor,1,sizeof(descriptor),file)==sizeof(descriptor);
    fclose(file);
    if(!ok || !EffectRing::dashMeshSupported(descriptor))return sq_throwerror(vm,"unsupported dash ring");
    void* memory=sq_newuserdata(vm,sizeof(EffectRing));new(memory)EffectRing(descriptor);
    sq_settypetag(vm,-1,&effectRingTag);sq_setreleasehook(vm,-1,release_effect_ring);return 1;
}
SQInteger create_round_fight_ring(HSQUIRRELVM vm) {
    return create_untextured_ring_from(vm,"/round_fight.eft",6);
}
SQInteger create_team_break_ring(HSQUIRRELVM vm) {
    return create_untextured_ring_from(vm,"/kanzen_hyoui.eft",3);
}
SQInteger create_ring_from(HSQUIRRELVM vm) {
    const SQChar* path;SQInteger index;
    if(SQ_FAILED(sq_getstring(vm,2,&path)) || SQ_FAILED(sq_getinteger(vm,3,&index)))return SQ_ERROR;
    return create_untextured_ring_from(vm,path,unsigned(index));
}
EffectRing* get_effect_ring(HSQUIRRELVM vm) {
    SQUserPointer memory,tag;
    if(SQ_FAILED(sq_getuserdata(vm,2,&memory,&tag)) || tag!=&effectRingTag) {
        sq_throwerror(vm,"expected effect ring");return 0;
    }
    return static_cast<EffectRing*>(memory);
}
SQInteger advance_effect_ring(HSQUIRRELVM vm) {
    EffectRing* ring=get_effect_ring(vm);if(!ring)return SQ_ERROR;
    sq_pushbool(vm,ring->advance());return 1;
}
SQInteger snapshot_effect_ring(HSQUIRRELVM vm) {
    EffectRing* ring=get_effect_ring(vm);if(!ring)return SQ_ERROR;
    sq_newarray(vm,0);
    sq_pushinteger(vm,ring->age);sq_arrayappend(vm,-2);
    sq_pushinteger(vm,ring->phase);sq_arrayappend(vm,-2);
    const float values[]={ring->opacity,ring->inner,ring->outer,ring->middle};
    for(unsigned i=0;i<4;++i){sq_pushfloat(vm,values[i]);sq_arrayappend(vm,-2);}
    for(unsigned i=0;i<3;++i){sq_pushinteger(vm,SQInteger(ring->colors[i]));sq_arrayappend(vm,-2);}
    return 1;
}
SQInteger snapshot_dash_ring(HSQUIRRELVM vm) {
    EffectRing* ring=get_effect_ring(vm);if(!ring)return SQ_ERROR;
    sq_newarray(vm,0);
    const unsigned integers[]={ring->age,ring->phase};
    for(unsigned i=0;i<2;++i){sq_pushinteger(vm,integers[i]);sq_arrayappend(vm,-2);}
    sq_pushfloat(vm,ring->opacity);sq_arrayappend(vm,-2);
    sq_pushinteger(vm,ring->segments);sq_arrayappend(vm,-2);
    const float uv[]={ring->uOffset,ring->vOffset,ring->uvWidth,ring->uvHeight};
    for(unsigned i=0;i<4;++i){sq_pushfloat(vm,uv[i]);sq_arrayappend(vm,-2);}
    for(unsigned i=0;i<9;++i){sq_pushfloat(vm,ring->geometry[i]);sq_arrayappend(vm,-2);}
    for(unsigned i=0;i<3;++i){sq_pushinteger(vm,SQInteger(ring->colors[i]));sq_arrayappend(vm,-2);}
    return 1;
}
SQInteger matrix_dash_ring(HSQUIRRELVM vm) {
    EffectRing* ring=get_effect_ring(vm);if(!ring)return SQ_ERROR;
    SQFloat x,y,d;
    if(SQ_FAILED(sq_getfloat(vm,3,&x)) || SQ_FAILED(sq_getfloat(vm,4,&y)) || SQ_FAILED(sq_getfloat(vm,5,&d)))return SQ_ERROR;
    float matrix[16];ring->dashMatrix(x,y,d,matrix);sq_newarray(vm,0);
    for(unsigned i=0;i<16;++i){sq_pushfloat(vm,matrix[i]);sq_arrayappend(vm,-2);}return 1;
}
SQInteger vertices_effect_ring(HSQUIRRELVM vm) {
    EffectRing* ring=get_effect_ring(vm);if(!ring)return SQ_ERROR;
    SQInteger segment;if(SQ_FAILED(sq_getinteger(vm,3,&segment)))return SQ_ERROR;
    if(segment<0 || segment>SQInteger(ring->segments))return sq_throwerror(vm,"ring segment out of range");
    float vertices[15];ring->vertices(unsigned(segment),vertices);sq_newarray(vm,0);
    for(unsigned i=0;i<15;++i) {
        uint32_t value;memcpy(&value,vertices+i,4);sq_pushinteger(vm,SQInteger(value));sq_arrayappend(vm,-2);
    }
    return 1;
}
SQInteger matrix_effect_ring(HSQUIRRELVM vm) {
    SQFloat x,y;
    if(SQ_FAILED(sq_getfloat(vm,2,&x)) || SQ_FAILED(sq_getfloat(vm,3,&y)))return SQ_ERROR;
    float matrix[16];EffectRing::localMatrix(x,y,matrix);sq_newarray(vm,0);
    for(unsigned i=0;i<16;++i){sq_pushfloat(vm,matrix[i]);sq_arrayappend(vm,-2);}return 1;
}
void register_effect_ring(HSQUIRRELVM vm) {
    sq_pushstring(vm,"EffectRing",-1);sq_newtable(vm);
    effect_random_method(vm,"Create",create_effect_ring,1,".");
    effect_random_method(vm,"CreateDashFront",create_dash_ring,1,".");
    effect_random_method(vm,"CreateRoundFight",create_round_fight_ring,1,".");
    effect_random_method(vm,"CreateTeamBreak",create_team_break_ring,1,".");
    effect_random_method(vm,"CreateFrom",create_ring_from,3,".si");
    effect_random_method(vm,"DashSnapshot",snapshot_dash_ring,2,".u");
    effect_random_method(vm,"DashMatrix",matrix_dash_ring,5,".unnn");
    effect_random_method(vm,"Advance",advance_effect_ring,2,".u");
    effect_random_method(vm,"Snapshot",snapshot_effect_ring,2,".u");
    effect_random_method(vm,"Vertices",vertices_effect_ring,3,".ui");
    effect_random_method(vm,"Matrix",matrix_effect_ring,3,".nn");
    sq_newslot(vm,-3,SQFalse);
}

void diagnostic(HSQUIRRELVM, const SQChar* fmt, ...) {
    va_list args;
    va_start(args, fmt);
    std::vfprintf(stderr, fmt, args);
    va_end(args);
}
}

char effectHitTag;
static const char* hitResourceNames[]={"hit_spark_low.eft","hit_spark_mid.eft","hit_spark_high.eft","hit_spark_upper.eft","hit_spark_front.eft","hit_spark_under.eft","graze_petal.eft"};
std::vector<unsigned char> hitResourceBytes[7];
const std::vector<unsigned char>& hit_resource(unsigned id) {
    auto& bytes=hitResourceBytes[id];if(!bytes.empty())return bytes;
    const std::string path=std::string("/")+hitResourceNames[id];FILE* file=fopen(path.c_str(),"rb");
    if(!file)throw std::runtime_error("missing direct hit EFT");
    std::fseek(file,0,SEEK_END);const long size=std::ftell(file);std::rewind(file);
    if(size<36){std::fclose(file);throw std::runtime_error("Invalid direct hit EFT resource");}
    bytes.resize(size_t(size));const bool ok=std::fread(bytes.data(),1,bytes.size(),file)==bytes.size();std::fclose(file);
    if(!ok || std::memcmp(bytes.data(),"eft$",4)){bytes.clear();throw std::runtime_error("Invalid direct hit EFT resource");}
    return bytes;
}
SQInteger load_hit_effect(HSQUIRRELVM v) {
    try{const SQChar* path;SQInteger id;sq_getstring(v,2,&path);sq_getinteger(v,3,&id);
        if(id<1000 || id>1006 || std::strcmp(path,hitResourceNames[id-1000]))throw std::runtime_error("Unprepared direct EFT load request");
        hit_resource(unsigned(id-1000));sq_pushbool(v,SQTrue);return 1;
    }catch(const std::exception& e){return sq_throwerror(v,e.what());}
}
SQInteger release_hit_effect(SQUserPointer memory,SQInteger) {static_cast<EffectHit*>(memory)->~EffectHit();return 0;}
EffectHit* get_hit_effect(HSQUIRRELVM vm) {
    SQUserPointer memory,tag;
    if(SQ_FAILED(sq_getuserdata(vm,2,&memory,&tag)) || tag!=&effectHitTag){sq_throwerror(vm,"expected hit effect");return 0;}
    return static_cast<EffectHit*>(memory);
}
template<bool defer> SQInteger create_hit_effect(HSQUIRRELVM vm) {
    SQInteger id;SQFloat x,y,z;
    if(SQ_FAILED(sq_getinteger(vm,2,&id)) || SQ_FAILED(sq_getfloat(vm,3,&x)) ||
       SQ_FAILED(sq_getfloat(vm,4,&y)) || SQ_FAILED(sq_getfloat(vm,5,&z)))return SQ_ERROR;
    if(id<1000 || id>1006)return sq_throwerror(vm,"unsupported direct hit effect");
    const std::vector<unsigned char>* resource;
    try{resource=&hit_resource(unsigned(id-1000));}catch(const std::exception& e){return sq_throwerror(vm,e.what());}
    void* memory=sq_newuserdata(vm,sizeof(EffectHit));EffectHit* p=new(memory)EffectHit(unsigned(id-1000),x,y,z);
    sq_settypetag(vm,-1,&effectHitTag);sq_setreleasehook(vm,-1,release_hit_effect);
#ifdef TH155_TEST_EFFECT_SCHEDULE
    const bool paired=EffectSchedule::begin_hit_load(p,p->id,x,y,z);
#endif
#ifndef __EMSCRIPTEN__
    if(defer)p->embeddedBefore=th155::native_embedded_world().serial;
#endif
    bool ok=p->load(*resource,effectRandom,defer);
#ifdef TH155_TEST_EFFECT_SCHEDULE
    if(paired)EffectSchedule::end_hit_operation();
#endif
    if(!ok)return sq_throwerror(vm,"unsupported direct hit EFT descriptor");
    return 1;
}
SQInteger prepare_hit_effect(HSQUIRRELVM vm) {
    auto p=get_hit_effect(vm);if(!p)return SQ_ERROR;
    if(!p->initialized){
#ifndef __EMSCRIPTEN__
        run_embedded_phase<&th155::NativeEmbeddedRoot::prepare>(p->embeddedBefore);
#endif
        p->initialize();
    }
    return 0;
}
SQInteger advance_hit_effect(HSQUIRRELVM vm) {
    EffectHit* p=get_hit_effect(vm);if(!p)return SQ_ERROR;
#ifdef TH155_TEST_EFFECT_SCHEDULE
    if(EffectSchedule::controlled_hit(p)){
        bool live=false;
        for(auto& emitter:p->emitters){
            EffectSchedule::begin_hit_operation(p,emitter.clock.index+1,2);emitter.emit(p->x,p->y,p->z);EffectSchedule::end_hit_operation();
            EffectSchedule::begin_hit_operation(p,0,3);if(emitter.update_particles())live=true;EffectSchedule::end_hit_operation();
        }
        sq_pushbool(vm,live);return 1;
    }
#endif
    sq_pushbool(vm,p->advance());return 1;
}
SQInteger emit_hit_effect(HSQUIRRELVM vm) {auto p=get_hit_effect(vm);if(!p)return SQ_ERROR;
#ifdef TH155_TEST_EFFECT_SCHEDULE
    if(EffectSchedule::controlled_hit(p)){
        for(auto& emitter:p->emitters){EffectSchedule::begin_hit_operation(p,emitter.clock.index+1,2);emitter.emit(p->x,p->y,p->z);EffectSchedule::end_hit_operation();}
        return 0;
    }
#endif
#ifndef __EMSCRIPTEN__
    if(p->embeddedBefore)run_embedded_phase<&th155::NativeEmbeddedRoot::emit>(p->embeddedBefore);
#endif
    p->emit();return 0;
}
SQInteger update_hit_particles(HSQUIRRELVM vm) {auto p=get_hit_effect(vm);if(!p)return SQ_ERROR;
#ifdef TH155_TEST_EFFECT_SCHEDULE
    const bool paired=EffectSchedule::begin_hit_operation(p,0,3);
#endif
#ifndef __EMSCRIPTEN__
    if(p->embeddedBefore)run_embedded_phase<&th155::NativeEmbeddedRoot::update>(p->embeddedBefore);
#endif
    const bool live=p->update_particles();
#ifdef TH155_TEST_EFFECT_SCHEDULE
    if(paired)EffectSchedule::end_hit_operation();
#endif
    sq_pushbool(vm,live);return 1;
}
SQInteger snapshot_hit_effect(HSQUIRRELVM vm) {
    EffectHit* root=get_hit_effect(vm);if(!root)return SQ_ERROR;
    char buffer[512];std::string& out=root->text;out.clear();
    snprintf(buffer,sizeof(buffer),"[%u,[%.9g,%.9g,%.9g],[",root->id,root->x,root->y,root->z);out+=buffer;bool batch=false;
    for(unsigned i=0;i<root->emitters.size();++i) {
        EffectHit::Emitter& e=root->emitters[i];
        if(e.points.empty() && e.sparks.empty() && e.rings.empty())continue;
        if(batch)out+=',';batch=true;
        snprintf(buffer,sizeof(buffer),"[%u,%u,[",e.clock.index,e.clock.descriptor[2]);out+=buffer;
        if(e.clock.descriptor[2]==1)for(unsigned n=0;n<e.points.size();++n) {
            const EffectPoint& p=e.points[n];if(n)out+=',';
            snprintf(buffer,sizeof(buffer),"[%u,%u,%u,%.9g,%.9g,%.9g,%.9g,%.9g,%.9g,%.9g,%.9g,%.9g,%u,%.9g,%.9g",
                p.emitter,p.age,p.phase,p.x,p.y,p.z,p.dx,p.dy,p.dz,p.width,p.height,p.opacity,p.color,p.u,p.v);out+=buffer;
            float axes[6];p.axes(axes);
            snprintf(buffer,sizeof(buffer),",%.9g,%.9g,%.9g,%.9g,%.9g,%.9g]",axes[0],axes[1],axes[2],axes[3],axes[4],axes[5]);out+=buffer;
        } else if(e.clock.descriptor[2]==3) {
            const EffectRing& p=e.rings[0];float matrix[16];p.matrix(root->x,root->y,root->z,matrix);
            snprintf(buffer,sizeof(buffer),"[%u,%u,%.9g,%.9g,%.9g,%.9g,%u,%u,%u",p.age,p.phase,p.opacity,p.inner,p.outer,p.middle,p.colors[0],p.colors[1],p.colors[2]);out+=buffer;
            for(unsigned n=0;n<16;++n){snprintf(buffer,sizeof(buffer),",%.9g",matrix[n]);out+=buffer;}out+=']';
        } else for(unsigned n=0;n<e.sparks.size();++n) {
            if(n)out+=',';out+='[';
            e.sparks[n].vertices(root->vertices);
            for(unsigned k=0;k<root->vertices.size();++k){snprintf(buffer,sizeof(buffer),"%s%u",k?",":"",root->vertices[k]);out+=buffer;}
            out+=']';
        }
        bool wide=e.clock.descriptor[2]==7 && fabsf(EffectPoint::real(e.clock.descriptor+0x124))+fabsf(EffectPoint::real(e.clock.descriptor+0x12c))>=0.00001f;
        snprintf(buffer,sizeof(buffer),"],%u]",wide?1:0);out+=buffer;
    }
    out+="]]";sq_pushstring(vm,out.c_str(),SQInteger(out.size()));return 1;
}
void register_hit_effect(HSQUIRRELVM vm) {
    for(auto& bytes:hitResourceBytes)bytes.clear();
    sq_pushstring(vm,"EffectHit",-1);sq_newtable(vm);
    effect_random_method(vm,"Load",load_hit_effect,3,".si");
    effect_random_method(vm,"Create",create_hit_effect<false>,5,".innn");
    effect_random_method(vm,"CreateDeferred",create_hit_effect<true>,5,".innn");
    effect_random_method(vm,"Prepare",prepare_hit_effect,2,".u");
    effect_random_method(vm,"Advance",advance_hit_effect,2,".u");
    effect_random_method(vm,"Emit",emit_hit_effect,2,".u");
    effect_random_method(vm,"UpdateParticles",update_hit_particles,2,".u");
    effect_random_method(vm,"Snapshot",snapshot_hit_effect,2,".u");
    sq_newslot(vm,-3,SQFalse);
}

char effectStunTag;
SQInteger release_stun_effect(SQUserPointer memory,SQInteger) {static_cast<EffectStun*>(memory)->~EffectStun();return 0;}
EffectStun* get_stun_effect(HSQUIRRELVM vm) {
    SQUserPointer memory,tag;
    if(SQ_FAILED(sq_getuserdata(vm,2,&memory,&tag)) || tag!=&effectStunTag){sq_throwerror(vm,"expected stun effect");return 0;}
    return static_cast<EffectStun*>(memory);
}
SQInteger create_stun_effect(HSQUIRRELVM vm) {
    unsigned char data[872];FILE* file=fopen("/stun_star.eft","rb");
    if(!file)return sq_throwerror(vm,"missing stun EFT");
    bool ok=fread(data,1,sizeof(data),file)==sizeof(data) && fgetc(file)==EOF;fclose(file);
    if(!ok || memcmp(data,"eft$",4) || data[4]!=2 || !EffectPoint::supported(data+36) || !EffectSpiral::supported(data+508))
        return sq_throwerror(vm,"unsupported stun EFT");
    void* memory=sq_newuserdata(vm,sizeof(EffectStun));new(memory)EffectStun(data,effectRandom);
    sq_settypetag(vm,-1,&effectStunTag);sq_setreleasehook(vm,-1,release_stun_effect);return 1;
}
SQInteger advance_stun_effect(HSQUIRRELVM vm) {
    EffectStun* root=get_stun_effect(vm);if(!root)return SQ_ERROR;SQFloat x,y,direction;
    if(SQ_FAILED(sq_getfloat(vm,3,&x)) || SQ_FAILED(sq_getfloat(vm,4,&y)) || SQ_FAILED(sq_getfloat(vm,5,&direction)))return SQ_ERROR;
    root->advance(x,y,direction);return 0;
}
SQInteger snapshot_stun_effect(HSQUIRRELVM vm) {
    EffectStun* root=get_stun_effect(vm);if(!root)return SQ_ERROR;
    char buffer[512];std::string& out=root->text;out="[[";
    for(unsigned n=0;n<root->points.size();++n) {
        const EffectPoint& p=root->points[n];if(n)out+=',';
        snprintf(buffer,sizeof(buffer),"[0,%u,%u,%.9g,%.9g,%.9g,%.9g,%.9g,%.9g,%.9g,%.9g,%.9g,%u,%.9g,%.9g",
            p.age,p.phase,p.x+root->x,p.y+root->y,p.z,p.dx,p.dy,p.dz,p.width,p.height,p.opacity,p.color,p.u,p.v);out+=buffer;
        float axes[6];p.axes(axes);
        snprintf(buffer,sizeof(buffer),",%.9g,%.9g,%.9g,%.9g,%.9g,%.9g]",axes[0],axes[1],axes[2],axes[3],axes[4],axes[5]);out+=buffer;
    }
    out+="],[";const float camera[3]={0,0,-1};
    for(unsigned n=0;n<root->spiral.liveSlots.size();++n) {
        const EffectSpiral& p=root->spiral.particles[root->spiral.liveSlots[n]];if(n)out+=',';out+='[';
        for(unsigned i=0;i<p.count;++i) {
            float positions[9];uint32_t tint[3];p.vertices(i,camera,positions,tint);
            for(unsigned v=0;v<3;++v) {
                for(unsigned a=0;a<3;++a) {
                    uint32_t word;memcpy(&word,positions+3*v+a,4);
                    snprintf(buffer,sizeof(buffer),"%s%u",(i || v || a)?",":"",word);out+=buffer;
                }
                snprintf(buffer,sizeof(buffer),",%u",tint[v]);out+=buffer;
            }
        }
        out+=']';
    }
    out+="]]";sq_pushstring(vm,out.c_str(),SQInteger(out.size()));return 1;
}
void register_stun_effect(HSQUIRRELVM vm) {
    sq_pushstring(vm,"EffectStun",-1);sq_newtable(vm);
    effect_random_method(vm,"Create",create_stun_effect,1,".");
    effect_random_method(vm,"Advance",advance_stun_effect,5,".unnn");
    effect_random_method(vm,"Snapshot",snapshot_stun_effect,2,".u");sq_newslot(vm,-3,SQFalse);
}

namespace {
bool state_number(SQInteger index,int& value) {
    if(sq_gettype(vm,index)==OT_BOOL) {
        SQBool boolean;if(SQ_FAILED(sq_getbool(vm,index,&boolean)))return false;
        value=boolean!=0;return true;
    }
    SQInteger integer;if(SQ_FAILED(sq_getinteger(vm,index,&integer)))return false;
    value=int(integer);return true;
}
bool state_number(SQInteger index,float& value) {
    SQFloat number;if(SQ_FAILED(sq_getfloat(vm,index,&number)))return false;
    value=number;return true;
}
bool state_member(SQInteger index,const char* key) {
    sq_pushstring(vm,key,-1);return SQ_SUCCEEDED(sq_get(vm,index));
}
bool state_item(SQInteger index,int key) {
    sq_pushinteger(vm,key);return SQ_SUCCEEDED(sq_get(vm,index));
}
template<class T> bool state_field(SQInteger index,const char* key,T& value) {
    if(!state_member(index,key))return false;
    const bool ok=state_number(-1,value);sq_pop(vm,1);return ok;
}
template<class T,class V> struct StateField {const char* name;V T::*member;};
template<class T,class V,size_t N>
bool state_fields(SQInteger index,T& output,const StateField<T,V> (&fields)[N]) {
    for(size_t i=0;i<N;++i)if(!state_field(index,fields[i].name,output.*fields[i].member))return false;
    return true;
}
#define FIELD(Type,Name) {#Name,&Type::Name}
bool state_command(SQInteger index,th155::BattleCommandState& command) {
    using T=th155::BattleCommandState;
    const StateField<T,int> fields[]={FIELD(T,reserve_count),FIELD(T,rsv_k0),FIELD(T,rsv_k1),
        FIELD(T,rsv_x),FIELD(T,rsv_y),FIELD(T,bbbCount),FIELD(T,dashFront),FIELD(T,dashBack)};
    if(!state_fields(index,command,fields))return false;
    const char* reserves[]={"reserve_count","rsv_x","rsv_y","rsv_k0","rsv_k1","rsv_k2","rsv_k3","rsv_k3_r",
        "rsv_k4","rsv_k5","rsv_k01","rsv_k12","rsv_k23","ban_slide","ban_b"};
    for(int i=0;i<15;++i)if(!state_field(index,reserves[i],command.reserves[i]))return false;
    const char* device[]={"x","y","b0","b1","b2","b3","b4","b3r"};
    if(!state_member(index,"device"))return false;
    SQInteger member=sq_gettop(vm);
    for(int i=0;i<8;++i)if(!state_field(member,device[i],command.device[i]))return false;
    sq_pop(vm,1);
    if(!state_member(index,"com"))return false;
    member=sq_gettop(vm);const char* buttons[]={"b0","b1","b2","b3","b4","b5"};
    for(int i=0;i<6;++i)if(!state_field(member,buttons[i],command.nativeButtons[i]))return false;
    sq_pop(vm,1);
    const char* names[]={"directionHistory","bbbHistory"};
    const char* cursors[]={"directionCursor","bbbCursor"};
    int* histories[]={command.directions,command.buttons};const int lengths[]={15,20};
    for(int h=0;h<2;++h) {
        int cursor;if(!state_field(index,cursors[h],cursor) || !state_member(index,names[h]))return false;
        SQInteger history=sq_gettop(vm);
        if(sq_getsize(vm,history)!=lengths[h])return false;
        for(int i=0;i<lengths[h];++i) {
            if(!state_item(history,(cursor+i)%lengths[h]) || !state_number(-1,histories[h][i]))return false;
            sq_pop(vm,1);
        }
        sq_pop(vm,1);
    }
    return true;
}
bool state_fighter(SQInteger index,th155::BattleFighterState& fighter) {
    using T=th155::BattleFighterState;
    const StateField<T,float> floats[]={FIELD(T,x),FIELD(T,y),FIELD(T,vx),FIELD(T,vy),FIELD(T,direction)};
    const StateField<T,int> ints[]={FIELD(T,who),FIELD(T,motion),FIELD(T,keyTake),FIELD(T,key),FIELD(T,raw),
        FIELD(T,hitStopTime),FIELD(T,damageStopTime),FIELD(T,graze),FIELD(T,centerStop),FIELD(T,slideCount),
        FIELD(T,disableDash),FIELD(T,hit_state),FIELD(T,graze_state),FIELD(T,catch_state),
        FIELD(T,count),FIELD(T,flagState),FIELD(T,cancelLV),FIELD(T,hitResult)};
    if(!state_fields(index,fighter,floats) || !state_fields(index,fighter,ints))return false;
    if(!state_member(index,"va"))return false;
    SQInteger child=sq_gettop(vm);
    if(!state_field(child,"x",fighter.vaX) || !state_field(child,"y",fighter.vaY))return false;
    sq_pop(vm,1);
    if(!state_member(index,"team"))return false;
    using Team=th155::BattleTeamState;
    const StateField<Team,int> team[]={FIELD(Team,life),FIELD(Team,mp),FIELD(Team,op),FIELD(Team,op_stop),
        FIELD(Team,op_stop_max),FIELD(Team,slave_ban),FIELD(Team,sp),FIELD(Team,sp_stop),
        FIELD(Team,combo_count),FIELD(Team,combo_stun),FIELD(Team,regain_life),FIELD(Team,damage_life),
        FIELD(Team,mp_stop),FIELD(Team,sp2_enable),FIELD(Team,spell_active),FIELD(Team,spell_time),FIELD(Team,spell_use_count)};
    if(!state_fields(sq_gettop(vm),fighter.team,team))return false;
    sq_pop(vm,1);
    if(!state_member(index,"command"))return false;
    if(!state_command(sq_gettop(vm),fighter.command))return false;
    sq_pop(vm,1);
    if(!state_member(index,"hitTarget"))return false;
    const SQInteger targets=sq_gettop(vm);sq_pushnull(vm);
    while(SQ_SUCCEEDED(sq_next(vm,targets))) {
        th155::BattleFighterState::HitTarget target;
        if(!state_number(-2,target.group) || !state_number(-1,target.interval))return false;
        fighter.hitTargets.push_back(target);sq_pop(vm,2);
    }
    sq_pop(vm,2);return true;
}
bool state_object(SQInteger index,th155::BattleObjectState& object) {
    if(!state_field(index,"order",object.order) || !state_member(index,"state"))return false;
    using T=th155::BattleObjectState;
    const StateField<T,int> ints[]={FIELD(T,motion),FIELD(T,keyTake),FIELD(T,key),FIELD(T,raw),FIELD(T,count)};
    const StateField<T,float> floats[]={FIELD(T,x),FIELD(T,y),FIELD(T,vx),FIELD(T,vy),
        {"direction",&T::direction},FIELD(T,sx),FIELD(T,sy),FIELD(T,rz),FIELD(T,red),FIELD(T,green),FIELD(T,blue),FIELD(T,alpha)};
    SQInteger child=sq_gettop(vm);
    if(!state_fields(child,object,ints) || !state_fields(child,object,floats))return false;
    sq_pop(vm,1);
    if(!state_member(index,"hit"))return false;
    child=sq_gettop(vm);int* fields[]={&object.hitCount,&object.hitResult,&object.hitStopTime};
    object.hitFields=0;
    for(int i=0;i<3;++i) {
        if(!state_item(child,i))return false;
        if(sq_gettype(vm,-1)!=OT_NULL) {
            if(!state_number(-1,*fields[i]))return false;
            object.hitFields|=1u<<i;
        }
        sq_pop(vm,1);
    }
    sq_pop(vm,1);return true;
}
void result_word(std::vector<unsigned char>& bytes,unsigned value) {
    for(int i=0;i<4;++i)bytes.push_back(static_cast<unsigned char>(value>>(8*i)));
}
bool result_wire(SQInteger index,std::vector<unsigned char>& bytes) {
    const SQObjectType type=sq_gettype(vm,index);result_word(bytes,unsigned(type));
    switch(type) {
    case OT_NULL:return true;
    case OT_INTEGER:{SQInteger value;if(SQ_FAILED(sq_getinteger(vm,index,&value)))return false;result_word(bytes,unsigned(value));return true;}
    case OT_FLOAT:{SQFloat value;if(SQ_FAILED(sq_getfloat(vm,index,&value)))return false;unsigned bits;memcpy(&bits,&value,4);result_word(bytes,bits);return true;}
    case OT_BOOL:{SQBool value;if(SQ_FAILED(sq_getbool(vm,index,&value)))return false;result_word(bytes,unsigned(value));return true;}
    case OT_STRING:{
        const SQChar* text;if(SQ_FAILED(sq_getstring(vm,index,&text)))return false;
        SQInteger length=sq_getsize(vm,index);result_word(bytes,unsigned(length));bytes.insert(bytes.end(),text,text+length);return true;
    }
    case OT_ARRAY:{
        const SQInteger array=index>0?index:sq_gettop(vm)+index+1,count=sq_getsize(vm,array);result_word(bytes,unsigned(count));
        for(SQInteger i=0;i<count;++i){if(!state_item(array,int(i)) || !result_wire(-1,bytes))return false;sq_pop(vm,1);}
        return true;
    }
    default:return false;
    }
}
bool copy_result_state(th155::BattleState& output) {
    sq_pushroottable(vm);
    if(!state_member(sq_gettop(vm),"talk"))return false;
    const SQInteger talk=sq_gettop(vm);
    sq_pushstring(vm,"is_active",-1);
    if(SQ_SUCCEEDED(sq_rawget(vm,talk))) {
        sq_pop(vm,1);auto& state=output.talk;state.available=true;
        if(!state_field(talk,"is_active",state.is_active) || !state_field(talk,"current_line",state.current_line) ||
           !state_field(talk,"message_flush",state.message_flush))return false;
        const char* keys[]={"sync_task","async_task","object_list"};int* counts[]={&state.sync_tasks,&state.async_tasks,&state.objects};
        for(int i=0;i<3;++i){if(!state_member(talk,keys[i]))return false;*counts[i]=int(sq_getsize(vm,-1));sq_pop(vm,1);}
        if(!state_member(talk-1,"input_talk"))return false;
        const SQInteger input=sq_gettop(vm);const char* buttons[]={"b0","b1","b2"};
        for(int i=0;i<3;++i)if(!state_field(input,buttons[i],state.input[i]))return false;
        sq_pop(vm,1);
    }
    if(!state_member(talk,"command_line") || !result_wire(-1,output.resultCommand))return false;
    sq_pop(vm,1);
    if(output.tick==862) {
        if(!state_member(talk,"win_rate"))return false;
        const SQInteger rates=sq_gettop(vm);const char* names[]={"marisa","reimu"};
        for(int i=0;i<2;++i) {
            if(!state_member(rates,names[i]))return false;
            const SQInteger array=sq_gettop(vm),count=sq_getsize(vm,array);auto& bytes=output.resultRates[i];
            result_word(bytes,unsigned(OT_ARRAY));result_word(bytes,unsigned(count));
            for(SQInteger j=0;j<count;++j) {
                if(!state_item(array,int(j)))return false;
                const SQInteger row=sq_gettop(vm);result_word(bytes,unsigned(OT_ARRAY));result_word(bytes,3);
                for(const char* key:{"target","cond","rate"}) {
                    if(!state_member(row,key) || !result_wire(-1,bytes))return false;sq_pop(vm,1);
                }
                sq_pop(vm,1);
            }
            sq_pop(vm,1);
        }
        sq_pop(vm,1);
    }
    sq_pop(vm,2);return true;
}
bool copy_battle_state(th155::BattleState& output) {
    sq_pushroottable(vm);SQInteger root=sq_gettop(vm);
    if(!state_member(root,"ReadBattleState"))return false;
    sq_pushroottable(vm);
    if(SQ_FAILED(sq_call(vm,1,SQTrue,SQTrue)))return false;
    root=sq_gettop(vm);
    if(!state_member(root,"round"))return false;
    {
        using T=th155::BattleState::Round;
        const StateField<T,int> fields[]={FIELD(T,round),FIELD(T,state),FIELD(T,count),FIELD(T,time),FIELD(T,demoCount),
            FIELD(T,slow_count),FIELD(T,time_stop_count),FIELD(T,is_time_stop),FIELD(T,enableTimeCount),
            FIELD(T,enableTimeUp),FIELD(T,enable_contact_test),FIELD(T,winner)};
        const SQInteger round=sq_gettop(vm);
        if(!state_fields(round,output.round,fields))return false;
        const char* names[]={"win","endWinDemo","endLoseDemo","skipDemo"};
        int* arrays[]={output.round.win,output.round.endWinDemo,output.round.endLoseDemo,output.round.skipDemo};
        for(int a=0;a<4;++a){
            if(!state_member(round,names[a]))return false;
            const SQInteger array=sq_gettop(vm);if(sq_getsize(vm,array)!=2)return false;
            for(int i=0;i<2;++i){if(!state_item(array,i) || !state_number(-1,arrays[a][i]))return false;sq_pop(vm,1);}
            sq_pop(vm,1);
        }
        sq_pop(vm,1);
    }
    if(!state_field(root,"tick",output.tick) || !state_member(root,"fighters"))return false;
    SQInteger array=sq_gettop(vm);
    if(sq_getsize(vm,array)!=2)return false;
    for(int i=0;i<2;++i) {
        if(!state_item(array,i) || !state_fighter(sq_gettop(vm),output.fighters[i]))return false;
        sq_pop(vm,1);
    }
    sq_pop(vm,1);
    if(!state_member(root,"objects"))return false;
    array=sq_gettop(vm);const SQInteger count=sq_getsize(vm,array);
    if(count<0)return false;
    output.objects.resize(size_t(count));
    for(SQInteger i=0;i<count;++i) {
        if(!state_item(array,int(i)) || !state_object(sq_gettop(vm),output.objects[size_t(i)]))return false;
        sq_pop(vm,1);
    }
    return copy_result_state(output);
}
#undef FIELD
}

extern "C" {
int start_battle_mode(bool replay, const int* replaySeed) {
    battleEnded=false;
    refreshMask=effectMask=th155::NativeEffectMask();
    rawInput=th155::NativeRawInput();
    inputDeviceIds[0]=inputDeviceIds[1]=-1;
    windowModePending=false;windowFullscreen=false;windowVsync=true;
    close_session();
    vm = sq_open(1024);
    sq_setprintfunc(vm, diagnostic, diagnostic);
    sq_pushroottable(vm);
    sqstd_register_bloblib(vm);
    sqstd_register_iolib(vm);
    sqstd_register_mathlib(vm);
    sqstd_register_stringlib(vm);
    sqstd_register_systemlib(vm);
    // Retail visual effects use a clock seed, independent of replay logic RNG.
    // 24 pool slots were observed in the isolated reference environment.
#ifdef __EMSCRIPTEN__
    unsigned effectSeed=unsigned(EM_ASM_INT({
        var d=new Date();return d.getFullYear()+d.getMonth()+1+d.getDay()+d.getDate()+
            d.getHours()+d.getMinutes()+d.getSeconds()+d.getMilliseconds();
    }));
#else
    SYSTEMTIME clock;
    GetLocalTime(&clock);
    unsigned effectSeed=clock.wYear+clock.wMonth+clock.wDayOfWeek+clock.wDay+
        clock.wHour+clock.wMinute+clock.wSecond+clock.wMilliseconds;
#endif
    effectRandom.configure(effectSeed,24);
#ifndef __EMSCRIPTEN__
    th155::native_embedded_world().random=&effectRandom;
#endif
    register_effect_random(vm);
    sq_pushstring(vm,"NativeEffectMaskHost",-1);sq_newtable(vm);
    effect_random_method(vm,"SetUpdateMask",set_effect_mask,2,".i");
    effect_random_method(vm,"GetUpdateMask",get_effect_mask,1,".");
    effect_random_method(vm,"UpdateFlags",filter_effect_mask,3,".ii");
    sq_newslot(vm,-3,SQFalse);
#ifndef __EMSCRIPTEN__
    sq_pushstring(vm,"NativeEmbeddedEffects",-1);sq_newtable(vm);
    NativeWorldVM::method(vm,"Prepare",NativeWorldVM::invoke<embedded_effect_prepare>,1,".");
    NativeWorldVM::method(vm,"Emit",NativeWorldVM::invoke<embedded_effect_emit>,1,".");
    NativeWorldVM::method(vm,"Update",NativeWorldVM::invoke<embedded_effect_update>,1,".");
    NativeWorldVM::method(vm,"Observe",NativeWorldVM::invoke<embedded_effect_observe>,2,".s");
    NativeWorldVM::method(vm,"Snapshot",NativeWorldVM::invoke<embedded_effect_snapshot>,1,".");
    sq_newslot(vm,-3,SQFalse);
    sq_pushstring(vm,"NativeReplayEffects",-1);sq_newtable(vm);
    NativeWorldVM::method(vm,"Reset",NativeWorldVM::invoke<replay_effect_reset>,1,".");
    NativeWorldVM::method(vm,"CreateCommon",NativeWorldVM::invoke<replay_common_create>,3,".ii");
    NativeWorldVM::method(vm,"UpdateCommon",NativeWorldVM::invoke<replay_common_update>,3,".ii");
    NativeWorldVM::method(vm,"CommitCommon",NativeWorldVM::invoke<replay_common_commit>,6,".innnb");
    NativeWorldVM::method(vm,"ReleaseCommon",NativeWorldVM::invoke<replay_common_release>,2,".i");
    NativeWorldVM::method(vm,"Select",NativeWorldVM::invoke<replay_effect_select>,5,".iiii");
    NativeWorldVM::method(vm,"Update",NativeWorldVM::invoke<replay_effect_update>,3,".ii");
    NativeWorldVM::method(vm,"Commit",NativeWorldVM::invoke<replay_effect_commit>,6,".innnb");
    sq_newslot(vm,-3,SQFalse);
#endif
    sq_pushstring(vm,"NativeWindowHost",-1);sq_newtable(vm);
    effect_random_method(vm,"SetMode",set_window_mode,3,".bb");
    effect_random_method(vm,"SetTerminateFunction",set_terminate_function,2,nullptr);
#ifndef __EMSCRIPTEN__
    effect_random_method(vm,"TimeMS",window_time_ms,1,".");
    effect_random_method(vm,"SleepMS",window_sleep_ms,2,".i");
#ifdef TH155_TEST_EFFECT_SCHEDULE
    effect_random_method(vm,"LoadEffectSchedule",load_effect_schedule,2,".s");
    effect_random_method(vm,"EffectScheduleContext",effect_schedule_context,7,".iiiiii");
    effect_random_method(vm,"FinishEffectSchedule",finish_effect_schedule,1,".");
    effect_random_method(vm,"LoadPointWindow",load_point_window,2,".s");
    effect_random_method(vm,"BeginPointOperation",begin_point_operation,5,".iiii");
    effect_random_method(vm,"EndPointOperation",end_point_operation,1,".");
    effect_random_method(vm,"FinishPointWindow",finish_point_window,1,".");
    effect_random_method(vm,"LoadHitWindow",load_hit_window,3,".si");
    effect_random_method(vm,"LoadMixedWindow",load_mixed_window,2,".s");
    effect_random_method(vm,"LoadLateWindow",load_late_window,2,".s");
    effect_random_method(vm,"SetLateWindowFrame",set_late_window_frame,2,".i");
    effect_random_method(vm,"FinishLateWindow",finish_late_window,1,".");
    effect_random_method(vm,"SetMixedWindowFrame",set_mixed_window_frame,2,".i");
    effect_random_method(vm,"FinishMixedWindow",finish_mixed_window,1,".");
    effect_random_method(vm,"SetHitWindowFrame",set_hit_window_frame,2,".i");
    effect_random_method(vm,"FinishHitWindow",finish_hit_window,1,".");
#endif
#endif
    sq_newslot(vm,-3,SQFalse);
    sq_pushstring(vm,"NativeInputHost",-1);sq_newtable(vm);
    effect_random_method(vm,"Active",input_active,1,".");
    effect_random_method(vm,"GetKeyboardState",input_key,1,".");
    effect_random_method(vm,"GetPadButtonState",input_pad,1,".");
    effect_random_method(vm,"PadCount",input_pad_count,1,".");
    effect_random_method(vm,"SystemMask",input_system_mask,2,".i");
    effect_random_method(vm,"ApplyBindings",input_set_bindings,2,".t");
    effect_random_method(vm,"AssignDevice",input_assign,3,".ii");
    sq_newslot(vm,-3,SQFalse);
    register_effect_curve(vm);
    register_effect_point(vm);
    register_effect_ring(vm);
    register_hit_effect(vm);
    register_stun_effect(vm);
    effect_random_method(vm,"CollisionContact",collision_contact,11,".annnannnnn");
    effect_random_method(vm,"CollisionContactRotated",collision_contact,12,".annnannnnnn");
    sqstd_seterrorhandlers(vm);
    sq_pushstring(vm,"NativeReplayMode",-1);sq_pushbool(vm,replay?SQTrue:SQFalse);sq_newslot(vm,-3,SQFalse);
    if(replaySeed) {
        sq_pushstring(vm,"NativeReplaySeed",-1);
        sq_pushinteger(vm,*replaySeed);
        sq_newslot(vm,-3,SQFalse);
    }
    effect_random_method(vm,"NativeEndBattle",end_battle,1,".");
    sq_pushstring(vm,"NativeCSV",-1);sq_newtable(vm);
    effect_random_method(vm,"Load",NativeCSV::load,2,".s");
    effect_random_method(vm,"LoadText",NativeCSV::load_text,2,".s");
    effect_random_method(vm,"LoadTable",NativeCSV::load_table,3,".st");
    sq_newslot(vm,-3,SQFalse);
#ifndef __EMSCRIPTEN__
    NativeFontVM::register_api(vm);
    NativeCameraVM::register_api(vm);
    NativeWorldVM::register_api(vm);
    NativeActorGroupVM::register_api(vm);
    NativeActorVM::register_api(vm);
    NativeActorProcGroupVM::register_api(vm);
    NativeActorManagerVM::register_api(vm);
    NativeSensorVM::register_api(vm);
    NativeVectorVM::register_api(vm);
    NativeStageVM::register_api(vm);
    NativeActorContactVM::register_api(vm);
    NativeAnimationSetVM::register_api(vm);
    NativeAnimationControllerVM::register_api(vm);
    NativePlayerInputVM::register_api(vm,&rawInput);
    NativeInputCommandVM::register_api(vm);
    NativeReplayVM::register_api(vm);
    NativeAudioVM::register_api(vm);
    NativeFadeVM::register_api(vm);
    NativeTextInputVM::register_api(vm);
#ifdef TH155_TEST_FUNCTION_TRACE
    NativeFunctionTrace::register_api(vm);
#endif
#ifdef TH155_TEST_SCRIPT_STATE_AUDIT
    NativeScriptStateAudit::register_api(vm);
#endif
#endif
    return SQ_SUCCEEDED(sqstd_dofile(vm, "/battle_host.nut", SQFalse, SQTrue));
}
EMSCRIPTEN_KEEPALIVE int start_battle() {return start_battle_mode(false,nullptr);}
int start_replay_battle(const int* seed) {return start_battle_mode(true,seed);}
int read_battle_ended() {return battleEnded?1:0;}
int read_battle_window_mode(int* fullscreen,int* vsync) {
    if(!windowModePending)return 0;
    *fullscreen=windowFullscreen?1:0;*vsync=windowVsync?1:0;windowModePending=false;return 1;
}
#ifndef __EMSCRIPTEN__
void take_battle_audio(th155::AudioEvents* events){NativeAudioVM::take_events(*events);}
void read_battle_actor_draws(th155::NativeActorFrame* frame){if(vm){NativeActorVM::collect_draws(vm,*frame,true);NativeAnimationControllerVM::collect(*frame);th155::native_replay_effects().collect(*frame);}else *frame=th155::NativeActorFrame();}
#endif

EMSCRIPTEN_KEEPALIVE const char* advance_battle(int left, int right, int fps) {
    if (!vm) return 0;
    // Retail filters refreshed roots before this update's script tasks
    // publish the next mask. KO still emits on the transition tick.
    refreshMask=effectMask;
#ifndef __EMSCRIPTEN__
    NativeAudioVM::advance_clock();
    th155::native_embedded_world().refresh();
#endif
    SQInteger top = sq_gettop(vm);
    sq_pushstring(vm, "AdvanceLocalBattle", -1);
    if (SQ_FAILED(sq_get(vm, -2))) { sq_settop(vm, top); return 0; }
    sq_pushroottable(vm);
    sq_pushinteger(vm, left);
    sq_pushinteger(vm, right);
    sq_pushinteger(vm, fps);
    const SQChar* text = 0;
    if (SQ_FAILED(sq_call(vm, 4, SQTrue, SQTrue)) || SQ_FAILED(sq_getstring(vm, -1, &text))) {
        sq_settop(vm, top);
        return 0;
    }
    result.assign(text);
    sq_settop(vm, top);
    return result.c_str();
}

int read_battle_state(th155::BattleState* output) {
    if(!vm || !output)return 0;
    const SQInteger top=sq_gettop(vm);th155::BattleState candidate{};
    const bool ok=copy_battle_state(candidate);sq_settop(vm,top);
    if(ok)*output=std::move(candidate);
    return ok?1:0;
}

void set_battle_input(const th155::NativeRawInput* input){
    rawInput=input?*input:th155::NativeRawInput();
#ifndef __EMSCRIPTEN__
    NativeTextInputVM::set_keys(rawInput.keys);
#endif
}
int read_battle_binding_mask(int side,int device) {
    if(device==-2)device=inputDeviceIds[side];
    if(device< -1)return 0;
    int mask=0;const int* bindings=inputBindings[device>=0?1:0][side];
    for(unsigned i=0;i<14;++i) {
        const bool down=device<0?th155::native_key_down(rawInput,bindings[i]):
            unsigned(device)<rawInput.pads.size() && th155::native_pad_down(rawInput.pads[device],bindings[i]);
        if(down)mask|=inputBits[i];
    }
    return mask;
}
void stop_battle() {
    close_session();
    result.clear();
}
}
