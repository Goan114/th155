// Original568f60 Save open-failure and zero-track success paths; host CRT/VM.
#include "retail_image.h"
#include "../src/native_replay_vm.cpp"
#include "../src/native_asset_io.cpp"
#include <sqstdaux.h>
#include <sqstdio.h>
#include <cstdarg>
std::shared_ptr<th155::NativePlayerInput> native_player_input_handle(HSQUIRRELVM,SQInteger){throw std::runtime_error("No input device in file fixture");}
static void diagnostic(HSQUIRRELVM,const SQChar* format,...){va_list args;va_start(args,format);std::vfprintf(stderr,format,args);va_end(args);}
static void jump(unsigned address,void* target){auto p=retail+address-0x400000;p[0]=0xe9;*reinterpret_cast<int*>(p+1)=static_cast<unsigned char*>(target)-(p+5);}
static SQInteger original_save(HSQUIRRELVM vm){
    const char* path;sq_getstring(vm,2,&path);SQInteger version;sq_getinteger(vm,3,&version);
    NativeReplayVM::Bytes raw;NativeReplayVM::table(vm,4,raw);auto header=NativeReplayVM::block(raw);
    unsigned object[8]={0,reinterpret_cast<unsigned>(header.data()),reinterpret_cast<unsigned>(header.data()+header.size()),reinterpret_cast<unsigned>(header.data()+header.size()),0,0,0,0};
    const bool result=reinterpret_cast<bool(__thiscall*)(void*,const char*,unsigned)>(retail+0x168f60)(object,path,unsigned(version));
    sq_pushbool(vm,result?SQTrue:SQFalse);return 1;
}
int main(int argc,char** argv){
    if(argc!=4 || !map_retail(argv[1]) || !SetCurrentDirectoryA(argv[2]))return 2;
    static_assert(_MSC_FULL_VER==190024210,"Original compiler required");
    jump(0x70c274,reinterpret_cast<void*>(fopen_s));jump(0x70c4f3,reinterpret_cast<void*>(std::fwrite));jump(0x703adf,reinterpret_cast<void*>(std::fclose));
    auto vm=sq_open(256);sq_setprintfunc(vm,diagnostic,diagnostic);sq_pushroottable(vm);sqstd_register_iolib(vm);sqstd_seterrorhandlers(vm);NativeReplayVM::register_api(vm);
    sq_pushstring(vm,"RetailSave",-1);sq_newclosure(vm,original_save,0);sq_newslot(vm,-3,SQFalse);
    const bool ok=SQ_SUCCEEDED(sqstd_dofile(vm,argv[3],SQTrue,SQTrue));
    if(ok){const char* result;if(SQ_FAILED(sq_getstring(vm,-1,&result)))return 3;std::fputs(result,stdout);}
    sq_close(vm);return ok?0:1;
}
