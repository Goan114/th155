// Canonical slot order executed by unchanged data/script/renderer_vm.nut.
#ifndef TH155_NATIVE_RENDER_ORDER_H
#define TH155_NATIVE_RENDER_ORDER_H
#include <cstdint>
namespace th155 {
inline const char* const* native_render_slot_names(){
    static const char* const names[]={"background_begin","background3d_0","background3d_add","background2d_base","background2d_0","background3d_1","background_end","background3d_3","info_back","actor","background2d_1","background3d_2","info","status","talk","ui","overlay","front"};return names;
}
inline std::uint64_t& native_render_sequence(){static std::uint64_t value=0;return value;}
// Preserve the existing Actor slot IDs;new post-background slots follow them.
inline int native_actor_slot_order(int slot){static const int order[]={8,9,12,13,14,15,16,17};return order[slot];}
inline int native_ui_slot_order(double slot){
    if(slot>=100 && slot<118)return int(slot)-100;
    if(slot==-2)return 4;if(slot==-1.5)return 13;if(slot==-1)return 15;
    if(slot==0.5)return 16;if(slot==1)return 17;return 14;
}
}
#endif
