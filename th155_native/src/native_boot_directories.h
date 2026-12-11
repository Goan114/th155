// data/script/base.nut::CheckDirectoryExisted, before loading the local UI.
#ifndef TH155_NATIVE_BOOT_DIRECTORIES_H
#define TH155_NATIVE_BOOT_DIRECTORIES_H
#include <windows.h>
namespace th155 {
struct NativeBootDirectories {
    static bool prepare_directory(const char* name){
        auto attributes=GetFileAttributesA(name);
        if(attributes==INVALID_FILE_ATTRIBUTES){CreateDirectoryA(name,nullptr);attributes=GetFileAttributesA(name);}
        return attributes!=INVALID_FILE_ATTRIBUTES && (attributes&FILE_ATTRIBUTE_DIRECTORY)!=0;
    }
    static bool prepare(){
        for(const char* name:{"ss","replay","macro"})if(!prepare_directory(name))return false;
        return true;
    }
    static const char* error_message(){return "\x8e\xc0\x8d\x73\x82\xc9\x95\x4b\x97\x76\x82\xc8\x83\x66\x83\x42\x83\x8c\x83\x4e\x83\x67\x83\x8a\x82\xcc\x8d\xec\x90\xac\x82\xc9\x8e\xb8\x94\x73\x82\xb5\x82\xdc\x82\xb5\x82\xbd";}
};
}
#endif
