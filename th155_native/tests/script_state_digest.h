#ifndef TH155_SCRIPT_STATE_DIGEST_H
#define TH155_SCRIPT_STATE_DIGEST_H
#include <algorithm>
#include <cstdio>
#include <string>
#include <vector>
namespace ScriptStateAudit {
#ifndef TH155_AUDIT_DETAIL_BEGIN
#define TH155_AUDIT_DETAIL_BEGIN 0
#define TH155_AUDIT_DETAIL_END 0
#endif
#ifndef TH155_AUDIT_WATCH_FIELD
#define TH155_AUDIT_WATCH_FIELD(name) false
#endif
using Word=unsigned;
struct Field {std::string name;Word index;};
inline bool adapter_table(const std::string& name,Word type){return type==0x0a000020 && (name=="__getTable" || name=="__setTable" || name=="_staticTable");}
struct Hash {
    unsigned long long value=14695981039346656037ULL;
    void byte(unsigned b){value=(value^(b&255))*1099511628211ULL;}
    void word(Word n){for(unsigned i=0;i<4;++i)byte(n>>(i*8));}
    void name(const std::string& n){word(Word(n.size()));for(unsigned char b:n)byte(b);}
};
inline void sort(std::vector<Field>& fields){std::sort(fields.begin(),fields.end(),[](const Field& a,const Field& b){return a.name<b.name;});}
inline unsigned long long schema(const std::vector<Field>& fields){Hash h;for(const auto& f:fields)h.name(f.name);return h.value;}
inline void print_schema(FILE* out,const std::vector<Field>& fields){
    std::fprintf(out,"AUDIT_SCHEMA %016llx %u",schema(fields),unsigned(fields.size()));
    for(const auto& f:fields){std::fputc(' ',out);for(unsigned char b:f.name)std::fprintf(out,"%02x",unsigned(b));}std::fputc('\n',out);
}
#ifndef TH155_AUDIT_ARRAY_FIELDS
#define TH155_AUDIT_ARRAY_FIELDS {nullptr}
#endif
inline bool primitive(Word type){return type==0x05000002 || type==0x05000004 || type==0x01000008 || type==0x01000001;}
struct ArrayChildState {Word attached=0,motion=0,take=0,key=0,x=0,y=0;std::vector<std::pair<Word,Word>> fields;};
inline void print_array_child(FILE* out,int count,unsigned side,unsigned role,unsigned id,const ArrayChildState& s){
    std::fprintf(out,"AUDIT_ARRAY_CHILD %d %u %u %u %u %u %u %u %08x %08x",count,side,role,id,s.attached,s.motion,s.take,s.key,s.x,s.y);
    for(const auto& value:s.fields)std::fprintf(out," %08x:%08x",value.first,value.second);std::fputc('\n',out);
}
struct Values {
    Hash hash;unsigned numeric=0,nulls=0,opaque=0;
    FILE* detail;int count;unsigned side,role;
    Values(FILE* out=nullptr,int c=0,unsigned s=0,unsigned r=0):detail(out),count(c),side(s),role(r){}
    void field(const std::string& name,Word type,Word bits){
        if(type==0x05000002 || type==0x05000004 || type==0x01000008)++numeric;
        else if(type==0x01000001){++nulls;bits=0;}
        else{++opaque;type=0xffffffff;bits=0;}
        if(detail && TH155_AUDIT_WATCH_FIELD(name)){
            std::fprintf(detail,"AUDIT_WATCH %d %u %u ",count,side,role);for(unsigned char b:name)std::fprintf(detail,"%02x",unsigned(b));std::fprintf(detail," %08x %08x\n",type,bits);
        }
        if(detail && TH155_AUDIT_DETAIL_BEGIN>0 && count>=TH155_AUDIT_DETAIL_BEGIN && count<=TH155_AUDIT_DETAIL_END){
            std::fprintf(detail,"AUDIT_DETAIL %d %u %u ",count,side,role);for(unsigned char b:name)std::fprintf(detail,"%02x",unsigned(b));std::fprintf(detail," %08x %08x\n",type,bits);
        }
        hash.name(name);hash.word(type);hash.word(bits);
    }
    void print(FILE* out,int count,unsigned side,unsigned role,const std::vector<Field>& fields)const{
        std::fprintf(out,"AUDIT %d %u %u %u %u %u %u %016llx %016llx\n",count,side,role,unsigned(fields.size()),numeric,nulls,opaque,hash.value,schema(fields));
    }
};
}
#endif
