// Actor controller timing:48dd20/48dd90/48de90/48df10/48dfc0/48e040/48e280.
// Geometry rebuilding and sprite updates are separate controller operations.
#ifndef TH155_NATIVE_ACTOR_TIMELINE_H
#define TH155_NATIVE_ACTOR_TIMELINE_H
#include <functional>
#include "native_actor_pattern.h"
namespace th155 {
struct NativeActorTimelineBank {
    struct Take {
        const ActorPatternTake* data;
        std::shared_ptr<const ActorPattern> owner;
        std::vector<std::uint32_t> ends;
        std::uint32_t length=0;
        Take(const ActorPatternTake& source,std::shared_ptr<const ActorPattern> pattern):data(&source),owner(std::move(pattern)){
            for(const auto& key:source.keys){length+=100u*key.duration;ends.push_back(length);}
        }
    };
    std::shared_ptr<const ActorPattern> pattern;
    std::vector<std::shared_ptr<const ActorPattern>> sources;
    std::map<unsigned,std::vector<Take>> motions;
    explicit NativeActorTimelineBank(std::shared_ptr<const ActorPattern> source,const NativeActorTimelineBank* previous=nullptr):pattern(std::move(source)){
        if(previous){sources=previous->sources;motions=previous->motions;}
        sources.push_back(pattern);
        for(const auto& motion:pattern->motions){auto& takes=motions[unsigned(motion.first)];takes.clear();
            takes.reserve(motion.second.size());for(const auto& take:motion.second)takes.emplace_back(take,pattern);}
    }
};
class NativeActorTimeline {
    std::shared_ptr<const NativeActorTimelineBank> bank;
    const std::vector<NativeActorTimelineBank::Take>* takes=nullptr;
    const NativeActorTimelineBank::Take* current=nullptr;
    void changed(){if(on_key){auto call=on_key;call();}}
    void end_take(){
        if(on_end_take){const auto before=current;auto call=on_end_take;call();if(before!=current)return;}
        if(unsigned(take+1)<takes->size()){
            ++take;current=&(*takes)[take];if(on_take){auto call=on_take;call();}set_key(0);
        }else if(on_end_motion){auto call=on_end_motion;call();}
    }
    void advance_key(){
        do{
            if(unsigned(key+1)<current->ends.size())++key;
            else if(current->data->loop){phase%=current->length;key=0;}
            else{end_take();return;}
        }while(phase>=current->ends[key]);
        changed();
    }
public:
    unsigned motion=0;
    int take=0,key=0;
    std::uint32_t time=0,phase=0;
    std::uint16_t speed=100;
    std::function<void()> on_take,on_key,on_end_take,on_end_motion;
    explicit NativeActorTimeline(std::shared_ptr<const NativeActorTimelineBank> source):bank(std::move(source)){}
    bool active()const{return current!=nullptr;}
    const NativeActorTimelineBank::Take* selected()const{return current;}
    //48db70 preserves clock/scalar indices and reselects the first take of
    //the current motion. It does not use the retained keyTake scalar here.
    void rebind(std::shared_ptr<const NativeActorTimelineBank> source){
        bank=std::move(source);if(!current)return;
        if(!bank){takes=nullptr;current=nullptr;return;}const auto found=bank->motions.find(motion);
        if(found==bank->motions.end()){takes=nullptr;current=nullptr;return;}
        takes=&found->second;current=&takes->front();if(unsigned(key)>=current->ends.size())key=0;changed();
    }
    bool set_motion(unsigned id,int selected_take){
        const auto found=bank->motions.find(id);if(found==bank->motions.end())return false;
        motion=id;takes=&found->second;current=&takes->front();return set_take(selected_take);
    }
    bool set_take(int id){
        if(!takes)throw std::runtime_error("actor SetTake requires a selected motion");
        take=id>0?id:0;current=&takes->at(take);
        if(on_take){auto call=on_take;call();}set_key(0);return true;
    }
    bool set_key(int id){
        if(!current)return false;
        current->ends.at(id);key=id;time=phase=id?current->ends[id-1]:0;changed();return true;
    }
    unsigned frame()const{return time/100u;}
    void set_frame(int value){
        if(!current)return;
        time=unsigned(value)*100u;const auto previous=phase;phase=time%current->length;
        if(phase<previous){
            if(key && phase<current->ends[key-1]){
                do{--key;}while(key>0 && phase<current->ends[key-1]);changed();
            }
        }else if(phase>=current->ends[key])advance_key();
    }
    void update(){
        if(!current)return;
        time+=speed;phase+=speed;if(phase>=current->ends[key])advance_key();
    }
    int frame_value(unsigned index)const{return current->data->keys.at(key).combat.at(index);}
    std::uint32_t frame_flags(unsigned index)const{return current->data->keys.at(key).flags.at(index);}
    unsigned take_value(unsigned index)const{
        if(index>1)throw std::out_of_range("actor take variable index");return (current->data->info>>(16*index))&65535;
    }
    int point(unsigned index,unsigned axis)const{
        const auto& points=current->data->keys.at(key).points;
        return index<points.size()?std::int16_t(points[index].at(axis)):0;
    }
};
}
#endif
