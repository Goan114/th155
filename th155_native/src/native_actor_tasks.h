// Actor2D4c1e40..4c214a tasks;script callback -> tasks -> animation clock.
#ifndef TH155_NATIVE_ACTOR_TASKS_H
#define TH155_NATIVE_ACTOR_TASKS_H
#include <array>
#include <cstdint>
#include <functional>
#include <vector>
#include <xmmintrin.h>
#include "native_vector.h"
namespace th155 {
inline std::uint32_t& native_actor_task_id(){static std::uint32_t id=0;return id;}
class NativeActorTasks {
public:
    enum Kind {Speed,Scaling,Rotation,Color,AutoCollision,AutoRotation,ColorAlphaCallback};
    struct Task {std::uint32_t id;Kind kind;std::array<float,4> values;std::function<bool()> callback;};
    std::vector<Task> tasks;
    std::uint32_t add(Kind kind,std::array<float,4> values={{0,0,0,0}},bool controller=true){
        if(kind==Color && !controller)return ~0u;
        const auto id=native_actor_task_id()++;tasks.push_back({id,kind,values});return id;
    }
    std::uint32_t on_alpha(float limit,bool above,std::function<bool()> callback){
        const auto id=add(ColorAlphaCallback,{{limit,above?1.f:0.f,0,0}});tasks.back().callback=std::move(callback);return id;
    }
    static bool alpha_reached(float alpha,float limit,bool above){return above?alpha>=limit:limit>=alpha;}
    void remove(std::uint32_t id){for(auto i=tasks.begin();i!=tasks.end();++i)if(i->id==id){tasks.erase(i);return;}}
    void clear(){tasks.clear();}
    static float color(float value,float delta){
        const float sum=delta+value;const float capped=_mm_cvtss_f32(_mm_min_ss(_mm_set_ss(sum),_mm_set_ss(1.f)));return capped<0.f?0.f:capped;
    }
    template<class Actor,class Collision> void update(Actor& a,Collision collision){
        for(size_t index=0;index<tasks.size();++index){const auto& task=tasks[index];const auto& v=task.values;
            switch(task.kind){
            case Speed:a.vx=v[0]+a.vx;a.vy=v[1]+a.vy;break;
            case Scaling:a.sx=v[0]+a.sx;a.sy=v[1]+a.sy;break;
            case Rotation:a.rx=v[0]+a.rx;a.ry=v[1]+a.ry;a.rz=v[2]+a.rz;break;
            case Color:a.red=color(a.red,v[1]);a.green=color(a.green,v[2]);a.blue=color(a.blue,v[3]);a.alpha=color(a.alpha,v[0]);break;
            case AutoRotation:{const float x=a.direction*a.vx;a.rz=native_vector_angle(x,a.vy,false);break;}
            case AutoCollision:collision(a);break;
            case ColorAlphaCallback:
                if(alpha_reached(a.alpha,v[0],v[1]!=0.f)){
                    const auto id=task.id;auto callback=task.callback;const bool done=callback();
                    auto found=tasks.begin();for(;found!=tasks.end() && found->id!=id;++found){}
                    if(found==tasks.end()){--index;break;}
                    index=size_t(found-tasks.begin());if(done){tasks.erase(found);--index;}
                }
                break;
            }
        }
    }
};
}
#endif
