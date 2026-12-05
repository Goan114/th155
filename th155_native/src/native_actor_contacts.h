// Actor2DGroup49b690/49b960:per-attacker cached witnesses,consumed by masks.
#ifndef TH155_NATIVE_ACTOR_CONTACTS_H
#define TH155_NATIVE_ACTOR_CONTACTS_H
#include <list>
#include <map>
#include <vector>
#include "LinearMath/btVector3.h"
namespace th155 {
template<class Actor> class NativeActorContacts {
public:
    struct Entry {Actor* actor;std::map<unsigned,std::vector<btVector3>> hits;};
    std::list<Entry> entries;
    bool record(Entry& entry,Actor& target,const btVector3& point,float distance,unsigned kind=2){
        if(&target==entry.actor || kind!=2 || distance>1.f)return false;
        target.cached_contact=true;entry.hits[target.index].push_back(point);return true;
    }
    template<class Query,class Notify> void build(const std::vector<Actor*>& actors,unsigned mask,Query query,Notify notify){
        for(auto a:actors)a->cached_contact=false;
        entries.clear();
        for(auto a:actors)if((a->flags&1)&&(a->mask&mask)){
            Entry entry={a,{}};query(entry);
            if(!entry.hits.empty()){a->cached_contact=true;entries.push_back(std::move(entry));}
        }
        for(auto a:actors)if(a->cached_contact)notify(*a);
    }
    static btVector3 average(const std::vector<btVector3>& points){
        float x=points[0].x(),y=points[0].y(),z=points[0].z();
        for(size_t i=1;i<points.size();++i){x=x+points[i].x();y=y+points[i].y();z=z+points[i].z();}
        const float reciprocal=1.f/float(points.size());return btVector3(x*reciprocal,y*reciprocal,z*reciprocal);
    }
    template<class Group,class Callback> void consume(const std::vector<Actor*>& actors,unsigned source_mask,unsigned target_mask,Group group,Callback callback){
        for(auto i=entries.begin();i!=entries.end();){
            if(group(*i->actor)&source_mask){
                for(auto hit=i->hits.begin();hit!=i->hits.end();){
                    auto target=actors[hit->first];
                    if(group(*target)&target_mask){callback(*i->actor,*target,average(hit->second));hit=i->hits.erase(hit);}
                    else ++hit;
                }
                if(i->hits.empty()){i=entries.erase(i);continue;}
            }
            ++i;
        }
    }
};
}
#endif
