// TFRP1551210: typed userdata block and per-device little-endian16-bit tracks.
#include "native_replay_vm.h"
#include "native_replay_device.h"
#include <zlib.h>
#include <vector>
#include <string>
#include <stdexcept>
#include <cstdint>
#include <cstdio>
#include <direct.h>
#include <new>
#include <cstring>
#include <windows.h>
#include <regex>

std::shared_ptr<th155::NativePlayerInput> native_player_input_handle(HSQUIRRELVM,SQInteger);

namespace NativeReplayVM {
namespace {
using Bytes=std::vector<unsigned char>;
struct Track {std::vector<uint16_t> words;bool recording=false,playing=false;size_t cursor=0,active=0;};
struct Recorder {std::vector<Track> tracks;std::vector<std::shared_ptr<th155::NativePlayerInput>> devices;};
using RecorderHandle=std::shared_ptr<Recorder>;
static char tag;
void word(Bytes& out,uint32_t value) {for(unsigned i=0;i<4;++i)out.push_back(static_cast<unsigned char>(value>>(8*i)));}
void value(HSQUIRRELVM vm,SQInteger index,Bytes& out,bool tableFile=false);
void table(HSQUIRRELVM vm,SQInteger index,Bytes& out,bool tableFile=false) {
    index=index>0?index:sq_gettop(vm)+index+1;
    sq_pushnull(vm);
    while(SQ_SUCCEEDED(sq_next(vm,index))) {
        value(vm,-2,out,tableFile);value(vm,-1,out,tableFile);
        sq_pop(vm,2);
    }
    sq_pop(vm,1);word(out,OT_NULL);
}
void value(HSQUIRRELVM vm,SQInteger index,Bytes& out,bool tableFile) {
    SQObjectType type=sq_gettype(vm,index);word(out,uint32_t(type));
    switch(type) {
    case OT_NULL:return;
    case OT_INTEGER:{SQInteger n;sq_getinteger(vm,index,&n);word(out,uint32_t(n));return;}
    case OT_FLOAT:{SQFloat n;sq_getfloat(vm,index,&n);uint32_t bits;memcpy(&bits,&n,4);word(out,bits);return;}
    case OT_BOOL:{SQBool n;sq_getbool(vm,index,&n);out.push_back(n?1:0);return;}
    case OT_STRING:{const SQChar* text;sq_getstring(vm,index,&text);SQInteger n=sq_getsize(vm,index);word(out,uint32_t(n));out.insert(out.end(),text,text+n);return;}
    case OT_ARRAY:{const auto n=sq_getsize(vm,index);word(out,uint32_t(n));
        if(n)table(vm,index,out,tableFile);return;}
    case OT_TABLE:table(vm,index,out,tableFile);return;
    case OT_CLOSURE:case OT_NATIVECLOSURE:if(tableFile)return;break;
    default:break;
    }
    throw std::runtime_error("Unsupported replay metadata type");
}
Bytes block(const Bytes& input) {
    uLongf length=compressBound(uLong(input.size()));Bytes packed(length);
    if(compress2(packed.data(),&length,input.data(),uLong(input.size()),Z_DEFAULT_COMPRESSION)!=Z_OK)throw std::runtime_error("Replay compression failed");
    Bytes result;word(result,uint32_t(length));word(result,uint32_t(input.size()));result.insert(result.end(),packed.begin(),packed.begin()+length);return result;
}
struct TableReader {
    const Bytes& data;size_t at;
    explicit TableReader(const Bytes& bytes):data(bytes),at(0){}
    uint32_t readWord(){if(data.size()-at<4)throw std::runtime_error("Truncated savedata");uint32_t n=0;for(unsigned i=0;i<4;++i)n|=uint32_t(data[at++])<<(8*i);return n;}
    void entries(HSQUIRRELVM vm,bool array) {
        const SQInteger target=sq_gettop(vm);
        while(readValue(vm)!=OT_NULL) {
            bool reused=false;const uint32_t type=readValue(vm,target,&reused);
            // Retail54c680 leaves null and method-valued slots in place.
            if(reused || type==OT_NULL || type==OT_CLOSURE || type==OT_NATIVECLOSURE){sq_pop(vm,2);continue;}
            if(SQ_FAILED(sq_rawset(vm,target)))throw std::runtime_error("Invalid savedata entry");
        }
        sq_pop(vm,1);
    }
    bool existing(HSQUIRRELVM vm,SQInteger target,SQObjectType type) {
        if(!target)return false;
        sq_push(vm,-1);
        if(SQ_FAILED(sq_get(vm,target)))return false;
        if(sq_gettype(vm,-1)==type)return true;
        sq_pop(vm,1);return false;
    }
    uint32_t readValue(HSQUIRRELVM vm,SQInteger target=0,bool* reused=nullptr) {
        const uint32_t type=readWord();
        switch(type) {
        case OT_NULL:sq_pushnull(vm);break;
        case OT_INTEGER:sq_pushinteger(vm,SQInteger(readWord()));break;
        case OT_FLOAT:{uint32_t bits=readWord();float n;memcpy(&n,&bits,4);sq_pushfloat(vm,n);break;}
        case OT_BOOL:if(at==data.size())throw std::runtime_error("Truncated savedata bool");sq_pushbool(vm,data[at++]?SQTrue:SQFalse);break;
        case OT_STRING:{uint32_t n=readWord();if(n>data.size()-at)throw std::runtime_error("Truncated savedata string");sq_pushstring(vm,reinterpret_cast<const char*>(data.data()+at),SQInteger(n));at+=n;break;}
        case OT_ARRAY:{uint32_t n=readWord();if(n>data.size())throw std::runtime_error("Invalid savedata array");
            bool keep=existing(vm,target,OT_ARRAY);if(reused)*reused=keep;
            if(!keep)sq_newarray(vm,SQInteger(n));
            else if(sq_getsize(vm,-1)<SQInteger(n))sq_arrayresize(vm,-1,SQInteger(n));
            if(n)entries(vm,true);break;}
        case OT_TABLE:{bool keep=existing(vm,target,OT_TABLE);if(reused)*reused=keep;
            if(!keep)sq_newtable(vm);entries(vm,false);break;}
        // Retail SaveTable emits method tags without a payload; LoadTableEx
        // leaves the destination's live script methods in place.
        case OT_CLOSURE:case OT_NATIVECLOSURE:sq_pushnull(vm);break;
        // Retail54c680 leaves the initialized null object for unknown tags.
        default:sq_pushnull(vm);return OT_NULL;
        }
        return type;
    }
};
uint32_t file_word(FILE* file) {
    unsigned char data[4];if(std::fread(data,1,4,file)!=4)throw std::runtime_error("Truncated replay");
    return uint32_t(data[0])|uint32_t(data[1])<<8|uint32_t(data[2])<<16|uint32_t(data[3])<<24;
}
Bytes file_block(FILE* file) {
    const uint32_t packed=file_word(file),size=file_word(file);Bytes input(packed),output(size);
    if(std::fread(input.data(),1,packed,file)!=packed)throw std::runtime_error("Truncated replay block");
    z_stream stream={};stream.next_in=input.data();stream.avail_in=packed;
    stream.next_out=output.data();stream.avail_out=size;
    if(inflateInit(&stream)!=Z_OK)throw std::runtime_error("Replay inflater failed");
    // Retail4715eb/568eaa ignore433060's return: complete payloads survive
    // bad/missing checksum bytes. Preserve the declared zero-filled buffer.
    inflate(&stream,Z_NO_FLUSH);inflateEnd(&stream);
    return output;
}
void replay_header(HSQUIRRELVM vm,FILE* file,unsigned version) {
    char magic[5];if(std::fread(magic,1,5,file)!=5 || std::memcmp(magic,"TFRP\0",5) || file_word(file)!=version)
        throw std::runtime_error("Unsupported replay header");
    const unsigned section=file_word(file);long begin=std::ftell(file);Bytes raw=file_block(file);
    const auto consumed=uint32_t(std::ftell(file)-begin);
    // Retail5692a0 buffers the whole declared section; the inner block may
    // leave suffix bytes. Full Load starts its track count after that section.
    if(consumed>section || std::fseek(file,long(section-consumed),SEEK_CUR))throw std::runtime_error("Invalid replay header section");
    TableReader reader(raw);sq_newtable(vm);reader.entries(vm,false);
}
SQInteger header(HSQUIRRELVM vm) {
    const SQInteger top=sq_gettop(vm);const SQChar* path;SQInteger version;sq_getstring(vm,2,&path);sq_getinteger(vm,3,&version);
    FILE* file=std::fopen(path,"rb");
    if(file)try{replay_header(vm,file,unsigned(version));std::fclose(file);return 1;}
        catch(const std::exception&){std::fclose(file);sq_settop(vm,top);}
    sq_pushnull(vm);return 1;
}
void field(HSQUIRRELVM vm,const char* name,const std::string& text) {
    sq_pushstring(vm,name,-1);sq_pushstring(vm,text.c_str(),SQInteger(text.size()));sq_newslot(vm,-3,SQFalse);
}
std::wstring wide_path(const std::string& path) {
    const int count=MultiByteToWideChar(CP_ACP,0,path.data(),int(path.size()),nullptr,0);
    std::wstring result(count,L'\0');MultiByteToWideChar(CP_ACP,0,path.data(),int(path.size()),&result[0],count);return result;
}
std::string ansi_path(const std::wstring& path) {
    const int count=WideCharToMultiByte(CP_ACP,0,path.data(),int(path.size()),nullptr,0,nullptr,nullptr);
    std::string result(count,'\0');WideCharToMultiByte(CP_ACP,0,path.data(),int(path.size()),&result[0],count,nullptr,nullptr);return result;
}
void enum_directory(HSQUIRRELVM vm,const std::wstring& path) {
    sq_newarray(vm,0);WIN32_FIND_DATAW entry;HANDLE search=FindFirstFileW((path+L"/*").c_str(),&entry);
    if(search==INVALID_HANDLE_VALUE)return;
    do {
        if(!std::wcscmp(entry.cFileName,L".") || !std::wcscmp(entry.cFileName,L".."))continue;
        const bool directory=(entry.dwFileAttributes&FILE_ATTRIBUTE_DIRECTORY)!=0;
        const std::wstring child=path+L"/"+entry.cFileName;
        // Keep the Unicode traversal path even when the original ANSI script
        // name loses characters. Children are enumerated before that boundary.
        sq_newtable(vm);field(vm,"name",ansi_path(entry.cFileName));field(vm,"path",ansi_path(child));
        sq_pushstring(vm,"is_directory",-1);sq_pushbool(vm,directory?SQTrue:SQFalse);sq_newslot(vm,-3,SQFalse);
        if(directory){sq_pushstring(vm,"child",-1);enum_directory(vm,child);sq_newslot(vm,-3,SQFalse);}
        sq_arrayappend(vm,-2);
    }while(FindNextFileW(search,&entry));
    FindClose(search);
}
SQInteger enum_files(HSQUIRRELVM vm) {const SQChar* path;sq_getstring(vm,2,&path);enum_directory(vm,wide_path(path));return 1;}
SQInteger enum_replay_headers(HSQUIRRELVM vm) {
    // Retail471390 appends into the caller's array, with each header's
    // filename set to its basename. It does not recurse or return a new tree.
    if(sq_gettype(vm,5)!=OT_ARRAY)return 0;
    const SQChar* path;sq_getstring(vm,2,&path);SQInteger version;sq_getinteger(vm,4,&version);
    const SQChar* filter=nullptr;
    if(sq_gettype(vm,3)==OT_STRING)sq_getstring(vm,3,&filter);
    try {
        std::wregex expression;if(filter)expression=std::wregex(wide_path(filter));
        WIN32_FIND_DATAW entry;const auto directory=wide_path(path);
        HANDLE search=FindFirstFileW((directory+L"/*").c_str(),&entry);
        if(search==INVALID_HANDLE_VALUE)return 0;
        do {
            if(entry.dwFileAttributes&FILE_ATTRIBUTE_DIRECTORY)continue;
            if(filter && !std::regex_match(entry.cFileName,expression))continue;
            const auto filename=ansi_path(entry.cFileName),full=std::string(path)+"/"+filename;
            FILE* file=std::fopen(full.c_str(),"rb");if(!file)continue;
            const SQInteger top=sq_gettop(vm);
            try {replay_header(vm,file,unsigned(version));}
            catch(const std::exception&){std::fclose(file);sq_settop(vm,top);continue;}
            std::fclose(file);field(vm,"filename",filename);sq_arrayappend(vm,5);
        }while(FindNextFileW(search,&entry));
        FindClose(search);return 0;
    }catch(const std::regex_error& e){return sq_throwerror(vm,e.what());}
}
SQInteger load_table(HSQUIRRELVM vm) {
    const SQInteger top=sq_gettop(vm);const SQChar* path;sq_getstring(vm,2,&path);
    FILE* file=std::fopen(path,"rb");if(!file){sq_pushbool(vm,SQFalse);return 1;}
    try {
        std::fseek(file,0,SEEK_END);long size=std::ftell(file);std::rewind(file);
        if(size<0){std::fclose(file);file=nullptr;throw std::runtime_error("Unreadable savedata file");}
        // Retail54cde0 supplies the declared compressed length to433060;
        // file, deflate and decoded-table suffixes do not invalidate a table.
        uint32_t declared=0;std::fread(&declared,1,4,file);
        const auto available=size>4?uint32_t(size-4):0;
        Bytes packed(declared<available?declared:available);
        bool ok=std::fread(packed.data(),1,packed.size(),file)==packed.size();std::fclose(file);file=nullptr;
        if(!ok)throw std::runtime_error("Truncated savedata file");
        z_stream stream={};stream.next_in=packed.data();stream.avail_in=uInt(packed.size());
        if(inflateInit(&stream)!=Z_OK)throw std::runtime_error("Savedata inflater failed");
        // Retail54ceae supplies a zero-initialized0xfa000-byte decoded buffer.
        // Missing table bytes therefore read as zero; unknown key tags end it.
        Bytes raw(0xfa000);stream.next_out=raw.data();stream.avail_out=uInt(raw.size());
        inflate(&stream,Z_NO_FLUSH);
        // Retail54cf20 ignores433060's result and reads the bytes it produced,
        // including a complete table followed by a bad/missing zlib checksum.
        inflateEnd(&stream);
        // Preserve nested tables, arrays and their live references as retail
        // does; loading an older file must retain fields it never serialized.
        TableReader reader(raw);sq_push(vm,3);reader.entries(vm,false);
        sq_pop(vm,1);sq_pushbool(vm,SQTrue);return 1;
    }catch(const std::exception&) {if(file)std::fclose(file);sq_settop(vm,top);sq_pushbool(vm,SQFalse);return 1;}
}
SQInteger save_table(HSQUIRRELVM vm) {
    try {
        const SQChar* path;sq_getstring(vm,2,&path);Bytes raw;table(vm,3,raw,true);
        Bytes compressed=block(raw),out;word(out,uint32_t(compressed.size()-8));out.insert(out.end(),compressed.begin()+8,compressed.end());
        FILE* file=std::fopen(path,"wb");if(!file){sq_pushbool(vm,SQFalse);return 1;}
        bool written=std::fwrite(out.data(),1,out.size(),file)==out.size();int closed=std::fclose(file);sq_pushbool(vm,written && !closed?SQTrue:SQFalse);return 1;
    }catch(const std::exception& e){return sq_throwerror(vm,e.what());}
}
RecorderHandle& recorder_handle(HSQUIRRELVM vm) {
    SQUserPointer p=nullptr,type=nullptr;
    if(SQ_FAILED(sq_getuserdata(vm,2,&p,&type)) || type!=&tag)throw std::runtime_error("Invalid replay recorder");
    return *static_cast<RecorderHandle*>(p);
}
Recorder& recorder(HSQUIRRELVM vm){return *recorder_handle(vm);}
SQInteger release(SQUserPointer p,SQInteger){static_cast<RecorderHandle*>(p)->~RecorderHandle();return 0;}
SQInteger create(HSQUIRRELVM vm) {
    new(sq_newuserdata(vm,sizeof(RecorderHandle)))RecorderHandle(std::make_shared<Recorder>());sq_settypetag(vm,-1,&tag);sq_setreleasehook(vm,-1,release);return 1;
}
SQInteger set_device(HSQUIRRELVM vm) {
    try{auto& r=recorder(vm);SQInteger slot;sq_getinteger(vm,3,&slot);
        if(slot<0)throw std::runtime_error("Invalid replay device slot");
        auto device=sq_gettype(vm,4)==OT_NULL?std::shared_ptr<th155::NativePlayerInput>():native_player_input_handle(vm,4);
        // Retail569450 materializes the recorder entry when binding a device.
        if(size_t(slot)>=r.tracks.size())r.tracks.resize(size_t(slot)+1);
        if(size_t(slot)>=r.devices.size())r.devices.resize(size_t(slot)+1);
        r.devices[slot]=device;return 0;
    }catch(const std::exception& e){return sq_throwerror(vm,e.what());}
}
SQInteger reset_device(HSQUIRRELVM vm) {
    try{auto& r=recorder(vm);SQInteger slot;sq_getinteger(vm,3,&slot);
        // Retail569530 resets only this device's update dispatch. It retains
        // the track,device reference and current input counters.
        if(slot>=0 && size_t(slot)<r.devices.size() && r.devices[slot]){
            r.devices[slot]->replay_read=nullptr;
            r.devices[slot]->replay_record=nullptr;
        }
        return 0;
    }catch(const std::exception& e){return sq_throwerror(vm,e.what());}
}
SQInteger load(HSQUIRRELVM vm) {
    const SQInteger top=sq_gettop(vm);FILE* file=nullptr;
    try {
        auto& r=recorder(vm);const SQChar* path;SQInteger version;sq_getstring(vm,3,&path);sq_getinteger(vm,4,&version);
        file=std::fopen(path,"rb");if(!file)throw std::runtime_error("Cannot open replay");
        replay_header(vm,file,unsigned(version));const unsigned count=file_word(file);std::vector<Track> tracks(count);
        for(auto& track:tracks){Bytes raw=file_block(file);if(raw.size()%2)throw std::runtime_error("Invalid replay track");
            track.words.reserve(raw.size()/2);for(size_t i=0;i<raw.size();i+=2)track.words.push_back(uint16_t(raw[i])|uint16_t(raw[i+1])<<8);}
        std::fclose(file);file=nullptr;r.tracks=std::move(tracks);return 1;
    }catch(const std::exception&){if(file)std::fclose(file);sq_settop(vm,top);sq_pushnull(vm);return 1;}
}
SQInteger begin_play(HSQUIRRELVM vm) {
    try {auto& r=recorder(vm);SQInteger slot;sq_getinteger(vm,3,&slot);
        // Retail569560 ignores slots absent from the loaded track vector.
        // The browser still requests both player slots for a one-track file.
        if(size_t(slot)>=r.tracks.size())return 0;
        auto& track=r.tracks[size_t(slot)];
        track.playing=true;track.recording=false;track.cursor=track.active=0;
        if(size_t(slot)<r.devices.size() && r.devices[slot]){
            auto device=r.devices[slot];device->clear();device->replay_record=nullptr;
            std::weak_ptr<Recorder> owner=recorder_handle(vm);
            device->replay_read=[owner,slot](th155::NativePlayerInputData& data){
                auto source=owner.lock();if(!source)return false;
                auto& t=source->tracks.at(size_t(slot));
                if(t.cursor<t.words.size()){unsigned word=t.words[t.cursor++];if(word)++t.active;th155::native_replay_decode(data,word);}
                return true;
            };
        }
        return 0;
    }catch(const std::exception& e){return sq_throwerror(vm,e.what());}
}
SQInteger next(HSQUIRRELVM vm) {
    try {auto& r=recorder(vm);sq_newarray(vm,0);
        for(auto& track:r.tracks){int value=track.playing && track.cursor<track.words.size()?track.words[track.cursor++]:0;
            sq_pushinteger(vm,value);sq_arrayappend(vm,-2);}return 1;
    }catch(const std::exception& e){return sq_throwerror(vm,e.what());}
}
SQInteger finished(HSQUIRRELVM vm) {
    try{auto& r=recorder(vm);SQInteger slot;sq_getinteger(vm,3,&slot);const auto& track=r.tracks.at(size_t(slot));
        sq_pushbool(vm,track.cursor>=track.words.size()?SQTrue:SQFalse);return 1;
    }catch(const std::exception& e){return sq_throwerror(vm,e.what());}
}
SQInteger begin(HSQUIRRELVM vm) {
    try {
        auto& r=recorder(vm);SQInteger slot;sq_getinteger(vm,3,&slot);
        // Retail569590 ignores slots that SetDevice has not created.
        if(size_t(slot)>=r.tracks.size())return 0;
        auto& track=r.tracks[slot];track.recording=true;track.playing=false;track.words.clear();track.cursor=track.active=0;
        if(size_t(slot)<r.devices.size() && r.devices[slot]){
            auto device=r.devices[slot];device->clear();device->replay_read=nullptr;
            std::weak_ptr<Recorder> owner=recorder_handle(vm);
            device->replay_record=[owner,slot](const th155::NativePlayerInputData& data){
                if(auto target=owner.lock())target->tracks.at(size_t(slot)).words.push_back(uint16_t(th155::native_replay_encode(data)));
            };
        }
        return 0;
    }catch(const std::exception& e){return sq_throwerror(vm,e.what());}
}
SQInteger prime(HSQUIRRELVM vm) {
    try {
        auto& r=recorder(vm);SQInteger count;sq_getinteger(vm,3,&count);
        if(count<0)throw std::runtime_error("Invalid replay entry count");
        for(auto& t:r.tracks){if(!t.words.empty())throw std::runtime_error("Replay entry already recorded");t.words.resize(size_t(count),0);}
        return 0;
    }catch(const std::exception& e){return sq_throwerror(vm,e.what());}
}
SQInteger append(HSQUIRRELVM vm) {
    try {
        auto& r=recorder(vm);SQInteger slot,mask;sq_getinteger(vm,3,&slot);sq_getinteger(vm,4,&mask);
        if(slot<0 || size_t(slot)>=r.tracks.size() || mask<0 || mask>65535)throw std::runtime_error("Invalid replay input sample");
        auto& t=r.tracks[slot];if(t.recording)t.words.push_back(uint16_t(mask));return 0;
    }catch(const std::exception& e){return sq_throwerror(vm,e.what());}
}
SQInteger frames(HSQUIRRELVM vm) {
    try {auto& r=recorder(vm);sq_newarray(vm,0);for(auto& t:r.tracks){sq_pushinteger(vm,SQInteger(t.words.size()));sq_arrayappend(vm,-2);}return 1;}
    catch(const std::exception& e){return sq_throwerror(vm,e.what());}
}
SQInteger snapshot(HSQUIRRELVM vm) {
    try{sq_newarray(vm,0);for(const auto& t:recorder(vm).tracks){sq_newarray(vm,0);
        for(size_t value:{t.cursor,t.words.size(),t.active}){sq_pushinteger(vm,SQInteger(value));sq_arrayappend(vm,-2);}sq_arrayappend(vm,-2);}return 1;
    }catch(const std::exception& e){return sq_throwerror(vm,e.what());}
}
SQInteger save(HSQUIRRELVM vm) {
    try {
        auto& r=recorder(vm);const SQChar* path;SQInteger version;sq_getstring(vm,3,&path);sq_getinteger(vm,4,&version);
        Bytes meta;table(vm,5,meta);Bytes compressed=block(meta),out={'T','F','R','P',0};
        word(out,uint32_t(version));word(out,uint32_t(compressed.size()));out.insert(out.end(),compressed.begin(),compressed.end());word(out,uint32_t(r.tracks.size()));
        for(auto& t:r.tracks){Bytes raw;raw.reserve(t.words.size()*2);for(auto n:t.words){raw.push_back(static_cast<unsigned char>(n));raw.push_back(static_cast<unsigned char>(n>>8));}compressed=block(raw);out.insert(out.end(),compressed.begin(),compressed.end());}
        // Retail568f60 returns false when fopen_s cannot open the target.
        FILE* f=std::fopen(path,"wb");if(!f){sq_pushbool(vm,SQFalse);return 1;}
        bool ok=std::fwrite(out.data(),1,out.size(),f)==out.size();int closed=std::fclose(f);
        if(!ok || closed)throw std::runtime_error("Replay file write failed");
        sq_pushbool(vm,SQTrue);return 1;
    }catch(const std::exception& e){return sq_throwerror(vm,e.what());}
}
SQInteger readable(HSQUIRRELVM vm) {const SQChar* path;sq_getstring(vm,2,&path);FILE* f=std::fopen(path,"rb");if(f)std::fclose(f);sq_pushbool(vm,f?SQTrue:SQFalse);return 1;}
SQInteger mkdir(HSQUIRRELVM vm) {const SQChar* path;sq_getstring(vm,2,&path);sq_pushbool(vm,_mkdir(path)==0?SQTrue:SQFalse);return 1;}
void method(HSQUIRRELVM vm,const char* name,SQFUNCTION f,SQInteger count,const char* types) {
    sq_pushstring(vm,name,-1);sq_newclosure(vm,f,0);sq_setparamscheck(vm,count,types);sq_setnativeclosurename(vm,-1,name);sq_newslot(vm,-3,SQFalse);
}
}
void register_api(HSQUIRRELVM vm) {
    sq_pushstring(vm,"NativeReplayHost",-1);sq_newtable(vm);
    method(vm,"Create",create,1,".");method(vm,"Begin",begin,3,".ui");method(vm,"Prime",prime,3,".ui");
    method(vm,"SetDevice",set_device,4,".ui.");method(vm,"Snapshot",snapshot,2,".u");
    method(vm,"ResetDevice",reset_device,3,".ui");
    method(vm,"Append",append,4,".uii");method(vm,"Frames",frames,2,".u");method(vm,"Save",save,5,".usit");
    method(vm,"Header",header,3,".si");method(vm,"EnumFile",enum_files,2,".s");method(vm,"Load",load,4,".usi");
    method(vm,"EnumReplayHeaders",enum_replay_headers,5,".s.i.");
    method(vm,"BeginPlay",begin_play,3,".ui");method(vm,"Next",next,2,".u");method(vm,"IsFinished",finished,3,".ui");
    method(vm,"Readable",readable,2,".s");method(vm,"CreateDirectory",mkdir,2,".s");sq_newslot(vm,-3,SQFalse);
    sq_pushstring(vm,"NativeTableHost",-1);sq_newtable(vm);
    method(vm,"Load",load_table,4,".stb");method(vm,"Save",save_table,3,".st");sq_newslot(vm,-3,SQFalse);
}
}
