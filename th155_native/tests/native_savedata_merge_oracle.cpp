// Original54c680 table/array reader over bounded raw bytes, host VM/heap.
#include "retail_image.h"
#include "../src/native_replay_vm.cpp"
#include "../src/native_asset_io.cpp"
#include <sqstdaux.h>
#include <sqstdio.h>
#include <cstdarg>
#include <cstdlib>
std::shared_ptr<th155::NativePlayerInput> native_player_input_handle(HSQUIRRELVM,SQInteger){throw std::runtime_error("No devices in savedata fixture");}
static void diagnostic(HSQUIRRELVM,const SQChar* format,...){va_list a;va_start(a,format);std::vfprintf(stderr,format,a);va_end(a);}
static void jump(unsigned address,void* target){auto p=retail+address-0x400000;p[0]=0xe9;*reinterpret_cast<int*>(p+1)=static_cast<unsigned char*>(target)-(p+5);}
static void* __cdecl allocate(size_t n){return std::malloc(n?n:1);}
static void __cdecl release(void* p){std::free(p);}
static void __fastcall unexpected_resize(void*,void*,unsigned){std::fprintf(stderr,"retail reader exceeded bounded fixture\n");std::abort();}
static LONG CALLBACK crash(EXCEPTION_POINTERS* e){if(e->ExceptionRecord->ExceptionCode==EXCEPTION_ACCESS_VIOLATION){auto c=e->ContextRecord;std::fprintf(stderr,"oracle fault retailVA=%08x eax=%08x ecx=%08x edx=%08x esp=%08x\n",c->Eip-reinterpret_cast<unsigned>(retail)+0x400000,c->Eax,c->Ecx,c->Edx,c->Esp);}return EXCEPTION_CONTINUE_SEARCH;}
static SQInteger decode(HSQUIRRELVM vm){
    const char* path;sq_getstring(vm,2,&path);FILE* file=std::fopen(path,"rb");if(!file)return sq_throwerror(vm,"No raw table fixture");
    std::fseek(file,0,SEEK_END);const auto size=std::ftell(file);std::rewind(file);std::vector<unsigned char> bytes(size+16,0);std::fread(bytes.data(),1,size,file);std::fclose(file);
    unsigned buffer[]={reinterpret_cast<unsigned>(bytes.data()),reinterpret_cast<unsigned>(bytes.data()+bytes.size()),reinterpret_cast<unsigned>(bytes.data()+bytes.size()),0};
    HSQOBJECT target;sq_getstackobj(vm,3,&target);
    // LTCG uses ECX/EDX plus a caller-cleaned stack argument here (ret C3).
    auto function=retail+0x14c680;auto data=buffer;auto destination=&target;
    __asm {
        push destination
        mov ecx,data
        mov edx,vm
        call function
        add esp,4
    }
    sq_pushinteger(vm,buffer[3]);return 1;
}
static SQInteger encode(HSQUIRRELVM vm){
    const char* path;sq_getstring(vm,2,&path);std::vector<unsigned char> bytes(65536,0);
    unsigned buffer[]={reinterpret_cast<unsigned>(bytes.data()),reinterpret_cast<unsigned>(bytes.data()+bytes.size()),reinterpret_cast<unsigned>(bytes.data()+bytes.size()),0};
    HSQOBJECT target;sq_getstackobj(vm,3,&target);auto function=retail+0x14cfc0;auto data=buffer;auto source=&target;
    __asm {
        push source
        mov ecx,data
        mov edx,vm
        call function
        add esp,4
    }
    FILE* file=std::fopen(path,"wb");if(!file)return sq_throwerror(vm,"Cannot write raw table fixture");std::fwrite(bytes.data(),1,buffer[3],file);std::fclose(file);
    sq_pushinteger(vm,buffer[3]);return 1;
}
static SQInteger native_encode(HSQUIRRELVM vm){
    const char* path;sq_getstring(vm,2,&path);NativeReplayVM::Bytes bytes;NativeReplayVM::table(vm,3,bytes,true);
    FILE* file=std::fopen(path,"wb");if(!file)return sq_throwerror(vm,"Cannot write native table fixture");std::fwrite(bytes.data(),1,bytes.size(),file);std::fclose(file);
    sq_pushinteger(vm,SQInteger(bytes.size()));return 1;
}
static bool __fastcall open_file(void*,void*,const char* path,void*){
    FILE* file=std::fopen(path,"rb");if(file){std::fclose(file);std::fprintf(stderr,"Expected inaccessible file fixture\n");std::abort();}return false;
}
// Optional full-loader fixture: keep the original loader, inflater and typed
// reader; replace only file transport, allocations and the host table wrapper.
static FILE* loader_file=nullptr;
static unsigned loader_reads[2]={},loader_read_count=0;
static bool __fastcall loader_open(void*,void*,const char* path,void*){
    loader_file=std::fopen(path,"rb");loader_read_count=0;return loader_file!=nullptr;
}
static bool __fastcall loader_read(void*,void*,void* output,unsigned bytes){
    if(loader_read_count<2)loader_reads[loader_read_count]=bytes;
    ++loader_read_count;
    return std::fread(output,1,bytes,loader_file)!=0;
}
static void __fastcall loader_resize(unsigned* buffer,void*,unsigned size){
    const unsigned previous=buffer[0]?buffer[1]-buffer[0]:0;
    auto p=static_cast<unsigned char*>(std::realloc(reinterpret_cast<void*>(buffer[0]),size?size:1));
    if(size>previous)std::memset(p+previous,0,size-previous);
    buffer[0]=reinterpret_cast<unsigned>(p);buffer[1]=buffer[2]=buffer[0]+size;
}
static void __fastcall loader_destroy(unsigned* buffer,void*){std::free(reinterpret_cast<void*>(buffer[0]));buffer[0]=buffer[1]=buffer[2]=0;}
static void* __cdecl loader_zalloc(void*,unsigned count,unsigned size){return std::calloc(count,size);}
static void __cdecl loader_zfree(void*,void* p){std::free(p);}
struct LoaderTable {void** methods;HSQUIRRELVM vm;HSQOBJECT target;};
static HSQOBJECT* __fastcall loader_object(LoaderTable* self,void*){return &self->target;}
static SQInteger load_file(HSQUIRRELVM vm){
    const char* path;sq_getstring(vm,2,&path);
    void* methods[]={nullptr,reinterpret_cast<void*>(loader_object)};
    LoaderTable table={methods,vm,{}};sq_getstackobj(vm,3,&table.target);
    auto wrapper=&table;auto function=retail+0x14cde0;unsigned result;
    __asm {
        push 0
        mov ecx,path
        mov edx,wrapper
        call function
        add esp,4
        movzx eax,al
        mov result,eax
    }
    if(loader_file){std::fclose(loader_file);loader_file=nullptr;}
    sq_pushbool(vm,result?SQTrue:SQFalse);return 1;
}
static SQInteger read_requests(HSQUIRRELVM vm){
    sq_newarray(vm,0);for(unsigned i=0;i<loader_read_count && i<2;++i){sq_pushinteger(vm,loader_reads[i]);sq_arrayappend(vm,-2);}return 1;
}
static bool __fastcall replay_open(void* self,void*,const char* path){
    static void* methods[]={nullptr,nullptr,nullptr,nullptr,reinterpret_cast<void*>(loader_read)};
    *static_cast<void***>(self)=methods;
    return loader_open(self,nullptr,path,nullptr);
}
static SQInteger replay_header_file(HSQUIRRELVM vm){
    const char* path;sq_getstring(vm,2,&path);SQInteger version;sq_getinteger(vm,3,&version);
    unsigned object[8]={};
    const bool ok=reinterpret_cast<bool(__thiscall*)(void*,const char*,unsigned)>(retail+0x1692a0)(object,path,unsigned(version));
    if(loader_file){std::fclose(loader_file);loader_file=nullptr;}
    if(!ok){sq_pushnull(vm);return 1;}
    // Same decode steps as the original enumeration caller4715dd..471650.
    const auto header=reinterpret_cast<unsigned*>(object[1]);
    auto output=static_cast<unsigned char*>(std::calloc(header[1],1));
    auto source=header+2;const auto packed=header[0],output_bytes=header[1];auto inflater=retail+0x33060;
    __asm {
        push output_bytes
        push output
        mov ecx,source
        mov edx,packed
        call inflater
        add esp,8
    }
    unsigned buffer[]={reinterpret_cast<unsigned>(output),reinterpret_cast<unsigned>(output+output_bytes),reinterpret_cast<unsigned>(output+output_bytes),0};
    sq_newtable(vm);HSQOBJECT table;sq_getstackobj(vm,-1,&table);
    auto reader=retail+0x14c680;auto data=buffer;auto target=&table;
    __asm {
        push target
        mov ecx,data
        mov edx,vm
        call reader
        add esp,4
    }
    std::free(reinterpret_cast<void*>(buffer[0]));std::free(header);return 1;
}
// Original568c10's file/track loader. Only ownership/vector allocation helpers
// are adapted; parsing branches, inflater call and length/counter writes run.
static void __fastcall replay_entries(unsigned* v,void*,unsigned count){
    auto p=static_cast<unsigned*>(std::calloc(count?count*2:1,sizeof(unsigned)));
    v[0]=reinterpret_cast<unsigned>(p);v[1]=v[2]=v[0]+count*8;
}
static unsigned* __fastcall replay_track(unsigned* out,void*){
    out[0]=reinterpret_cast<unsigned>(std::calloc(8,sizeof(unsigned)));out[1]=0;return out;
}
static void __fastcall replay_assign(unsigned* dst,void*,unsigned* src){dst[0]=src[0];dst[1]=0;}
static void __fastcall replay_words(unsigned* v,void*,unsigned count){
    auto p=std::calloc(count?count:1,2);v[0]=reinterpret_cast<unsigned>(p);v[1]=v[2]=v[0]+count*2;
}
static SQInteger replay_load_file(HSQUIRRELVM vm){
    const char* path;sq_getstring(vm,2,&path);SQInteger version;sq_getinteger(vm,3,&version);
    unsigned object[9]={};
    bool ok=reinterpret_cast<bool(__thiscall*)(void*,const char*,unsigned)>(retail+0x168c10)(object,path,unsigned(version));
    if(loader_file){std::fclose(loader_file);loader_file=nullptr;}
    sq_newtable(vm);NativeReplayVM::field(vm,"source","original568c10");
    sq_pushstring(vm,"loaded",-1);sq_pushbool(vm,ok?SQTrue:SQFalse);sq_newslot(vm,-3,SQFalse);
    sq_pushstring(vm,"tracks",-1);sq_newarray(vm,0);
    auto entries=reinterpret_cast<unsigned*>(object[4]);
    for(unsigned i=0;i<(object[5]-object[4])/8;++i){
        auto track=reinterpret_cast<unsigned*>(entries[i*2]);
        auto words=reinterpret_cast<unsigned short*>(track[4]);sq_newarray(vm,0);
        for(unsigned j=0;j<track[0];++j){sq_pushinteger(vm,words[j]);sq_arrayappend(vm,-2);}
        sq_arrayappend(vm,-2);std::free(words);std::free(track);
    }
    sq_newslot(vm,-3,SQFalse);std::free(entries);std::free(reinterpret_cast<void*>(object[1]));return 1;
}
static SQInteger replay_failure_state(HSQUIRRELVM vm){
    const char* path;sq_getstring(vm,2,&path);unsigned object[9]={};
    auto load=reinterpret_cast<bool(__thiscall*)(void*,const char*,unsigned)>(retail+0x168c10);
    if(!load(object,path,1551210))return sq_throwerror(vm,"Seed replay load failed");
    if(loader_file){std::fclose(loader_file);loader_file=nullptr;}
    auto entries=reinterpret_cast<unsigned*>(object[4]);const unsigned count=(object[5]-object[4])/8;
    if(count!=2)return sq_throwerror(vm,"Expected two seed tracks");
    std::vector<unsigned> before(object,object+9),track0,track1;
    auto a=reinterpret_cast<unsigned*>(entries[0]),b=reinterpret_cast<unsigned*>(entries[2]);
    // Controlled preexisting playback counters; no original device callback in
    // this file-failure component. Playback itself is validated separately.
    a[1]=b[1]=2;track0.assign(a,a+8);track1.assign(b,b+8);
    std::vector<unsigned char> header(reinterpret_cast<unsigned char*>(object[1]),reinterpret_cast<unsigned char*>(object[2]));
    std::vector<unsigned short> words0(reinterpret_cast<unsigned short*>(a[4]),reinterpret_cast<unsigned short*>(a[5]));
    std::vector<unsigned short> words1(reinterpret_cast<unsigned short*>(b[4]),reinterpret_cast<unsigned short*>(b[5]));
    std::vector<std::string> failures={"missing.rep","wrong_magic.rep","wrong_version.rep"};
    if(sq_gettop(vm)>2 && sq_gettype(vm,3)==OT_ARRAY){
        failures.clear();const auto total=sq_getsize(vm,3);
        for(SQInteger i=0;i<total;++i){sq_pushinteger(vm,i);sq_get(vm,3);const char* name;sq_getstring(vm,-1,&name);failures.emplace_back(name);sq_pop(vm,1);}
    }
    sq_newarray(vm,0);
    for(const auto& bad:failures){
        bool ok=load(object,bad.c_str(),1551210);if(loader_file){std::fclose(loader_file);loader_file=nullptr;}
        bool unchanged=!std::memcmp(object,before.data(),sizeof object) &&
            !std::memcmp(a,track0.data(),32) && !std::memcmp(b,track1.data(),32) &&
            !std::memcmp(reinterpret_cast<void*>(object[1]),header.data(),header.size()) &&
            !std::memcmp(reinterpret_cast<void*>(a[4]),words0.data(),words0.size()*2) &&
            !std::memcmp(reinterpret_cast<void*>(b[4]),words1.data(),words1.size()*2);
        sq_newtable(vm);NativeReplayVM::field(vm,"name",bad);
        sq_pushstring(vm,"loaded",-1);sq_pushbool(vm,ok?SQTrue:SQFalse);sq_newslot(vm,-3,SQFalse);
        sq_pushstring(vm,"unchanged",-1);sq_pushbool(vm,unchanged?SQTrue:SQFalse);sq_newslot(vm,-3,SQFalse);sq_arrayappend(vm,-2);
    }
    std::free(reinterpret_cast<void*>(a[4]));std::free(reinterpret_cast<void*>(b[4]));std::free(a);std::free(b);std::free(entries);std::free(reinterpret_cast<void*>(object[1]));return 1;
}
static SQInteger load_missing(HSQUIRRELVM vm){
    const char* path;sq_getstring(vm,2,&path);auto function=retail+0x14cde0;unsigned result;
    __asm {
        push 0
        mov ecx,path
        xor edx,edx
        call function
        add esp,4
        movzx eax,al
        mov result,eax
    }
    sq_pushbool(vm,result?SQTrue:SQFalse);return 1;
}
int main(int argc,char** argv){
    SetErrorMode(SEM_FAILCRITICALERRORS|SEM_NOGPFAULTERRORBOX);
    if(argc!=4 && argc!=5){std::fprintf(stderr,"arguments %d\n",argc);return 2;}
    if(!map_retail(argv[1])){std::fprintf(stderr,"map failed %lu\n",GetLastError());return 2;}
    if(!SetCurrentDirectoryA(argv[2])){std::fprintf(stderr,"directory failed %lu\n",GetLastError());return 2;}
    static_assert(_MSC_FULL_VER==190024210,"Original compiler required");
    AddVectoredExceptionHandler(1,crash);
    jump(0x6e15ab,reinterpret_cast<void*>(allocate));jump(0x6e1dfe,reinterpret_cast<void*>(allocate));jump(0x6e1930,reinterpret_cast<void*>(release));jump(0x6e1935,reinterpret_cast<void*>(release));
    jump(0x6fa7a0,reinterpret_cast<void*>(std::memmove));jump(0x6fad20,reinterpret_cast<void*>(std::memset));jump(0x42d650,reinterpret_cast<void*>(unexpected_resize));
    jump(0x5843f0,reinterpret_cast<void*>(sq_pushobject));jump(0x584370,reinterpret_cast<void*>(sq_pushinteger));jump(0x5842f0,reinterpret_cast<void*>(sq_pushfloat));jump(0x584250,reinterpret_cast<void*>(sq_pushbool));jump(0x5844b0,reinterpret_cast<void*>(sq_pushstring));
    jump(0x584970,reinterpret_cast<void*>(sq_rawset));jump(0x582390,reinterpret_cast<void*>(sq_get));jump(0x583400,reinterpret_cast<void*>(sq_gettype));jump(0x583310,reinterpret_cast<void*>(sq_getstackobj));
    jump(0x584200,reinterpret_cast<void*>(sq_poptop));jump(0x5841f0,reinterpret_cast<void*>(sq_pop));jump(0x583c10,reinterpret_cast<void*>(sq_newtable));jump(0x5837a0,reinterpret_cast<void*>(sq_newarray));jump(0x583270,reinterpret_cast<void*>(sq_getsize));jump(0x5819e0,reinterpret_cast<void*>(sq_arrayresize));
    jump(0x583ec0,reinterpret_cast<void*>(sq_next));jump(0x5843e0,reinterpret_cast<void*>(sq_pushnull));jump(0x583360,reinterpret_cast<void*>(sq_getstring));jump(0x582e20,reinterpret_cast<void*>(sq_getinteger));jump(0x582bf0,reinterpret_cast<void*>(sq_getfloat));jump(0x5825e0,reinterpret_cast<void*>(sq_getbool));
    for(unsigned address:{0x8db1c4u,0x8db1ecu,0x8db23cu})*reinterpret_cast<unsigned*>(retail+address-0x400000)=1;
    jump(0x423e50,reinterpret_cast<void*>(open_file));
    if(argc==5){
        jump(0x423e50,reinterpret_cast<void*>(loader_open));jump(0x424100,reinterpret_cast<void*>(loader_read));
        jump(0x42d650,reinterpret_cast<void*>(loader_resize));jump(0x42d6a0,reinterpret_cast<void*>(loader_destroy));
        jump(0x72ffe0,reinterpret_cast<void*>(loader_zalloc));jump(0x730000,reinterpret_cast<void*>(loader_zfree));
        jump(0x42de10,reinterpret_cast<void*>(replay_open));jump(0x42df30,reinterpret_cast<void*>(loader_read));
        jump(0x439ad0,reinterpret_cast<void*>(replay_entries));jump(0x569e60,reinterpret_cast<void*>(replay_track));
        jump(0x40f060,reinterpret_cast<void*>(replay_assign));jump(0x439860,reinterpret_cast<void*>(replay_words));
    }
    auto vm=sq_open(512);sq_setprintfunc(vm,diagnostic,diagnostic);sq_pushroottable(vm);sqstd_register_iolib(vm);sqstd_seterrorhandlers(vm);NativeReplayVM::register_api(vm);
    sq_pushstring(vm,"RetailDecodeTable",-1);sq_newclosure(vm,decode,0);sq_newslot(vm,-3,SQFalse);
    sq_pushstring(vm,"RetailLoadMissing",-1);sq_newclosure(vm,load_missing,0);sq_newslot(vm,-3,SQFalse);
    sq_pushstring(vm,"RetailEncodeTable",-1);sq_newclosure(vm,encode,0);sq_newslot(vm,-3,SQFalse);
    sq_pushstring(vm,"NativeEncodeTable",-1);sq_newclosure(vm,native_encode,0);sq_newslot(vm,-3,SQFalse);
    sq_pushstring(vm,"RetailLoadFile",-1);sq_newclosure(vm,load_file,0);sq_newslot(vm,-3,SQFalse);
    sq_pushstring(vm,"RetailReadRequests",-1);sq_newclosure(vm,read_requests,0);sq_newslot(vm,-3,SQFalse);
    sq_pushstring(vm,"RetailReplayHeader",-1);sq_newclosure(vm,replay_header_file,0);sq_newslot(vm,-3,SQFalse);
    sq_pushstring(vm,"RetailReplayLoad",-1);sq_newclosure(vm,replay_load_file,0);sq_newslot(vm,-3,SQFalse);
    sq_pushstring(vm,"RetailReplayFailureState",-1);sq_newclosure(vm,replay_failure_state,0);sq_newslot(vm,-3,SQFalse);
    const bool ok=SQ_SUCCEEDED(sqstd_dofile(vm,argv[3],SQTrue,SQTrue));
    if(ok){const char* value;if(SQ_FAILED(sq_getstring(vm,-1,&value)))return 3;std::fputs(value,stdout);}sq_close(vm);return ok?0:1;
}
