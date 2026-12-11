// Retail471390/472960 control flow. Host filesystem, header decode and VM.
#include "retail_image.h"
#include "../src/native_replay_vm.cpp"
#include "../src/native_asset_io.cpp"
#include <cstdlib>
#include <new>
#include <cstdarg>
#include <sqstdaux.h>
#include <sqstdio.h>
std::shared_ptr<th155::NativePlayerInput> native_player_input_handle(HSQUIRRELVM,SQInteger){throw std::runtime_error("No device in enumeration fixture");}
struct Object {void** vtable;HSQUIRRELVM vm;HSQOBJECT object;bool referenced;};
static HSQUIRRELVM machine;
static HSQOBJECT decoded;
static std::vector<std::string> names;
static size_t cursor;
static unsigned headers=0,appended=0;
static unsigned char dummy[4]={};
static std::string directory_argument,filter_argument;
static bool filter_present=false;
static void diagnostic(HSQUIRRELVM,const SQChar* format,...){va_list args;va_start(args,format);std::vfprintf(stderr,format,args);va_end(args);}
static HSQOBJECT* __fastcall object_value(Object* self,void*,HSQOBJECT* out){*out=self->object;return out;}
static void* __cdecl allocate(size_t n){return std::malloc(n?n:1);}
static void __cdecl deallocate(void* p){std::free(p);}
static void jump(unsigned address,void* target){auto p=retail+address-0x400000;p[0]=0xe9;*reinterpret_cast<int*>(p+1)=static_cast<unsigned char*>(target)-(p+5);}
static void* __fastcall construct_enum(void* self,void*){std::memset(self,0,0x58);new(self)std::string();return self;}
static bool __fastcall begin_enum(void* self,void*,const char* path,const char* filter,void*){
    names.clear();cursor=0;directory_argument=path;filter_present=filter!=nullptr;filter_argument=filter?filter:"";
    WIN32_FIND_DATAA e;HANDLE h=FindFirstFileA((std::string(path)+"/*").c_str(),&e);
    if(h!=INVALID_HANDLE_VALUE){do{if(!(e.dwFileAttributes&FILE_ATTRIBUTE_DIRECTORY) && (!filter || std::regex_match(e.cFileName,std::regex(filter))))names.emplace_back(e.cFileName);}while(FindNextFileA(h,&e));FindClose(h);}
    if(names.empty())return false;*static_cast<std::string*>(self)=names[0];return true;
}
static bool __fastcall next_enum(void* self,void*){if(++cursor==names.size())return false;*static_cast<std::string*>(self)=names[cursor];return true;}
static void __fastcall destroy_enum(void* self,void*){static_cast<std::string*>(self)->~basic_string();}
static void __fastcall no_destroy(void*,void*){}
static bool __fastcall load_header(void* self,void*,const char* path,unsigned version){
    ++headers;sq_resetobject(&decoded);const auto top=sq_gettop(machine);
    // Header I/O/validation is shared with the native fixture. This oracle
    // accepts original enumeration/array dispatch, not original decompression.
    bool ok=false;FILE* file=std::fopen(path,"rb");
    if(file){try{NativeReplayVM::replay_header(machine,file,version);ok=true;}catch(const std::exception&){}std::fclose(file);}
    if(ok){sq_getstackobj(machine,-1,&decoded);sq_addref(machine,&decoded);}
    sq_settop(machine,top);
    auto words=static_cast<unsigned*>(self);words[1]=reinterpret_cast<unsigned>(dummy);words[2]=reinterpret_cast<unsigned>(dummy+4);words[3]=reinterpret_cast<unsigned>(dummy+4);
    return ok;
}
static void __fastcall resize_buffer(void*,void*,unsigned){}
static void __fastcall unpack_buffer(void*,void*,void*,unsigned){}
static void __fastcall decode_metadata(void*,HSQUIRRELVM vm,HSQOBJECT* target){
    sq_pushobject(vm,*target);const auto table=sq_gettop(vm);sq_pushobject(vm,decoded);const auto from=sq_gettop(vm);sq_pushnull(vm);
    while(SQ_SUCCEEDED(sq_next(vm,from))){sq_newslot(vm,table,SQFalse);}
    sq_pop(vm,3);sq_release(vm,&decoded);sq_resetobject(&decoded);
}
static void __fastcall set_filename(Object* self,void*,const char* name,const char* text){
    sq_pushobject(self->vm,self->object);NativeReplayVM::field(self->vm,name,text);sq_pop(self->vm,1);++appended;
}
static SQInteger retail_enum(HSQUIRRELVM vm){
    static void* vtable[3]={nullptr,nullptr,reinterpret_cast<void*>(object_value)};
    Object filter={vtable,vm,{},false},out={vtable,vm,{},false};
    sq_getstackobj(vm,3,&filter.object);sq_getstackobj(vm,5,&out.object);
    const char* path;SQInteger version;sq_getstring(vm,2,&path);sq_getinteger(vm,4,&version);machine=vm;
    *reinterpret_cast<HSQUIRRELVM*>(retail+0x4db020)=vm;
    reinterpret_cast<void(__cdecl*)(const char*,Object*,unsigned,Object*)>(retail+0x71390)(path,&filter,unsigned(version),&out);
    return 0;
}
int main(int argc,char** argv){
    if(argc!=4 || !map_retail(argv[1]) || !SetCurrentDirectoryA(argv[2]))return 2;
    static_assert(_MSC_FULL_VER==190024210,"Original compiler required");
    jump(0x6e15ab,reinterpret_cast<void*>(allocate));jump(0x6e1dfe,reinterpret_cast<void*>(allocate));jump(0x6e1930,reinterpret_cast<void*>(deallocate));
    jump(0x6fa7a0,reinterpret_cast<void*>(std::memmove));jump(0x6fad20,reinterpret_cast<void*>(std::memset));
    jump(0x5817b0,reinterpret_cast<void*>(sq_addref));jump(0x584c60,reinterpret_cast<void*>(sq_release));jump(0x584d90,reinterpret_cast<void*>(sq_resetobject));
    jump(0x583c10,reinterpret_cast<void*>(sq_newtable));jump(0x583310,reinterpret_cast<void*>(sq_getstackobj));jump(0x5841f0,reinterpret_cast<void*>(sq_pop));
    jump(0x5843f0,reinterpret_cast<void*>(sq_pushobject));jump(0x5817e0,reinterpret_cast<void*>(sq_arrayappend));
    jump(0x585bc0,reinterpret_cast<void*>(sq_tostring));jump(0x583360,reinterpret_cast<void*>(sq_getstring));
    jump(0x473e20,reinterpret_cast<void*>(construct_enum));jump(0x551df0,reinterpret_cast<void*>(begin_enum));jump(0x5521b0,reinterpret_cast<void*>(next_enum));jump(0x471720,reinterpret_cast<void*>(destroy_enum));
    jump(0x568ba0,reinterpret_cast<void*>(no_destroy));jump(0x5692a0,reinterpret_cast<void*>(load_header));jump(0x42d650,reinterpret_cast<void*>(resize_buffer));jump(0x433060,reinterpret_cast<void*>(unpack_buffer));
    jump(0x54c680,reinterpret_cast<void*>(decode_metadata));jump(0x42d6a0,reinterpret_cast<void*>(no_destroy));jump(0x44a300,reinterpret_cast<void*>(set_filename));
    auto vm=sq_open(256);sq_setprintfunc(vm,diagnostic,diagnostic);sq_pushroottable(vm);sqstd_register_iolib(vm);sqstd_seterrorhandlers(vm);NativeReplayVM::register_api(vm);
    sq_pushstring(vm,"RetailEnum",-1);sq_newclosure(vm,retail_enum,0);sq_newslot(vm,-3,SQFalse);
    const bool ok=SQ_SUCCEEDED(sqstd_dofile(vm,argv[3],SQTrue,SQTrue));
    if(ok){const char* result;if(SQ_FAILED(sq_getstring(vm,-1,&result)))return 3;std::fputs(result,stdout);}
    sq_close(vm);return ok?0:1;
}
