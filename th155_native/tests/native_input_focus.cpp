#include "native_xinput_fixture.h"
static_assert(_MSC_FULL_VER==190024210 && sizeof(void*)==4,"Original compiler required");
int main(int argc,char** argv){
    if(argc!=2 || !map_retail(argv[1]))return 2;
    void* table[32]={};table[2]=release;table[3]=caps;table[4]=objects;table[6]=property;
    table[7]=acquire;table[8]=simple;table[9]=read;table[11]=data;table[13]=cooperate;table[25]=poll;device.table=table;
    void* api_table[11]={};api_table[2]=release;api_table[3]=create;api_table[4]=enumerate;api.table=api_table;
    th155::NativePadState expected={};signed char slot=0;Device* pad_device=&device;
    *reinterpret_cast<void**>(retail+0x4daecc)=&device;
    *reinterpret_cast<void**>(retail+0x4daee8)=nullptr;
    *reinterpret_cast<void**>(retail+0x4daeec)=reinterpret_cast<void*>(1);
    *reinterpret_cast<unsigned char*>(retail+0x4dad2f)=1;
    *reinterpret_cast<void**>(retail+0x4db610)=&pad_device;
    *reinterpret_cast<void**>(retail+0x4db628)=&expected;
    *reinterpret_cast<void**>(retail+0x4db658)=&slot;
    for(unsigned i=0;i<4;++i)*reinterpret_cast<DWORD*>(retail+0x4daef0+4*i)=i==0?0:~0u;
    *reinterpret_cast<void**>(retail+0x388520)=reinterpret_cast<void*>(get_state);
    auto update=reinterpret_cast<void(__cdecl*)()>(retail+0x3d390);
    th155::NativeInput input(foreground());keyboard_bytes[44]=128;
    unsigned paired=0;std::printf("{\"cases\":[");
    for(unsigned step=0;step<5;++step){
        focus_active=step==0 || step==4;connected[0]=step!=2;
        states[0].dwPacketNumber=step;states[0].Gamepad.sThumbLX=step%2?32767:-32768;states[0].Gamepad.wButtons=0x1000;
        queries[0].clear();queries[1].clear();keyboard_calls[0].clear();keyboard_calls[1].clear();
        original_call=true;update();original_call=false;const auto& actual=input.poll();
        const bool keys=!std::memcmp(retail+0x4daf00,actual.keys,256);
        const bool pads=actual.pads.size()==1 && !std::memcmp(&expected,actual.pads.data(),64);
        const bool calls=queries[0]==queries[1] && keyboard_calls[0]==keyboard_calls[1];
        const bool same=keys && pads && calls && actual.active;if(same)++paired;
        std::printf("%s{\"step\":%u,\"foreground\":%s,\"connected\":%s,\"equal_keys\":%s,\"equal_pad\":%s,\"equal_API_sequence\":%s,\"original_XInput_calls\":%u,\"native_XInput_calls\":%u,\"original_keyboard_calls\":%u,\"native_keyboard_calls\":%u}",step?",":"",step,focus_active?"true":"false",connected[0]?"true":"false",keys?"true":"false",pads?"true":"false",calls?"true":"false",unsigned(queries[0].size()),unsigned(queries[1].size()),unsigned(keyboard_calls[0].size()),unsigned(keyboard_calls[1].size()));
    }
    std::printf("],\"passed\":%s,\"equal_steps\":%u,\"total_steps\":5,\"original_complete_input_update_executed\":true,\"original_instruction_patches\":false,\"SDK_providers_replaced\":true,\"real_input_or_focus_access\":false}\n",paired==5?"true":"false",paired);
    return paired==5?0:3;
}
