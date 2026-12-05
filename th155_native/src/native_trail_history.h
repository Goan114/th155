#ifndef TH155_NATIVE_TRAIL_HISTORY_H
#define TH155_NATIVE_TRAIL_HISTORY_H
#include <array>
#include <vector>
namespace th155 {
// Recorded original PAT7 trails keep newest positions first and do not add
// another point while stationary. Width is truncated before halving.
struct NativeTrailHistory {
    std::vector<std::array<float,2>> points;
    void commit(float x,float y,unsigned capacity){
        if(points.empty() || points.front()[0]!=x || points.front()[1]!=y)points.insert(points.begin(),{{x,y}});
        if(points.size()>capacity)points.resize(capacity);
    }
    static float half_width(float width){return float(int(width))*.5f;}
};
}
#endif
