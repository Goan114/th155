// Original LoadCSV text parser/trim/row conversion;host I/O,heap and VM writes.
#include "retail_image.h"
#include <memory>
#include <set>
#include <string>
#include <cstdlib>
#include <cstring>
struct Value{enum Kind{Empty,Integer,String,Array}kind=Empty;int number=0;std::string text;std::shared_ptr<std::vector<Value>> array;};
struct VM{std::vector<Value> stack;};
static std::string input;
static std::set<void*> allocations;
static unsigned allocated=0,freed=0;
static void* __cdecl allocate(size_t n){auto p=std::malloc(n?n:1);if(!p)std::abort();allocations.insert(p);++allocated;return p;}
static void __cdecl deallocate(void* p){if(!p)return;if(!allocations.erase(p)){std::fprintf(stderr,"untracked original free %p\n",p);std::abort();}std::free(p);++freed;}
static void* __cdecl copy(void* a,const void* b,size_t n){return std::memmove(a,b,n);}
static void* __cdecl fill(void* a,int c,size_t n){return std::memset(a,c,n);}
static int __cdecl get_string(VM*,int,const char** out){*out="fixture.pl";return 0;}
static void __cdecl new_array(VM* v,int n){Value x;x.kind=Value::Array;x.array=std::make_shared<std::vector<Value>>(n);v->stack.push_back(x);}
static void __cdecl push_integer(VM* v,int n){Value x;x.kind=Value::Integer;x.number=n;v->stack.push_back(x);}
static void __cdecl push_string(VM* v,const char* p,int n){Value x;x.kind=Value::String;x.text.assign(p,n<0?std::strlen(p):n);v->stack.push_back(x);}
static void __cdecl push_null(VM* v){v->stack.emplace_back();}
static int __cdecl raw_set(VM* v,int at){const auto index=int(v->stack.size())+at;const int key=v->stack.at(v->stack.size()-2).number;auto value=std::move(v->stack.back());v->stack.resize(v->stack.size()-2);v->stack.at(index).array->at(key)=std::move(value);return 0;}
static bool __fastcall load_text(void* self,void*,const char*){
    reinterpret_cast<void(__thiscall*)(void*,const char*)>(retail+0x152a30)(self,input.c_str());
    reinterpret_cast<void(__thiscall*)(void*)>(retail+0x152d40)(self);
    reinterpret_cast<void(__thiscall*)(void*)>(retail+0x153120)(self);return true;
}
static void jump(unsigned address,void* target){auto p=retail+address-0x400000;p[0]=0xe9;*reinterpret_cast<int*>(p+1)=static_cast<unsigned char*>(target)-(p+5);}
static unsigned read_word(FILE* f){unsigned n;if(std::fread(&n,4,1,f)!=1)std::abort();return n;}
static void write_word(FILE* f,unsigned n){std::fwrite(&n,4,1,f);}
int main(int argc,char**argv){
    if(argc!=4||!map_retail(argv[1]))return 2;static_assert(_MSC_FULL_VER==190024210,"Original compiler required");
    jump(0x6e15ab,reinterpret_cast<void*>(allocate));jump(0x6e1dfe,reinterpret_cast<void*>(allocate));jump(0x6e1930,reinterpret_cast<void*>(deallocate));jump(0x6fa7a0,reinterpret_cast<void*>(copy));jump(0x6fad20,reinterpret_cast<void*>(fill));
    jump(0x583360,reinterpret_cast<void*>(get_string));jump(0x5837a0,reinterpret_cast<void*>(new_array));jump(0x584370,reinterpret_cast<void*>(push_integer));jump(0x5844b0,reinterpret_cast<void*>(push_string));jump(0x5843e0,reinterpret_cast<void*>(push_null));jump(0x584970,reinterpret_cast<void*>(raw_set));jump(0x5524f0,reinterpret_cast<void*>(load_text));
    FILE* cases=std::fopen(argv[2],"rb");FILE* output=std::fopen(argv[3],"wb");if(!cases||!output)return 2;char magic[8];if(std::fread(magic,1,8,cases)!=8||std::memcmp(magic,"TH155CSV",8))return 2;
    unsigned count=read_word(cases),rows=0,cells=0,bytes=0;std::fwrite("TH155ROW",1,8,output);write_word(output,count);
    for(unsigned n=0;n<count;++n){unsigned length=read_word(cases);input.resize(length);if(std::fread(&input[0],1,length,cases)!=length)return 2;VM vm;
        const auto result=reinterpret_cast<int(__cdecl*)(VM*)>(retail+0x14ae60)(&vm);if(result!=1 || vm.stack.size()!=1 || vm.stack[0].kind!=Value::Array)return 3;
        const auto& table=*vm.stack[0].array;rows+=unsigned(table.size());write_word(output,unsigned(table.size()));
        for(const auto& row:table){if(row.kind!=Value::Array)return 3;const auto& values=*row.array;cells+=unsigned(values.size());write_word(output,unsigned(values.size()));
            for(const auto& value:values){if(value.kind!=Value::String)return 3;bytes+=unsigned(value.text.size());write_word(output,unsigned(value.text.size()));std::fwrite(value.text.data(),1,value.text.size(),output);}}
        if(!allocations.empty()){std::fprintf(stderr,"original parser fixture retained%u allocations after case%u\n",unsigned(allocations.size()),n);return 4;}
    }
    std::fclose(cases);std::fclose(output);std::printf("{\"executed\":true,\"cases\":%u,\"rows\":%u,\"cells\":%u,\"cell_bytes\":%u,\"allocations\":%u,\"frees\":%u,\"scope\":\"Original552a30 text parser,552d40 trim,553120 iterator and54ae60 nested row conversion;host memory/file input and recording VM write hooks,not original resource I/O or full Squirrel VM\"}\n",count,rows,cells,bytes,allocated,freed);return 0;
}
