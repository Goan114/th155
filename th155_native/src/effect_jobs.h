// Retail 4e5cd0/4e8000: wake min(worker_count, jobs-1) helpers, let the caller
// drain the same atomic job index, then join the helpers before returning.
#ifndef TH155_EFFECT_JOBS_H
#define TH155_EFFECT_JOBS_H
#include <atomic>
#include <condition_variable>
#include <memory>
#include <mutex>
#include <thread>
#include <vector>
#include <algorithm>
#ifdef _WIN32
#include <windows.h>
#include <process.h>
#include <system_error>
#endif

class EffectJobs {
#ifdef _WIN32
    // Retail 4e7e00/4e7f50 creates auto-reset wake/completion events and
    // starts every helper during manager construction, before effect work.
    struct Worker {
        EffectJobs& owner;HANDLE wake,done,thread;std::atomic<bool> ending;
        static unsigned __stdcall entry(void* pointer) {
            Worker& w=*static_cast<Worker*>(pointer);
            SetEvent(w.done);
            for(;;) {
                WaitForSingleObject(w.wake,INFINITE);ResetEvent(w.wake);
                if(w.ending.load())return 0;
                w.owner.drain();SetEvent(w.done);
            }
        }
        explicit Worker(EffectJobs& value):owner(value),wake(CreateEventA(nullptr,FALSE,FALSE,nullptr)),
            done(CreateEventA(nullptr,FALSE,FALSE,nullptr)),thread(nullptr),ending(false) {
            if(wake && done)thread=reinterpret_cast<HANDLE>(_beginthreadex(nullptr,0,entry,this,0,nullptr));
            if(!thread) {
                unsigned error=GetLastError();if(wake)CloseHandle(wake);if(done)CloseHandle(done);
                throw std::system_error(error,std::system_category(),"effect worker creation");
            }
            // Establish readiness before the first dispatch can reset done.
            WaitForSingleObject(done,INFINITE);
        }
        ~Worker(){ending=true;SetEvent(wake);WaitForSingleObject(thread,INFINITE);CloseHandle(thread);CloseHandle(done);CloseHandle(wake);}
    };
#else
    struct Worker {
        EffectJobs& owner;std::mutex mutex;std::condition_variable wake,done;
        bool pending=false,ending=false;std::thread thread;
        explicit Worker(EffectJobs& value):owner(value),thread([this](){
            std::unique_lock<std::mutex> lock(mutex);
            for(;;) {
                wake.wait(lock,[this](){return pending || ending;});
                if(ending)return;
                lock.unlock();owner.drain();lock.lock();pending=false;done.notify_one();
            }
        }){}
        ~Worker(){ {std::lock_guard<std::mutex> lock(mutex);ending=true;wake.notify_one();}thread.join();}
    };
#endif
    unsigned maximum_,count_=0;std::atomic<unsigned> next_;
    void(*callback_)(void*,unsigned)=nullptr;void* context_=nullptr;
    std::vector<std::unique_ptr<Worker>> workers_;
    void drain(){for(unsigned i=next_.fetch_add(1);i<count_;i=next_.fetch_add(1))callback_(context_,i);}
public:
    EffectJobs():EffectJobs(std::thread::hardware_concurrency()){}
    explicit EffectJobs(unsigned processors):maximum_(processors?processors-1:0),next_(0){
        workers_.reserve(maximum_);
        while(workers_.size()<maximum_)workers_.emplace_back(new Worker(*this));
    }
#ifdef TH155_TEST_EFFECT_JOBS
    unsigned helperCount()const{return unsigned(workers_.size());}
#endif
    void run(unsigned count,void(*callback)(void*,unsigned),void* context,bool parallel=true) {
        if(count<=1 || !parallel || !maximum_) {for(unsigned i=0;i<count;++i)callback(context,i);return;}
        const unsigned helpers=(std::min)(maximum_,count-1);
        callback_=callback;context_=context;count_=count;next_=0;
        for(unsigned i=0;i<helpers;++i) {
#ifdef _WIN32
            ResetEvent(workers_[i]->done);SetEvent(workers_[i]->wake);
#else
            Worker& w=*workers_[i];std::lock_guard<std::mutex> lock(w.mutex);w.pending=true;w.wake.notify_one();
#endif
        }
        drain();
        for(unsigned i=0;i<helpers;++i) {
#ifdef _WIN32
            WaitForSingleObject(workers_[i]->done,INFINITE);
#else
            Worker& w=*workers_[i];std::unique_lock<std::mutex> lock(w.mutex);w.done.wait(lock,[&w](){return !w.pending;});
#endif
        }
    }
};
#endif
