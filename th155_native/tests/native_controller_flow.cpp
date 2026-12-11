// Reuse a frozen physical input stream through actual NativeInput XInput/DI
// factory seams, then the production VM and normal startup/menu/VS path.
#include "native_xinput_fixture.h"
#include "../src/battle_runtime.h"
#include <direct.h>
#include <stdexcept>
static HRESULT WINAPI no_DI_pads(Api*,DWORD,LPDIENUMDEVICESCALLBACKW,LPVOID,DWORD){return S_OK;}
static SHORT stick(int value,bool invert=false){
    const long scaled=long(value)*(invert?-32768:32768)/1000;
    return SHORT(scaled>32767?32767:scaled<-32768?-32768:scaled);
}
static void convert(const th155::NativePadState& pad,XINPUT_STATE& state,unsigned frame){
    state=XINPUT_STATE();state.dwPacketNumber=frame;auto& p=state.Gamepad;
    p.sThumbLX=stick(pad.axis[0]);p.sThumbLY=stick(pad.axis[1],true);
    p.bLeftTrigger=BYTE(pad.axis[2]*255/1000);p.sThumbRX=stick(pad.axis[3]);
    p.sThumbRY=stick(pad.axis[4],true);p.bRightTrigger=BYTE(pad.axis[5]*255/1000);
    const WORD bits[]={0x1000,0x2000,0x4000,0x8000,0x10,0x20,0x40,0x80,0x100,0x200};
    for(unsigned i=0;i<10;++i)if(pad.buttons[i])p.wButtons|=bits[i];
    if(pad.axis[6]>0)p.wButtons|=8;else if(pad.axis[6]<0)p.wButtons|=4;
    if(pad.axis[7]>0)p.wButtons|=2;else if(pad.axis[7]<0)p.wButtons|=1;
}
int main(int argc,char** argv)try{
    static_assert(_MSC_FULL_VER==190024210 && sizeof(void*)==4,"Original compiler required");
    if(argc!=3)return 2;FILE* file=std::fopen(argv[2],"rb");if(!file)return 2;
    unsigned header[4];if(std::fread(header,1,16,file)!=16 || std::memcmp(header,"TH155INP",8) || header[3]!=1)return 2;
    void* table[32]={};table[2]=release;table[3]=caps;table[4]=objects;table[6]=property;
    table[7]=table[8]=simple;table[9]=read;table[11]=data;table[13]=cooperate;table[25]=poll;device.table=table;
    void* api_table[11]={};api_table[2]=release;api_table[3]=create;api_table[4]=no_DI_pads;api.table=api_table;
    if(_chdir(argv[1]) || !start_battle())return 3;
    struct Session{~Session(){stop_battle();}} session;
    th155::NativeInput hardware(foreground());th155::AudioEvents audio;
    unsigned updates=0;
    auto advance=[&](const th155::NativeRawInput& raw){
        set_battle_input(&raw);
        if(!advance_battle(read_battle_binding_mask(0,-2),read_battle_binding_mask(1,-2),60))throw std::runtime_error("controller UI flow stopped");
        take_battle_audio(&audio);++updates;queries[1].clear();
    };
    for(unsigned frame=0;frame<header[2];++frame){
        th155::NativePadState expected;
        if(std::fread(keyboard_bytes,1,256,file)!=256 || std::fread(&expected,1,64,file)!=64)return 4;
        convert(expected,states[0],frame);const auto& raw=hardware.poll();
        // Reject any lossy inverse conversion; do not treat approximate analog
        // snapshots as the same frozen input stream.
        if(raw.pads.size()!=1 || std::memcmp(raw.keys,keyboard_bytes,256) || std::memcmp(&raw.pads[0],&expected,64)){
            std::fprintf(stderr,"physical provider differs at update%u\n",frame+1);return 5;
        }
        advance(raw);
    }
    if(std::fgetc(file)!=EOF)return 4;std::fclose(file);
    // A second slot arrives in the background after returning to title.
    // No devices/classes/scene state are written into the VM by this test.
    std::memset(keyboard_bytes,0,256);states[0]=XINPUT_STATE();connected[1]=true;focus_active=false;
    for(unsigned step=0;step<16;++step){
        connected[1]=step!=10;states[1]=XINPUT_STATE();states[1].dwPacketNumber=step;
        if(step==4 || step==5)states[1].Gamepad.wButtons=2;
        if(step==11 || step==12)states[1].Gamepad.wButtons=1;
        const auto& raw=hardware.poll();unsigned char zero[256]={};
        if(!raw.active || std::memcmp(raw.keys,zero,256))throw std::runtime_error("background keyboard provider differs");
        advance(raw);
    }
    focus_active=true;
    std::printf("{\"passed\":true,\"frozen_updates\":%u,\"extra_attachment_updates\":16,\"background_controller_updates\":16,\"updates\":%u,\"all_frozen_320_byte_inputs_equal\":true,\"actual_NativeInput_and_production_VM\":true,\"synthetic_XInput_and_keyboard\":true,\"real_hardware_or_focus_access\":false,\"GPU_rendered\":false}\n",header[2],updates);
}catch(const std::exception& e){std::fprintf(stderr,"%s\n",e.what());return 6;}
