#ifndef TH155_NATIVE_FONT_TRANSFORM_H
#define TH155_NATIVE_FONT_TRANSFORM_H
namespace th155 {
static const float native_ui_projection[]={1.f/640,0,0,0,0,-1.f/360,0,0,0,0,1.f/1280,0,-1,1,.5f,1};
inline void native_font_multiply(const float* left,const float* right,float* output) {
    float result[16];
    for(unsigned row=0;row<4;++row)for(unsigned col=0;col<4;++col) {
        float a=left[row*4+2]*right[8+col],b=left[row*4]*right[col];a=a+b;
        float c=left[row*4+3]*right[12+col],d=left[row*4+1]*right[4+col];c=c+d;
        result[row*4+col]=a+c;
    }
    for(unsigned i=0;i<16;++i)output[i]=result[i];
}
inline void native_font_matrix(float x,float y,float sx,float sy,float ox,float oy,bool vertical,
                               float worldSX,float worldSY,float worldX,float worldY,float* output,float worldXY=0,float worldYX=0,const float* fullWorld=nullptr,const float* projection=native_ui_projection) {
    const float identity[]={1,0,0,0,0,1,0,0,0,0,1,0,0,0,0,1};
    // Original cached SetVertical rotation, initialized at468020 from the
    // engine's fixed pi/2 input and its467e90 sine/cosine polynomial.
    const float cosine=3.5762786865234375e-7f;
    float local[]={cosine,1,0,0,-1,cosine,0,0,0,0,1,0,0,0,0,1};
    if(!vertical)for(unsigned i=0;i<16;++i)local[i]=identity[i];
    float shift[]={1,0,0,0,0,1,0,0,0,0,1,0,-ox,-oy,0,1};
    if(vertical)native_font_multiply(local,shift,local);else for(unsigned i=0;i<16;++i)local[i]=shift[i];
    const float scale[]={sx,0,0,0,0,sy,0,0,0,0,1,0,0,0,0,1};
    native_font_multiply(local,scale,local);
    shift[12]=ox+x;shift[13]=oy+y;native_font_multiply(local,shift,local);
    const float world[]={worldSX,worldXY,0,0,worldYX,worldSY,0,0,0,0,1,0,worldX,worldY,0,1};
    native_font_multiply(local,fullWorld?fullWorld:world,local);
    if(projection)native_font_multiply(local,projection,output);
    else for(unsigned i=0;i<16;++i)output[i]=local[i];
}
}
#endif
