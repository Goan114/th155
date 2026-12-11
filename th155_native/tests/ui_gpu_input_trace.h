// Bounded observation of renderer inputs, excluded from production builds.
#ifndef TH155_UI_GPU_INPUT_TRACE_H
#define TH155_UI_GPU_INPUT_TRACE_H
namespace UiGpuInputTrace {
inline unsigned& last_sequence(){static unsigned value=0;return value;}
inline void record(unsigned texture,unsigned width,unsigned height,unsigned custom,
                   const void* constants,const void* vertices) {
    static FILE* file=nullptr;static unsigned count=0;
    if(count>=256)return;
    if(!file){const char* path=std::getenv("TH155_UI_GPU_INPUT_TRACE");if(!path)return;
        if(fopen_s(&file,path,"wb"))return;std::fwrite("TH155UGI",1,8,file);}
    const unsigned header[]={count++,texture,width,height,custom};
    last_sequence()=header[0];std::fwrite(header,4,5,file);std::fwrite(constants,1,80,file);
    std::fwrite(vertices,1,96,file);std::fflush(file);
 }
inline void triangles(const th155::NativeUiTriangle* data,unsigned count) {
    static FILE* file=nullptr;if(!file){const char* path=std::getenv("TH155_UI_TRIANGLE_TRACE");if(!path)return;if(fopen_s(&file,path,"wb"))return;std::fwrite("TH155UIT",1,8,file);}
    for(unsigned i=0;i<count;++i){unsigned header[]={last_sequence(),i,count};float values[18];
        for(unsigned j=0;j<3;++j){values[j*4]=data[i].vertex[j].x;values[j*4+1]=data[i].vertex[j].y;values[j*4+2]=data[i].vertex[j].u;values[j*4+3]=data[i].vertex[j].v;}
        std::memcpy(values+12,data[i].dx,8);std::memcpy(values+14,data[i].dy,8);std::memcpy(values+16,data[i].origin,8);std::fwrite(header,4,3,file);std::fwrite(values,4,18,file);
    }std::fflush(file);
}
}
#endif
