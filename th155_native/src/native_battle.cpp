#include <cstdio>
#include <direct.h>
#include <cstring>
#include "battle_runtime.h"
#include "native_replay_input.h"

namespace {
void print_array(const int* values,int count) {
    std::putchar('[');
    for(int i=0;i<count;++i)std::printf("%s%d",i?",":"",values[i]);
    std::putchar(']');
}
void print_hex(const std::vector<unsigned char>& bytes) {
    std::putchar('"');for(unsigned char value:bytes)std::printf("%02x",unsigned(value));std::putchar('"');
}
void print_state(const th155::BattleState& state) {
    const auto& r=state.round;
    std::printf("{\"logic_rng\":%u,\"tick\":%d,\"round\":{\"round\":%d,\"state\":%d,\"count\":%d,\"time\":%d,\"demoCount\":%d,"
        "\"slow_count\":%d,\"time_stop_count\":%d,\"is_time_stop\":%d,\"enableTimeCount\":%d,\"enableTimeUp\":%d,"
        "\"enable_contact_test\":%d,\"winner\":%d,\"win\":",read_battle_random_state(),state.tick,r.round,r.state,r.count,r.time,r.demoCount,
        r.slow_count,r.time_stop_count,r.is_time_stop,r.enableTimeCount,r.enableTimeUp,r.enable_contact_test,r.winner);
    print_array(r.win,2);std::printf(",\"endWinDemo\":");print_array(r.endWinDemo,2);
    std::printf(",\"endLoseDemo\":");print_array(r.endLoseDemo,2);std::printf(",\"skipDemo\":");print_array(r.skipDemo,2);
    std::printf("},\"fighters\":[");
    for(int i=0;i<2;++i) {
        const auto& p=state.fighters[i];const auto& c=p.command;const auto& t=p.team;
        std::printf("%s{\"primary\":[%#.9g,%#.9g,%#.9g,%#.9g,%#.9g,%d,%d,%d,%d,%d,%d,%d,%d,%d],"
            "\"timers\":[%d,%d,%d,%d],\"contact\":[%d,%d,%d],\"velocity\":[%#.9g,%#.9g],"
            "\"command\":[%d,%d,%d,%d,%d,%d],\"team\":[%d,%d,%d,%d,%d,%d,%d,%d],"
            "\"actor\":{\"count\":%d,\"flagState\":%d,\"cancelLV\":%d,\"hitResult\":%d},"
            "\"bbb\":%d,\"front\":%d,\"back\":%d,\"directions\":",i?",":"",
            p.x,p.y,p.vx,p.vy,p.direction,p.who,p.motion,p.keyTake,p.key,p.raw,t.life,t.mp,p.hitStopTime,p.damageStopTime,
            p.graze,p.centerStop,p.slideCount,p.disableDash,p.hit_state,p.graze_state,p.catch_state,p.vaX,p.vaY,
            c.reserve_count,c.rsv_k0,c.rsv_k1,c.rsv_x,c.rsv_y,p.hitResult,
            t.op,t.op_stop,t.op_stop_max,t.slave_ban,t.sp,t.sp_stop,t.combo_count,t.combo_stun,
            p.count,p.flagState,p.cancelLV,p.hitResult,c.bbbCount>=3,c.dashFront,c.dashBack);
        print_array(c.directions,15);std::printf(",\"buttons\":");print_array(c.buttons,20);
        std::printf(",\"command_reserves\":");print_array(c.reserves,15);
        std::printf(",\"device\":");print_array(c.device,8);
        std::printf(",\"native_buttons\":");print_array(c.nativeButtons,6);
        std::printf(",\"resources\":{\"regain_life\":%d,\"damage_life\":%d,\"mp_stop\":%d,\"sp2_enable\":%d,\"spell_active\":%d,\"spell_time\":%d,\"spell_use_count\":%d}",
            t.regain_life,t.damage_life,t.mp_stop,t.sp2_enable,t.spell_active,t.spell_time,t.spell_use_count);
        std::printf(",\"hit_targets\":[");
        for(size_t h=0;h<p.hitTargets.size();++h)std::printf("%s[%d,%d]",h?",":"",p.hitTargets[h].group,p.hitTargets[h].interval);
        std::printf("]}");
    }
    std::printf("],\"objects\":[");
    for(size_t i=0;i<state.objects.size();++i) {
        const auto& o=state.objects[i];
        std::printf("%s[%d,%d,%d,%d,%d,%#.9g,%#.9g,%#.9g,%#.9g,%#.9g,%#.9g,%#.9g,%#.9g,%#.9g,%#.9g,%#.9g,%#.9g,%d",
            i?",":"",o.order,o.motion,o.keyTake,o.key,o.raw,o.x,o.y,o.vx,o.vy,o.direction,o.sx,o.sy,o.rz,
            o.red,o.green,o.blue,o.alpha,o.count);
        const int hit[]={o.hitCount,o.hitResult,o.hitStopTime};
        for(int h=0;h<3;++h) {
            if(o.hitFields&(1u<<h))std::printf(",%d",hit[h]);else std::printf(",null");
        }
        std::putchar(']');
    }
    std::printf("],\"result_command\":");print_hex(state.resultCommand);
    if(!state.resultRates[0].empty()) {
        std::printf(",\"result_rates\":{\"marisa\":");print_hex(state.resultRates[0]);
        std::printf(",\"reimu\":");print_hex(state.resultRates[1]);std::putchar('}');
    }
    if(state.talk.available) {
        const auto& t=state.talk;
        std::printf(",\"talk\":{\"active\":%d,\"line\":%d,\"flush\":%d,\"sync_tasks\":%d,\"async_tasks\":%d,\"objects\":%d,\"input\":",
            t.is_active,t.current_line,t.message_flush,t.sync_tasks,t.async_tasks,t.objects);
        print_array(t.input,3);std::putchar('}');
    }
    std::putchar('}');
}
}

