// Effect-only generator reconstructed from retail 0x4e9a40, 0x4e9b10 and 0x4e9bd0.
// This stream is separate from Squirrel's Win32 CRT rand().
#ifndef TH155_EFFECT_RANDOM_H
#define TH155_EFFECT_RANDOM_H

#include <stdint.h>
#include <vector>
#include <atomic>
#include <memory>
#include <mutex>
#include <algorithm>
#ifdef _WIN32
#include <windows.h>
#include <system_error>
#endif

class EffectGenerator {
    uint32_t state_[624];
    unsigned index_;

    void regenerate() {
        static const uint32_t mask[4] = {0xdfffffefu,0xddfecb7fu,0xbffaffffu,0xbffffff6u};
        uint32_t previous[4], last[4];
        for (unsigned j=0;j<4;++j) {previous[j]=state_[616+j];last[j]=state_[620+j];}
        for (unsigned i=0;i<156;++i) {
            uint32_t a[4], result[4];
            for (unsigned j=0;j<4;++j) a[j]=state_[4*i+j];
            for (unsigned j=0;j<4;++j) {
                uint32_t left=(a[j]<<8) | (j ? a[j-1]>>24 : 0);
                uint32_t right=(previous[j]>>8) | (j<3 ? previous[j+1]<<24 : 0);
                result[j]=a[j]^left^right^(last[j]<<18)^((state_[4*((i+122)%156)+j]>>11)&mask[j]);
            }
            for (unsigned j=0;j<4;++j) {state_[4*i+j]=result[j];previous[j]=last[j];last[j]=result[j];}
        }
        index_=0;
    }

public:
    EffectGenerator() {seed(1);}

    void seed(uint32_t value) {
        state_[0]=value;
        for (unsigned i=1;i<624;++i)
            state_[i]=1812433253u*(state_[i-1]^(state_[i-1]>>30))+i;
        uint32_t parity=(state_[0]&1u)^(state_[3]&0x13c9e684u);
        for (unsigned shift=16;shift;shift>>=1) parity^=parity>>shift;
        if (!(parity&1u)) state_[0]^=1u;
        index_=624;
    }

    uint64_t next() {
        if (index_>=624) regenerate();
        uint64_t result=uint64_t(state_[index_]) | (uint64_t(state_[index_+1])<<32);
        index_+=2;
        return result;
    }
};

#ifdef TH155_TEST_EFFECT_TRACE
#include "../tests/effect_random_trace.h"
#endif

#ifdef TH155_TEST_EFFECT_SCHEDULE
#include "../tests/effect_random_schedule.h"
#endif

#ifdef _WIN32
// Retail slots use a separate Win32 kernel mutex for each generator
// (pool constructor 4e95b0..4e9733, integer/float calls 4e9836..4e99ce).
class EffectGeneratorMutex {
    HANDLE handle_;
public:
    EffectGeneratorMutex():handle_(CreateMutexA(nullptr,FALSE,nullptr)) {
        if(!handle_)throw std::system_error(GetLastError(),std::system_category(),"effect random mutex creation");
    }
    ~EffectGeneratorMutex(){CloseHandle(handle_);}
    void lock(){WaitForSingleObject(handle_,INFINITE);}
    void unlock(){ReleaseMutex(handle_);}
    EffectGeneratorMutex(const EffectGeneratorMutex&)=delete;
    EffectGeneratorMutex& operator=(const EffectGeneratorMutex&)=delete;
};
#else
typedef std::mutex EffectGeneratorMutex;
#endif

class EffectRandomPool {
    std::vector<EffectGenerator> generators_;
    std::vector<std::unique_ptr<EffectGeneratorMutex>> locks_;
    std::atomic<unsigned char> cursor_;
    template<class Convert> auto draw(Convert convert)->decltype(convert(uint64_t())) {
#ifdef TH155_TEST_EFFECT_SCHEDULE
        if(EffectSchedule::state().enabled){
            uint64_t value=EffectSchedule::next(generators_);cursor_=static_cast<unsigned char>(EffectSchedule::state().lastGenerator);return convert(value);
        }
#endif
        // Retail 4e9842..4e9868 loads/increments, exchanges the byte, then
        // reloads it before locking that generator. Preserve this ordering;
        // a single fetch_add would change concurrent generator selection.
        const unsigned char next=static_cast<unsigned char>((cursor_.load()+1)%generators_.size());
        cursor_.exchange(next);
        const unsigned index=cursor_.load();
        std::lock_guard<EffectGeneratorMutex> lock(*locks_[index]);
        // Retail releases the mutex after remainder/range conversion
        // (integer 4e98df, float 4e99c8), not immediately after SFMT.next().
        #ifdef TH155_TEST_EFFECT_TRACE
        unsigned before;memcpy(&before,reinterpret_cast<const char*>(&generators_[index])+2496,4);
        const unsigned serial=EffectTrace::reserve();const uint64_t value=generators_[index].next();
        EffectTrace::record(serial,index,before,cursor_.load(),value,unsigned(_ReturnAddress()));
        return convert(value);
#else
        return convert(generators_[index].next());
#endif
    }
public:
    EffectRandomPool():cursor_(0) {}
    void clear() {generators_.clear();locks_.clear();cursor_=0;}
    void configure(uint32_t seed,unsigned count) {
#ifdef TH155_TEST_EFFECT_TRACE
        EffectTrace::state().seed=seed;EffectTrace::state().generators=count;
#endif
        generators_.resize(count);
        locks_.clear();for(unsigned i=0;i<count;++i)locks_.emplace_back(new EffectGeneratorMutex);
        for (unsigned i=0;i<count;++i) generators_[i].seed(seed*uint32_t(i+1));
        cursor_=0;
    }
    bool configured() const {return !generators_.empty();}
    unsigned cursor() const {return cursor_.load();}
    uint64_t nextRaw() {return draw([](uint64_t value){return value;});}
    unsigned next16() {return draw([](uint64_t value){return unsigned(value%65535u);});}
    float uniform(float low,float high) {
        return draw([=](uint64_t value){
            float unit=float(unsigned(value%65535u))/65535.0f;
            float range=high-low;
            float scaled=unit*range;
            return scaled+low;
        });
    }
    int integer(int low,int high) {
        // Retail integer conversion uses a double factor 1/65536, then truncates.
        return draw([=](uint64_t value){
            double span=double(uint32_t(high)-uint32_t(low))+1.0;
            return int(int64_t(low)+int64_t(double(unsigned(value%65535u))*span*(1.0/65536.0)));
        });
    }
};
#endif
