// Feed physical input snapshots through the same host used by the live window.
// No VM state or input-query implementation is replaced by this test driver.
#include "../src/battle_runtime.h"
#include <cstdio>
#include <cstring>
#include <direct.h>
#include <fcntl.h>
#include <io.h>
int main(int argc,char** argv) {
    if(argc!=3)return 2;
    const bool stream=std::strcmp(argv[2],"-")==0;
    if(stream)_setmode(_fileno(stdin),_O_BINARY);
    FILE* file=stream?stdin:std::fopen(argv[2],"rb");if(!file)return 2;
    unsigned header[4]={};
    if(std::fread(header,1,16,file)!=16 || std::memcmp(header,"TH155INP",8) || header[3]>32)return 2;
    if(_chdir(argv[1]) || !start_battle()){std::fclose(file);return 3;}
    th155::NativeRawInput raw;raw.active=true;raw.pads.resize(header[3]);th155::AudioEvents audio;
    int result=0;
    // In live mode,count0 reads complete physical snapshots until clean EOF.
    // Production input/VM paths are identical to the retained-file mode.
    for(unsigned frame=0;frame<header[2] || (stream && !header[2]);++frame) {
        const auto bytes=std::fread(raw.keys,1,256,file);
        if(!bytes && stream && !header[2] && std::feof(file))break;
        if(bytes!=256 || std::fread(raw.pads.data(),sizeof(th155::NativePadState),raw.pads.size(),file)!=raw.pads.size()){result=2;break;}
        set_battle_input(&raw);
        const char* packet=advance_battle(read_battle_binding_mask(0,-2),read_battle_binding_mask(1,-2),60);
        if(!packet){std::fprintf(stderr,"Input session stopped at frame%u\n",frame+1);result=3;break;}
        take_battle_audio(&audio);if(*packet)std::puts(packet);if(stream)std::fflush(stdout);
    }
    if(!result && std::fgetc(file)!=EOF)result=2;
    std::fclose(file);stop_battle();return result;
}
