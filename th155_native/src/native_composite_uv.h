// Retail49ef60: one global animation supplies its current texture and UV origin.
#ifndef TH155_NATIVE_COMPOSITE_UV_H
#define TH155_NATIVE_COMPOSITE_UV_H
#include <array>
#include <stdexcept>
namespace th155 {
inline std::array<int,2> native_composite_slots(unsigned mode){
    //49edbe..49ef3e installs singles0/1/2,then pairs01/02/12.
    if(mode>=2 && mode<=4)return {{int(mode-2),-1}};
    if(mode==5)return {{0,1}};if(mode==6)return {{0,2}};if(mode==7)return {{1,2}};
    throw std::runtime_error("composite actor mode is not implemented");
}
inline std::array<float,4> native_composite_uv(const float* world,const float* layer,unsigned width,unsigned height){
    return {{world[12]-layer[12],world[13]-layer[13],float(width),float(height)}};
}
}
#endif
