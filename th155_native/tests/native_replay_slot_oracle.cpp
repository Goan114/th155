// Execute only the retail missing-slot guard in a private mapped image.
// No function hooks, file parser, input callbacks or game startup are involved.
#include "retail_image.h"
static_assert(_MSC_FULL_VER==190024210 && sizeof(void*)==4,"Original x86 compiler required");

int main(int argc,char** argv){
    if(argc!=2 || !map_retail(argv[1]))return 2;
    const unsigned char guard[]={0x55,0x8b,0xec,0x8b,0x41,0x14,0x2b,0x41,0x10,0x8b,0x55,0x08,0xc1,0xf8,0x03,0x3b,0xd0,0x73,0x0b};
    if(std::memcmp(retail+0x169560,guard,sizeof guard))return 3;
    typedef void(__thiscall* BeginPlay)(void*,unsigned);
    unsigned cases=0;
    for(unsigned count=0;count<=2;++count){
        // Invalid slots must return before dereferencing these sentinels.
        unsigned tracks[4]={0xdead0001,0xdead0002,0xdead0003,0xdead0004};
        unsigned state[8]={0,0,0,0,reinterpret_cast<unsigned>(tracks),reinterpret_cast<unsigned>(tracks+count*2),reinterpret_cast<unsigned>(tracks+4),0};
        unsigned before[8];std::memcpy(before,state,sizeof state);
        const unsigned slots[]={count,count+1,0xffffffffu};
        for(unsigned slot:slots){
            reinterpret_cast<BeginPlay>(retail+0x169560)(state,slot);
            if(std::memcmp(before,state,sizeof state) || tracks[0]!=0xdead0001 || tracks[3]!=0xdead0004)return 4;
            ++cases;
        }
    }
    std::printf("{\"passed\":true,\"cases\":%u,\"original_entry\":\"0x569560\",\"invalid_slots_no_op\":true,\"function_hooks\":false,\"game_startup\":false}\n",cases);
}
