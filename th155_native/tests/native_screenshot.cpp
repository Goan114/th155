#include "../src/native_screenshot.h"
#include <cstdio>
#include <cstring>
static_assert(_MSC_FULL_VER==190024210 && sizeof(void*)==4,"Original x86 compiler required");
int main(int argc,char** argv){
    if(argc!=2 || _chdir(argv[1]))return 2;
    using th155::NativeScreenshot;using th155::SnapshotPath;
    if(!NativeScreenshot::prepare_directory())return 3;
    NativeScreenshot key;const bool down[]={false,true,true,false,true};const bool expected[]={false,true,false,false,true};
    for(unsigned i=0;i<5;++i)if(key.press(down[i])!=expected[i])return 4;
    std::string path;if(NativeScreenshot::next_path(path)!=SnapshotPath::ready || path!="ss/00001.png")return 5;
    for(const char* name:{"ss/00001.png","ss/00003.png"}){FILE* f=std::fopen(name,"wb");if(!f)return 6;std::fputs("owned test placeholder",f);std::fclose(f);}
    if(NativeScreenshot::next_path(path)!=SnapshotPath::ready || path!="ss/00002.png")return 7;
    unsigned calls=0;
    auto occupied=[&](const char*)->DWORD{++calls;return FILE_ATTRIBUTE_DIRECTORY;};
    if(NativeScreenshot::find_path(path,occupied)!=SnapshotPath::full || calls!=100000)return 8;
    auto last=[](const char* name)->DWORD{if(!std::strcmp(name,"ss/99999.png"))return INVALID_FILE_ATTRIBUTES;return FILE_ATTRIBUTE_DIRECTORY;};
    if(NativeScreenshot::find_path(path,last)!=SnapshotPath::ready || path!="ss/99999.png")return 9;
    auto missing=[](const char*)->DWORD{return INVALID_FILE_ATTRIBUTES;};
    if(NativeScreenshot::find_path(path,missing)!=SnapshotPath::no_directory)return 10;
    auto file=[](const char*)->DWORD{return FILE_ATTRIBUTE_NORMAL;};
    if(NativeScreenshot::find_path(path,file)!=SnapshotPath::no_directory)return 11;
    std::printf("{\"passed\":true,\"key_steps\":5,\"gap_filename\":\"00002.png\",\"last_filename\":\"99999.png\",\"full_attribute_calls\":%u,\"missing_directory\":true,\"not_directory\":true,\"real_file_placeholders\":2}\n",calls);
}
