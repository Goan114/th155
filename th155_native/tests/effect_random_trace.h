// Observational only, compiled solely into the RNG diagnostic executable.
// Forward the production generator and preserve parallel dispatch/results.
#ifndef TH155_TEST_EFFECT_RANDOM_TRACE_H
#define TH155_TEST_EFFECT_RANDOM_TRACE_H
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <map>
#include <intrin.h>
namespace EffectTrace {
struct Context {unsigned root,stage,point,slot,age,phase;};
struct Row {unsigned serial,frame,thread,root,stage,point,slot,age,phase,generator,index,cursor,low,high,caller;};
static const unsigned capacity=262144;
struct State {
    std::atomic<unsigned> count,frame;
    unsigned seed,generators,nextRoot;
    Row rows[capacity];std::map<void*,Context> owners;
    State():count(0),frame(0),seed(0),generators(0),nextRoot(0){}
};
inline State& state(){static State value;return value;}
inline Context& context(){static thread_local Context value={0,0,0,0xffffffff,0,0};return value;}
struct Scope {
    Context previous;
    Scope(unsigned root,unsigned stage,unsigned point=0,unsigned slot=0xffffffff,unsigned age=0,unsigned phase=0):previous(context()){
        context()={root,stage,point,slot,age,phase};
    }
    ~Scope(){context()=previous;}
};
inline unsigned root(void* pointer){auto at=state().owners.find(pointer);return at==state().owners.end()?0:at->second.root;}
inline unsigned new_root(){return ++state().nextRoot;}
inline void owner(void* pointer,unsigned root){state().owners[pointer]={root,0,unsigned(pointer),0xffffffff,0,0};}
inline void forget(void* pointer){state().owners.erase(pointer);}
inline unsigned reserve(){return state().count.fetch_add(1);}
inline void record(unsigned serial,unsigned generator,unsigned index,unsigned cursor,uint64_t value,unsigned caller){
    if(serial>=capacity)return;const auto& c=context();
    state().rows[serial]={serial,state().frame.load(),GetCurrentThreadId(),c.root,c.stage,c.point,c.slot,c.age,c.phase,generator,index,cursor,unsigned(value),unsigned(value>>32),caller};
}
inline bool save(const char* path){
    if(!path)return false;FILE* file=nullptr;if(fopen_s(&file,path,"wb"))return false;auto& s=state();
    unsigned count=s.count.load(),header[]={count,unsigned(sizeof(Row)),count>capacity,s.seed,s.generators,s.frame.load()};
    bool ok=std::fwrite("TH155NRT",1,8,file)==8 && std::fwrite(header,4,6,file)==6 &&
        std::fwrite(s.rows,sizeof(Row),(std::min)(count,capacity),file)==(std::min)(count,capacity);
    return std::fclose(file)==0 && ok;
}
}
#endif
