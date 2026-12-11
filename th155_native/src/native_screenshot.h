// Retail40e223..40e2f9: global VK_SNAPSHOT edge and first unused ss/%05d.png.
#ifndef TH155_NATIVE_SCREENSHOT_H
#define TH155_NATIVE_SCREENSHOT_H
#include <windows.h>
#include <direct.h>
#include <cstdio>
#include <string>
namespace th155 {
enum class SnapshotPath {ready,no_directory,full};
struct NativeScreenshot {
    unsigned held=0;
    bool press(bool down){if(down)return ++held==1;held=0;return false;}
    static bool prepare_directory(){
        auto attributes=GetFileAttributesA("ss");
        if(attributes==INVALID_FILE_ATTRIBUTES){_mkdir("ss");attributes=GetFileAttributesA("ss");}
        return attributes!=INVALID_FILE_ATTRIBUTES && (attributes&FILE_ATTRIBUTE_DIRECTORY)!=0;
    }
    template<class Attributes> static SnapshotPath find_path(std::string& path,Attributes attributes){
        const auto directory=attributes("ss");
        if(directory==INVALID_FILE_ATTRIBUTES || !(directory&FILE_ATTRIBUTE_DIRECTORY))return SnapshotPath::no_directory;
        char name[100];
        for(unsigned i=1;i<=99999;++i){
            sprintf_s(name,"ss/%05u.png",i);
            if(attributes(name)==INVALID_FILE_ATTRIBUTES){path=name;return SnapshotPath::ready;}
        }
        return SnapshotPath::full;
    }
    static SnapshotPath next_path(std::string& path){return find_path(path,GetFileAttributesA);}
    static const char* title(){return "\x83\x47\x83\x89\x81\x5b";}
    static const char* no_directory_message(){return "\x89\xe6\x91\x9c\x95\xdb\x91\xb6\x90\xe6\x83\x66\x83\x42\x83\x8c\x83\x4e\x83\x67\x83\x8a\x82\xaa\x91\xb6\x8d\xdd\x82\xb5\x82\xdc\x82\xb9\x82\xf1\x81\x42";}
    static const char* full_message(){return "\x95\xdb\x91\xb6\x82\xc5\x82\xab\x82\xe9\x83\x58\x83\x4e\x83\x8a\x81\x5b\x83\x93\x83\x56\x83\x87\x83\x62\x83\x67\x82\xcd" "99999" "\x82\xdc\x82\xc5\x82\xc5\x82\xb7\x81\x42";}
};
}
#endif
