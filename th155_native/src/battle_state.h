#ifndef TH155_BATTLE_STATE_H
#define TH155_BATTLE_STATE_H

#include <vector>

namespace th155 {

struct BattleTeamState {
    int life,mp,op,op_stop,op_stop_max,slave_ban,sp,sp_stop,combo_count,combo_stun;
    int regain_life,damage_life,mp_stop,sp2_enable,spell_active,spell_time,spell_use_count;
};

struct BattleCommandState {
    int reserve_count,rsv_k0,rsv_k1,rsv_x,rsv_y;
    int bbbCount,dashFront,dashBack;
    int directions[15],buttons[20];
    int reserves[15],device[8],nativeButtons[6];
};

struct BattleFighterState {
    float x,y,vx,vy,direction,vaX,vaY;
    int who,motion,keyTake,key,raw,hitStopTime,damageStopTime;
    int graze,centerStop,slideCount,disableDash;
    int hit_state,graze_state,catch_state;
    int count,flagState,cancelLV,hitResult;
    BattleTeamState team;
    BattleCommandState command;
    struct HitTarget {int group,interval;};
    std::vector<HitTarget> hitTargets;
};

struct BattleObjectState {
    int order,motion,keyTake,key,raw,count;
    float x,y,vx,vy,direction,sx,sy,rz,red,green,blue,alpha;
    int hitCount,hitResult,hitStopTime;
    unsigned hitFields;
};

struct BattleState {
    int tick;
    struct Round {
        int round,state,count,time,demoCount,slow_count,time_stop_count,is_time_stop;
        int enableTimeCount,enableTimeUp,enable_contact_test,winner;
        int win[2],endWinDemo[2],endLoseDemo[2],skipDemo[2];
    } round;
    BattleFighterState fighters[2];
    std::vector<BattleObjectState> objects;
    // Diagnostics only: canonical typed bytes, retaining original CP932 strings.
    std::vector<unsigned char> resultCommand,resultRates[2];
    struct Talk {
        bool available=false;
        int is_active=0,current_line=0,message_flush=0,sync_tasks=0,async_tasks=0,objects=0,input[3]={};
    } talk;
};

}
#endif