int main(int argc,char** argv) {
    bool detailed=false,replay=false;
    for(int i=3;i<argc;++i) {
        if(!std::strcmp(argv[i],"--state"))detailed=true;
        else if(!std::strcmp(argv[i],"--replay"))replay=true;
        else {std::fprintf(stderr,"Unknown native battle option\n");return 2;}
    }
    if(argc<3) {
        std::fprintf(stderr,"Usage: native-battle.exe ASSET_DIRECTORY INPUT_MASKS [--state] [--replay]\n");
        return 2;
    }
    FILE* inputs=std::fopen(argv[2],"r");
    if(!inputs) {std::perror("input masks");return 2;}
    if(_chdir(argv[1])!=0) {std::perror("asset directory");std::fclose(inputs);return 2;}
    ReplayInputHeader header;
    if(replay && !header.read(inputs)) {std::fprintf(stderr,"Invalid replay input header\n");std::fclose(inputs);return 2;}
    if(!(replay?start_replay_battle(header.seed_ptr()):start_battle())) {std::fclose(inputs);stop_battle();return 3;}
    char line[128];unsigned index=0;int status=0;th155::AudioEvents silentAudio;
    while(std::fgets(line,sizeof line,inputs)) {
        int left,right,fps;char extra;
        if(std::sscanf(line,"%d %d %d %c",&left,&right,&fps,&extra)!=3 ||
           left<0 || right<0 || left>2047 || right>2047 || fps<0 || fps>99) {
            std::fprintf(stderr,"Invalid input masks at line %u\n",index+1);status=2;break;
        }
        const char* state=advance_battle(left,right,fps);
        if(!state) {std::fprintf(stderr,"Battle failed at input %u\n",index);status=3;break;}
        take_battle_audio(&silentAudio);
        if(detailed) {
            th155::BattleState snapshot;
            if(!read_battle_state(&snapshot)) {
                std::fprintf(stderr,"State capture failed at input %u\n",index);status=3;break;
            }
            std::printf("%s\t",state);print_state(snapshot);std::putchar('\n');
        } else std::puts(state);
        if(std::ferror(stdout)) {status=3;break;}
        ++index;
        if(read_battle_ended())break;
    }
    if(std::ferror(inputs))status=3;
    std::fclose(inputs);
    stop_battle();
    return status;
}
