#ifndef TH155_NATIVE_FONT_RENDERER_H
#define TH155_NATIVE_FONT_RENDERER_H
#include <d3d11.h>
#include <memory>
#include "native_font.h"
namespace th155 {
struct NativeFontDraw {
    float matrix[16],color[4],color2[4];
    bool outline=false,gradation=false;
    float threshold=0,outlineScale=2;
};
// This component draws into the caller's current render target and viewport.
class NativeFontRenderer {
public:
    NativeFontRenderer(ID3D11Device* device,ID3D11DeviceContext* context);
    ~NativeFontRenderer();
    void load(unsigned id,const char* bitmap);
    void draw(unsigned id,const NativeFont::Vertex* vertices,unsigned count,const NativeFontDraw& draw);
private:
    struct Impl;std::unique_ptr<Impl> impl;
};
}
#endif
