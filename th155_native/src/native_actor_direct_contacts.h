// Actor2D4c3290/4c36a0: ordered target-shape contacts for direct group callbacks.
#ifndef TH155_NATIVE_ACTOR_DIRECT_CONTACTS_H
#define TH155_NATIVE_ACTOR_DIRECT_CONTACTS_H
#include <vector>
#include <cstdint>
namespace th155 {
struct NativeDirectContactPoint {float x,y,z;std::uint32_t index;};
class NativeActorDirectContacts {
public:
    struct Entry {
        const void* shape=nullptr;
        void* owner=nullptr;
        unsigned kind=0,count=0;
        std::vector<NativeDirectContactPoint> points;
    };
    std::vector<Entry> entries;
    unsigned used=0;
    // Retail resets only the active row/point counts. Stored point vectors
    // retain their prefix across queries;callbacks read that retained prefix.
    void reset(){used=0;}
    bool record(void* source,const void* shape,void* owner,unsigned kind,unsigned index,float x,float y,float z){
        if(source==owner)return false;
        unsigned i=0;for(;i<used;++i)if(entries[i].shape==shape)break;
        if(i==used){if(i==entries.size())entries.emplace_back();++used;
            auto& row=entries[i];row.shape=shape;row.owner=owner;row.kind=kind;row.count=0;}
        auto& row=entries[i];row.points.push_back({x,y,z,std::uint16_t(index)});++row.count;return true;
    }
};
}
#endif
