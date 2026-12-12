#include "native_renderer.h"
#include "native_trail_history.h"
#include "native_dynamic_rectangle.h"
#include "native_render_order.h"
#include "native_stage_model.h"
#include "native_window_mode.h"
#include <d3d11.h>
#include <array>
#include <vector>
#include <map>
#include <algorithm>
#include <cstdio>
#include <cstring>
#include <cstdlib>
#include <cmath>
#include <stdexcept>
#include <zlib.h>
#include "render_sprite_vs.h"
#include "render_stage_vs.h"
#include "render_rigid_stage_vs.h"
#include "render_sprite_ps.h"
#include "render_ui_tint_ps.h"
#include "render_ui_interpolated_ps.h"
#include "render_stencil_ps.h"
#include "render_actor_ps.h"
#include "render_background_ps.h"
#include "render_hud_ps.h"
#include "render_effect_vs.h"
#include "render_world_ring_vs.h"
#include "render_effect_ps.h"
#include "render_polar_ring_ps.h"
#include "render_cartesian_ring_ps.h"
#include "render_point_vs.h"
#include "render_point_ps.h"
#include "render_untextured_point_vs.h"
#include "render_untextured_point_ps.h"
#include "render_untextured_screen_point_ps.h"
#include "render_menu_particle_ps.h"
#include "render_animated_point_vs.h"
#include "render_animated_point_ps.h"
#include "native_effect_geometry.h"
#include "native_auxiliary_point_geometry.h"
#include "native_sprite_geometry.h"
#include "native_actor_images.h"
#include "native_embedded_world.h"
#include "native_spiral_geometry.h"
#include "native_aura.h"
#include "native_cartesian_ring_geometry.h"
#include "native_world_ring_geometry.h"
#include "native_ui_geometry.h"
#include "native_circle_geometry.h"
#include "native_tube_geometry.h"
#include "render_circle_vs.h"
#include "native_bloom_kernel.h"
#include "native_font_renderer.h"
#ifdef TH155_TEST_UI_GPU_INPUT_TRACE
#include "../tests/ui_gpu_input_trace.h"
#endif
#include "native_font_transform.h"
#include "render_post_vs.h"
#include "render_extract_ps.h"
#include "render_blur_ps.h"
#include "render_blur_vs.h"
#include "render_present_ps.h"
#include "render_menu_fade_ps.h"
#include "render_composite_vs.h"
#include "render_composite0_ps.h"
#include "render_composite1_ps.h"
#include "render_composite2_ps.h"
#include "render_composite3_ps.h"
#include "render_composite4_ps.h"
#include "render_composite5_ps.h"
#include "native_composite_uv.h"

namespace th155 {
namespace {
template<class T> struct Com {
    T* p=nullptr;
    ~Com(){if(p)p->Release();}
    Com()=default;
    Com(const Com&)=delete;Com& operator=(const Com&)=delete;
    Com(Com&& other) noexcept:p(other.p){other.p=nullptr;}
    Com& operator=(Com&& other) noexcept {if(this!=&other){if(p)p->Release();p=other.p;other.p=nullptr;}return *this;}
    T* operator->()const{return p;}
};
void check(HRESULT status,const char* operation) {
    if(FAILED(status)) {
        char message[160];std::snprintf(message,sizeof message,"%s (HRESULT 0x%08lx)",operation,status);
        throw std::runtime_error(message);
    }
}
struct Reader {
    FILE* file;
    explicit Reader(const std::string& path):file(std::fopen(path.c_str(),"rb")) {
        if(!file)throw std::runtime_error("Cannot open native graphics; prepare assets with --graphics");
    }
    ~Reader(){std::fclose(file);}
    void read(void* to,size_t bytes) {if(std::fread(to,1,bytes,file)!=bytes)throw std::runtime_error("Truncated native graphics");}
    unsigned number(){unsigned n;read(&n,4);return n;}
};
struct Vertex {float x,y,z,w,u,v;};
struct Layer {unsigned texture;float values[10];unsigned color,blend;float skew[2];};
struct Batch {unsigned first,count,texture;};
struct Mesh {float matrix[16],local[16];Com<ID3D11Buffer> vertices,indices;std::vector<Batch> batches;};
struct StageInstance {unsigned asset;bool additive,overlay,foreground;float world[16];std::map<unsigned,unsigned> materials;std::vector<unsigned> meshOrder;std::vector<std::array<float,16>> nodes;std::map<unsigned,std::array<float,16>> animated;};
struct Texture {
    unsigned width,height;DXGI_FORMAT format;bool opaqueClient;Com<ID3D11ShaderResourceView> view;
    std::string package;long packageOffset=0;unsigned packageBytes=0;
};
struct Target {Com<ID3D11Texture2D> texture;Com<ID3D11ShaderResourceView> view;Com<ID3D11RenderTargetView> output;};
struct DrawConstants {float matrix[16],color[4],options[4],uiGradient[4],uiOrigin[4];};
struct PostConstants {float parameters[4],weights[8],stride[4];};
struct Transform {
    double a=1,b=0,c=0,d=1,x=0,y=0;
    Transform then(const Transform& local)const {
        Transform result;
        result.a=a*local.a+c*local.b;result.b=b*local.a+d*local.b;
        result.c=a*local.c+c*local.d;result.d=b*local.c+d*local.d;
        result.x=a*local.x+c*local.y+x;result.y=b*local.x+d*local.y+y;
        return result;
    }
};
std::vector<std::vector<double>> rows(const std::string& text) {
    std::vector<std::vector<double>> result;const char* p=text.c_str();
    while(*p) {
        if(*p==';'){++p;continue;}
        result.emplace_back();
        do {
            char* end;double value=std::strtod(p,&end);
            if(end==p)throw std::runtime_error("Invalid internal battle render packet");
            result.back().push_back(value);p=end;
            if(*p!=',')break;++p;
        }while(*p);
        if(*p && *p!=';')throw std::runtime_error("Invalid internal render packet delimiter");
    }
    return result;
}
// The two nested render channels contain arrays and numbers only.
struct RenderArray {
    double value=0;std::vector<RenderArray> items;
    RenderRow numbers()const {RenderRow result;result.reserve(items.size());for(const auto& v:items)result.push_back(v.value);return result;}
    static RenderArray read(const char*& cursor) {
        RenderArray result;
        if(*cursor=='[') {
            ++cursor;
            while(*cursor!=']') {
                result.items.push_back(read(cursor));
                if(*cursor!=',')break;++cursor;
            }
            if(*cursor!=']')throw std::runtime_error("Invalid nested effect render packet");++cursor;
        } else {
            char* end;result.value=std::strtod(cursor,&end);
            if(end==cursor)throw std::runtime_error("Invalid effect render number");cursor=end;
        }
        return result;
    }
    static RenderArray parse(const std::string& text) {
        const char* cursor=text.c_str();RenderArray result=read(cursor);
        if(*cursor)throw std::runtime_error("Trailing nested effect render packet");return result;
    }
};
}

struct NativeRenderer::Impl {
    bool fullscreen=false,vsync=true;
    Com<ID3D11Device> device;Com<ID3D11DeviceContext> context;Com<IDXGISwapChain> swap;
    Com<ID3D11Texture2D> backbuffer,depth;
    Com<ID3D11DepthStencilView> depthView;
    Com<ID3D11DepthStencilState> depthOn,depthRead,depthOff,stencilWrite,stencilEqual,stencilUnequal;
    Com<ID3D11RasterizerState> cull,unculled;
    Com<ID3D11BlendState> blend[3],uiBlend[3],uiAddBlend,noColourBlend;
    Com<ID3D11BlendState> screenBlend;
    Com<ID3D11BlendState> multiplyBlend;
    Com<ID3D11BlendState> actorBlend[3];
    Com<ID3D11SamplerState> sampler[3],uiSpriteSampler,maskSampler,patternSampler,compositeSampler;
    Com<ID3D11VertexShader> spriteVS,postVS,blurVS;
    Com<ID3D11VertexShader> stageVS,rigidStageVS;
    Com<ID3D11VertexShader> effectVS,worldRingVS;Com<ID3D11PixelShader> effectPS,polarRingPS,cartesianRingPS;
    Com<ID3D11VertexShader> pointVS,animatedPointVS,circleVS;Com<ID3D11PixelShader> pointPS,animatedPointPS;
    Com<ID3D11VertexShader> untexturedPointVS;
    Com<ID3D11PixelShader> untexturedPointPS,untexturedScreenPointPS;
    Com<ID3D11PixelShader> spritePS,uiTintPS,uiInterpolatedPS,stencilPS,hudPS,extractPS,blurPS,presentPS;
    Com<ID3D11PixelShader> menuFadePS,menuParticlePS;
    Com<ID3D11PixelShader> actorPS,backgroundPS;
    Com<ID3D11VertexShader> compositeVS;
    Com<ID3D11PixelShader> compositePS[6];
    Com<ID3D11InputLayout> layout;
    Com<ID3D11InputLayout> effectLayout;
    Com<ID3D11InputLayout> pointLayout,animatedPointLayout;
    Com<ID3D11InputLayout> untexturedPointLayout;
    Com<ID3D11Buffer> quad,drawBuffer,postBuffer;
    Com<ID3D11Buffer> effectBuffer,localBuffer;
    unsigned effectCapacity=0,ringTexture=0,dashTexture=0;
    std::vector<NativeEffectVertex> effectStream;
    std::map<std::pair<int,int>,NativePointMaterial> pointMaterials;
    std::map<std::pair<int,int>,NativeEmbeddedMeshMaterial> embeddedMeshMaterials;
    std::map<std::array<int,4>,std::vector<NativeTrailLayer>> trailFrames;
    std::map<std::array<int,5>,NativeCircleMaterial> circleFrames;
    NativeEffectStats effectStats;
    unsigned pointTriangles=0;
    unsigned patMultiplyDraws=0,patMaskDraws=0;
    NativeActorFrame actorFrame;
    NativeActorRenderStats actorStats;
    bool auraReported=false;
    NativeStageStats stageStats;
    Target stage,bright,blur,frame,previous,compositeTargets[2];
    std::vector<Texture> textures;std::vector<Mesh> meshes;
    std::map<unsigned,std::pair<unsigned,unsigned>> stageRanges;
    std::map<unsigned,NativeStageModel> stageModels;
    std::vector<StageInstance> stageInstances;
    RenderRow stageInstancePacket;
    bool multiStage=false,stageFilterBound=true,stageAccumulating=false;
    unsigned preparedTextureCount=0;
    std::map<std::shared_ptr<NativeActorImage>,unsigned> actorTextures;
    std::map<std::array<int,5>,std::vector<Layer>> frames;
    std::map<std::pair<int,int>,unsigned> images;
    std::map<int,std::vector<double>> gauge;
    std::vector<std::string> channels;
    std::vector<std::vector<double>> battle;
    unsigned missing=0;
    bool stageDirty=true;double previousEye[6]={};
    bool drawingHud=false,menuMode=false;
    bool useDriverUiSampling=false;
    int hudFilter=1;
    float bloomWeights[8];
    bool stageBindingAvailable=false,stageBridge=false,stageModelVisible=true,canonicalStage=true;
    bool actorVisible=true,infoVisible=true;
    float canonicalStageWorld[16]={},stageWorld[16]={};
    unsigned bloomWidth=128,bloomHeight=72;
    float bloomRadius=30,bloomStrength=2,bloomAlpha=.2f,bloomThreshold=.7f;
    float stageProjection[16]={};
    float cameraProjection[16]={};
    bool effectCameraBound=false;float effectProjection[16]={};
    std::unique_ptr<NativeFontRenderer> fontRenderer;
    std::string fontAssets;
    RenderArray fontRows;
    RenderRow menuFade;
    NativeFontStats fontStats;
    ~Impl(){if(context.p)context->ClearState();}
    void target(Target& out,unsigned width,unsigned height,DXGI_FORMAT format=DXGI_FORMAT_R8G8B8A8_UNORM) {
        D3D11_TEXTURE2D_DESC desc={};desc.Width=width;desc.Height=height;
        desc.MipLevels=desc.ArraySize=desc.SampleDesc.Count=1;desc.Format=format;
        desc.BindFlags=D3D11_BIND_RENDER_TARGET|D3D11_BIND_SHADER_RESOURCE;
        check(device->CreateTexture2D(&desc,nullptr,&out.texture.p),"Create render texture");
        check(device->CreateRenderTargetView(out.texture.p,nullptr,&out.output.p),"Create render target");
        check(device->CreateShaderResourceView(out.texture.p,nullptr,&out.view.p),"Create render resource");
    }
    void select(Target& out,unsigned width=1280,unsigned height=720,bool withDepth=false) {
        context->OMSetRenderTargets(1,&out.output.p,withDepth?depthView.p:nullptr);
        D3D11_VIEWPORT view={0,0,float(width),float(height),0,1};context->RSSetViewports(1,&view);
    }
    void unbind() {
        context->OMSetRenderTargets(0,nullptr,nullptr);
        ID3D11ShaderResourceView* empty[2]={};context->PSSetShaderResources(0,2,empty);
    }
    void initialize(HWND window,bool warp,const char* assets) {
        DXGI_SWAP_CHAIN_DESC swapDesc={};swapDesc.BufferCount=2;swapDesc.BufferDesc.Width=1280;swapDesc.BufferDesc.Height=720;
        swapDesc.BufferDesc.Format=DXGI_FORMAT_B8G8R8A8_UNORM;swapDesc.BufferUsage=DXGI_USAGE_RENDER_TARGET_OUTPUT;
        swapDesc.SampleDesc.Count=1;swapDesc.OutputWindow=window;swapDesc.Windowed=TRUE;swapDesc.SwapEffect=DXGI_SWAP_EFFECT_DISCARD;
        const D3D_DRIVER_TYPE driver=warp?D3D_DRIVER_TYPE_WARP:D3D_DRIVER_TYPE_HARDWARE;
        if(window) {
            check(D3D11CreateDeviceAndSwapChain(nullptr,driver,nullptr,0,nullptr,0,D3D11_SDK_VERSION,&swapDesc,
                &swap.p,&device.p,nullptr,&context.p),"Create native window device");
            // Retail consumes Alt+Enter; mode changes belong to config.Apply.
            Com<IDXGIFactory> factory;
            check(swap->GetParent(__uuidof(IDXGIFactory),reinterpret_cast<void**>(&factory.p)),"Get native swap factory");
            check(factory->MakeWindowAssociation(window,DXGI_MWA_NO_ALT_ENTER),"Set native window key ownership");
            check(swap->GetBuffer(0,__uuidof(ID3D11Texture2D),reinterpret_cast<void**>(&backbuffer.p)),"Get swap buffer");
        } else check(D3D11CreateDevice(nullptr,driver,nullptr,0,nullptr,0,D3D11_SDK_VERSION,&device.p,nullptr,&context.p),"Create offscreen device");
        // WineD3D already matches the reference sampler and UNORM blend.
        // Its SM4 mad can round twice in the manual interpolation path.
        useDriverUiSampling=GetModuleHandleW(L"wined3d.dll")!=nullptr;
        check(device->CreateVertexShader(NativeSpriteVS,sizeof NativeSpriteVS,nullptr,&spriteVS.p),"Create sprite VS");
        check(device->CreateVertexShader(NativeRigidStageVS,sizeof NativeRigidStageVS,nullptr,&rigidStageVS.p),"Create rigid stage VS");
        check(device->CreateVertexShader(NativeStageVS,sizeof NativeStageVS,nullptr,&stageVS.p),"Create stage VS");
        check(device->CreateVertexShader(NativeCompositeVS,sizeof NativeCompositeVS,nullptr,&compositeVS.p),"Create composite VS");
        check(device->CreatePixelShader(NativeCompositePS0,sizeof NativeCompositePS0,nullptr,&compositePS[0].p),"Create composite PS0");
        check(device->CreatePixelShader(NativeCompositePS1,sizeof NativeCompositePS1,nullptr,&compositePS[1].p),"Create composite PS1");
        check(device->CreatePixelShader(NativeCompositePS2,sizeof NativeCompositePS2,nullptr,&compositePS[2].p),"Create composite PS2");
        check(device->CreatePixelShader(NativeCompositePS3,sizeof NativeCompositePS3,nullptr,&compositePS[3].p),"Create composite PS3");
        check(device->CreatePixelShader(NativeCompositePS4,sizeof NativeCompositePS4,nullptr,&compositePS[4].p),"Create composite PS4");
        check(device->CreatePixelShader(NativeCompositePS5,sizeof NativeCompositePS5,nullptr,&compositePS[5].p),"Create composite PS5");
        check(device->CreateVertexShader(NativePostVS,sizeof NativePostVS,nullptr,&postVS.p),"Create post VS");
        check(device->CreatePixelShader(NativeMenuFadePS,sizeof NativeMenuFadePS,nullptr,&menuFadePS.p),"Create menu fade PS");
        check(device->CreatePixelShader(NativeMenuParticlePS,sizeof NativeMenuParticlePS,nullptr,&menuParticlePS.p),"Create menu particle PS");
        check(device->CreatePixelShader(NativeSpritePS,sizeof NativeSpritePS,nullptr,&spritePS.p),"Create sprite PS");
        check(device->CreatePixelShader(NativeUiTintPS,sizeof NativeUiTintPS,nullptr,&uiTintPS.p),"Create UI tint PS");
        check(device->CreatePixelShader(NativeUiInterpolatedPS,sizeof NativeUiInterpolatedPS,nullptr,&uiInterpolatedPS.p),"Create UI interpolated PS");
        check(device->CreatePixelShader(NativeBackgroundPS,sizeof NativeBackgroundPS,nullptr,&backgroundPS.p),"Create minimum background PS");
        check(device->CreatePixelShader(NativeStencilPS,sizeof NativeStencilPS,nullptr,&stencilPS.p),"Create stencil PS");
        check(device->CreatePixelShader(NativeActorPS,sizeof NativeActorPS,nullptr,&actorPS.p),"Create actor PS");
        check(device->CreatePixelShader(NativeHudPS,sizeof NativeHudPS,nullptr,&hudPS.p),"Create HUD PS");
        check(device->CreateVertexShader(NativeEffectVS,sizeof NativeEffectVS,nullptr,&effectVS.p),"Create effect VS");
        check(device->CreateVertexShader(NativeWorldRingVS,sizeof NativeWorldRingVS,nullptr,&worldRingVS.p),"Create world ring VS");
        check(device->CreatePixelShader(NativeEffectPS,sizeof NativeEffectPS,nullptr,&effectPS.p),"Create effect PS");
        check(device->CreatePixelShader(NativePolarRingPS,sizeof NativePolarRingPS,nullptr,&polarRingPS.p),"Create polar ring PS");
        check(device->CreatePixelShader(NativeCartesianRingPS,sizeof NativeCartesianRingPS,nullptr,&cartesianRingPS.p),"Create cartesian ring PS");
        check(device->CreateVertexShader(NativePointVS,sizeof NativePointVS,nullptr,&pointVS.p),"Create point VS");
        check(device->CreatePixelShader(NativePointPS,sizeof NativePointPS,nullptr,&pointPS.p),"Create point PS");
        check(device->CreateVertexShader(NativeUntexturedPointVS,sizeof NativeUntexturedPointVS,nullptr,&untexturedPointVS.p),"Create untextured point VS");
        check(device->CreatePixelShader(NativeUntexturedPointPS,sizeof NativeUntexturedPointPS,nullptr,&untexturedPointPS.p),"Create untextured point PS");
        check(device->CreatePixelShader(NativeUntexturedScreenPointPS,sizeof NativeUntexturedScreenPointPS,nullptr,&untexturedScreenPointPS.p),"Create untextured screen point PS");
        check(device->CreateVertexShader(NativeCircleVS,sizeof NativeCircleVS,nullptr,&circleVS.p),"Create circle VS");
        check(device->CreateVertexShader(NativeAnimatedPointVS,sizeof NativeAnimatedPointVS,nullptr,&animatedPointVS.p),"Create animated point VS");
        check(device->CreatePixelShader(NativeAnimatedPointPS,sizeof NativeAnimatedPointPS,nullptr,&animatedPointPS.p),"Create animated point PS");
        check(device->CreatePixelShader(NativeExtractPS,sizeof NativeExtractPS,nullptr,&extractPS.p),"Create extract PS");
        check(device->CreatePixelShader(NativeBlurPS,sizeof NativeBlurPS,nullptr,&blurPS.p),"Create blur PS");
        check(device->CreateVertexShader(NativeBlurVS,sizeof NativeBlurVS,nullptr,&blurVS.p),"Create blur VS");
        check(device->CreatePixelShader(NativePresentPS,sizeof NativePresentPS,nullptr,&presentPS.p),"Create present PS");
        D3D11_INPUT_ELEMENT_DESC attributes[]={
            {"POSITION",0,DXGI_FORMAT_R32G32B32A32_FLOAT,0,0,D3D11_INPUT_PER_VERTEX_DATA,0},
            {"TEXCOORD",0,DXGI_FORMAT_R32G32_FLOAT,0,16,D3D11_INPUT_PER_VERTEX_DATA,0}};
        check(device->CreateInputLayout(attributes,2,NativeSpriteVS,sizeof NativeSpriteVS,&layout.p),"Create vertex layout");
        D3D11_INPUT_ELEMENT_DESC effectAttributes[]={
            {"POSITION",0,DXGI_FORMAT_R32G32B32A32_FLOAT,0,0,D3D11_INPUT_PER_VERTEX_DATA,0},
            {"COLOR",0,DXGI_FORMAT_R8G8B8A8_UNORM,0,16,D3D11_INPUT_PER_VERTEX_DATA,0},
            {"TEXCOORD",0,DXGI_FORMAT_R32G32_FLOAT,0,20,D3D11_INPUT_PER_VERTEX_DATA,0},
            {"TEXCOORD",1,DXGI_FORMAT_R32G32_FLOAT,0,28,D3D11_INPUT_PER_VERTEX_DATA,0},
            {"TEXCOORD",2,DXGI_FORMAT_R32G32_FLOAT,0,36,D3D11_INPUT_PER_VERTEX_DATA,0},
            {"TEXCOORD",3,DXGI_FORMAT_R32_FLOAT,0,44,D3D11_INPUT_PER_VERTEX_DATA,0}};
        check(device->CreateInputLayout(effectAttributes,6,NativeEffectVS,sizeof NativeEffectVS,&effectLayout.p),"Create effect layout");
        effectAttributes[0].Format=DXGI_FORMAT_R32G32B32_FLOAT;
        check(device->CreateInputLayout(effectAttributes,2,NativeUntexturedPointVS,sizeof NativeUntexturedPointVS,&untexturedPointLayout.p),"Create untextured point layout");
        check(device->CreateInputLayout(effectAttributes,3,NativePointVS,sizeof NativePointVS,&pointLayout.p),"Create point layout");
        effectAttributes[2].AlignedByteOffset=28;effectAttributes[3].AlignedByteOffset=20;
        check(device->CreateInputLayout(effectAttributes,6,NativeAnimatedPointVS,sizeof NativeAnimatedPointVS,&animatedPointLayout.p),"Create animated point layout");
        D3D11_BUFFER_DESC buffer={};buffer.BindFlags=D3D11_BIND_VERTEX_BUFFER;buffer.ByteWidth=6*sizeof(Vertex);
        buffer.Usage=D3D11_USAGE_DYNAMIC;buffer.CPUAccessFlags=D3D11_CPU_ACCESS_WRITE;
        check(device->CreateBuffer(&buffer,nullptr,&quad.p),"Create sprite vertex buffer");
        buffer={};buffer.BindFlags=D3D11_BIND_CONSTANT_BUFFER;buffer.ByteWidth=sizeof(DrawConstants);
        check(device->CreateBuffer(&buffer,nullptr,&drawBuffer.p),"Create draw constants");
        buffer.ByteWidth=sizeof(PostConstants);check(device->CreateBuffer(&buffer,nullptr,&postBuffer.p),"Create post constants");
        buffer.ByteWidth=64;check(device->CreateBuffer(&buffer,nullptr,&localBuffer.p),"Create effect local matrix");
        for(int i=0;i<3;++i) {
            D3D11_SAMPLER_DESC desc={};desc.Filter=D3D11_FILTER_MIN_MAG_MIP_LINEAR;
            desc.AddressU=desc.AddressV=desc.AddressW=i==0?D3D11_TEXTURE_ADDRESS_WRAP:i==1?D3D11_TEXTURE_ADDRESS_CLAMP:D3D11_TEXTURE_ADDRESS_BORDER;
            desc.MaxLOD=D3D11_FLOAT32_MAX;check(device->CreateSamplerState(&desc,&sampler[i].p),"Create texture sampler");
            D3D11_BLEND_DESC blending={};auto& rt=blending.RenderTarget[0];rt.BlendEnable=TRUE;
            rt.SrcBlend=D3D11_BLEND_SRC_ALPHA;rt.DestBlend=i==0?D3D11_BLEND_INV_SRC_ALPHA:D3D11_BLEND_ONE;
            rt.BlendOp=i==2?D3D11_BLEND_OP_REV_SUBTRACT:D3D11_BLEND_OP_ADD;
            rt.SrcBlendAlpha=D3D11_BLEND_ONE;rt.DestBlendAlpha=D3D11_BLEND_ZERO;rt.BlendOpAlpha=D3D11_BLEND_OP_ADD;
            rt.RenderTargetWriteMask=15;check(device->CreateBlendState(&blending,&blend[i].p),"Create sprite blend");
        }
        D3D11_SAMPLER_DESC spriteSample={};spriteSample.Filter=D3D11_FILTER_COMPARISON_MIN_MAG_MIP_LINEAR;
        spriteSample.AddressU=spriteSample.AddressV=spriteSample.AddressW=D3D11_TEXTURE_ADDRESS_BORDER;
        spriteSample.ComparisonFunc=D3D11_COMPARISON_ALWAYS;spriteSample.MinLOD=-D3D11_FLOAT32_MAX;spriteSample.MaxLOD=D3D11_FLOAT32_MAX;
        check(device->CreateSamplerState(&spriteSample,&uiSpriteSampler.p),"Create UI sprite sampler");
        spriteSample.AddressU=spriteSample.AddressV=spriteSample.AddressW=D3D11_TEXTURE_ADDRESS_CLAMP;
        check(device->CreateSamplerState(&spriteSample,&compositeSampler.p),"Create composite sampler");
        spriteSample.Filter=D3D11_FILTER_COMPARISON_MIN_MAG_MIP_POINT;
        check(device->CreateSamplerState(&spriteSample,&maskSampler.p),"Create mask sampler");
        spriteSample.AddressU=spriteSample.AddressV=spriteSample.AddressW=D3D11_TEXTURE_ADDRESS_WRAP;
        check(device->CreateSamplerState(&spriteSample,&patternSampler.p),"Create pattern sampler");
        D3D11_BLEND_DESC ui={};auto& u=ui.RenderTarget[0];u.BlendEnable=TRUE;
        u.SrcBlend=D3D11_BLEND_SRC_ALPHA;u.DestBlend=D3D11_BLEND_INV_SRC_ALPHA;
        u.BlendOp=u.BlendOpAlpha=D3D11_BLEND_OP_ADD;u.SrcBlendAlpha=D3D11_BLEND_ONE;u.DestBlendAlpha=D3D11_BLEND_ZERO;
        u.RenderTargetWriteMask=15;
        for(int i=0;i<3;++i) {
            u.DestBlend=i==0?D3D11_BLEND_INV_SRC_ALPHA:D3D11_BLEND_ONE;
            u.BlendOp=i==2?D3D11_BLEND_OP_REV_SUBTRACT:D3D11_BLEND_OP_ADD;
            check(device->CreateBlendState(&ui,&uiBlend[i].p),"Create retail UI material blend");
        }
        u.BlendOp=D3D11_BLEND_OP_ADD;
        u.SrcBlend=u.DestBlend=D3D11_BLEND_ONE;
        check(device->CreateBlendState(&ui,&uiAddBlend.p),"Create byte additive UI blend");
        u.BlendEnable=FALSE;u.SrcBlend=u.SrcBlendAlpha=D3D11_BLEND_ONE;u.DestBlend=u.DestBlendAlpha=D3D11_BLEND_ZERO;
        u.RenderTargetWriteMask=0;check(device->CreateBlendState(&ui,&noColourBlend.p),"Create stencil-only blend");
        D3D11_BLEND_DESC screen={};auto& rt=screen.RenderTarget[0];rt.BlendEnable=TRUE;
        rt.SrcBlend=D3D11_BLEND_INV_DEST_COLOR;rt.DestBlend=D3D11_BLEND_ONE;rt.BlendOp=rt.BlendOpAlpha=D3D11_BLEND_OP_ADD;
        rt.SrcBlendAlpha=D3D11_BLEND_INV_DEST_ALPHA;rt.DestBlendAlpha=D3D11_BLEND_ONE;rt.RenderTargetWriteMask=15;
        check(device->CreateBlendState(&screen,&screenBlend.p),"Create effect screen blend");
        D3D11_BLEND_DESC multiply={};auto& m=multiply.RenderTarget[0];m.BlendEnable=TRUE;
        m.SrcBlend=D3D11_BLEND_ZERO;m.DestBlend=D3D11_BLEND_SRC_COLOR;m.BlendOp=m.BlendOpAlpha=D3D11_BLEND_OP_ADD;
        m.SrcBlendAlpha=D3D11_BLEND_ONE;m.DestBlendAlpha=D3D11_BLEND_ZERO;m.RenderTargetWriteMask=15;
        check(device->CreateBlendState(&multiply,&multiplyBlend.p),"Create sprite multiply blend");
        D3D11_BLEND_DESC premult={};auto& p=premult.RenderTarget[0];p.BlendEnable=TRUE;
        p.SrcBlend=D3D11_BLEND_ONE;p.DestBlend=D3D11_BLEND_INV_SRC_ALPHA;p.BlendOp=p.BlendOpAlpha=D3D11_BLEND_OP_ADD;
        p.SrcBlendAlpha=D3D11_BLEND_ONE;p.DestBlendAlpha=D3D11_BLEND_ZERO;p.RenderTargetWriteMask=15;
        for(int i=0;i<3;++i) {
            p.DestBlend=i==0?D3D11_BLEND_INV_SRC_ALPHA:D3D11_BLEND_ONE;
            p.BlendOp=i==2?D3D11_BLEND_OP_REV_SUBTRACT:D3D11_BLEND_OP_ADD;
            check(device->CreateBlendState(&premult,&actorBlend[i].p),"Create byte-rounded actor blend");
        }
        D3D11_RASTERIZER_DESC raster={};raster.FillMode=D3D11_FILL_SOLID;raster.CullMode=D3D11_CULL_BACK;raster.DepthClipEnable=TRUE;
        raster.FrontCounterClockwise=TRUE;
        check(device->CreateRasterizerState(&raster,&cull.p),"Create stage rasterizer");
        raster.CullMode=D3D11_CULL_NONE;check(device->CreateRasterizerState(&raster,&unculled.p),"Create sprite rasterizer");
        // Retail 4369aa initializes all four depth/write variants with LESS.
        D3D11_DEPTH_STENCIL_DESC ds={};ds.DepthEnable=TRUE;ds.DepthWriteMask=D3D11_DEPTH_WRITE_MASK_ALL;ds.DepthFunc=D3D11_COMPARISON_LESS;
        check(device->CreateDepthStencilState(&ds,&depthOn.p),"Create stage depth state");
        ds.DepthWriteMask=D3D11_DEPTH_WRITE_MASK_ZERO;
        check(device->CreateDepthStencilState(&ds,&depthRead.p),"Create read-only stage depth state");
        ds.DepthWriteMask=D3D11_DEPTH_WRITE_MASK_ALL;
        ds.DepthEnable=FALSE;check(device->CreateDepthStencilState(&ds,&depthOff.p),"Create sprite depth state");
        ds.StencilEnable=TRUE;ds.StencilReadMask=ds.StencilWriteMask=255;
        ds.FrontFace.StencilFunc=D3D11_COMPARISON_ALWAYS;ds.FrontFace.StencilPassOp=D3D11_STENCIL_OP_REPLACE;
        ds.FrontFace.StencilFailOp=ds.FrontFace.StencilDepthFailOp=D3D11_STENCIL_OP_KEEP;ds.BackFace=ds.FrontFace;
        check(device->CreateDepthStencilState(&ds,&stencilWrite.p),"Create UI stencil writer");
        ds.FrontFace.StencilFunc=D3D11_COMPARISON_EQUAL;ds.FrontFace.StencilPassOp=D3D11_STENCIL_OP_KEEP;ds.BackFace=ds.FrontFace;
        check(device->CreateDepthStencilState(&ds,&stencilEqual.p),"Create UI equal stencil test");
        ds.FrontFace.StencilFunc=D3D11_COMPARISON_NOT_EQUAL;ds.BackFace=ds.FrontFace;
        check(device->CreateDepthStencilState(&ds,&stencilUnequal.p),"Create UI unequal stencil test");
        target(stage,1280,720);target(bright,128,72);target(blur,128,72);
        // Retail swap-chain surface and the sprite/HUD destination are BGRA8.
        target(frame,1280,720,DXGI_FORMAT_B8G8R8A8_UNORM);target(previous,1280,720,DXGI_FORMAT_B8G8R8A8_UNORM);
        D3D11_TEXTURE2D_DESC dt={};dt.Width=1280;dt.Height=720;dt.MipLevels=dt.ArraySize=dt.SampleDesc.Count=1;
        dt.Format=DXGI_FORMAT_D24_UNORM_S8_UINT;dt.BindFlags=D3D11_BIND_DEPTH_STENCIL;
        check(device->CreateTexture2D(&dt,nullptr,&depth.p),"Create stage depth");
        check(device->CreateDepthStencilView(depth.p,nullptr,&depthView.p),"Create depth view");
        native_bloom_kernel(30,bloomWeights);
        load(std::string(assets)+"/visuals.bin");load_effects(std::string(assets)+"/effects.bin");load_circles(std::string(assets)+"/circles.bin");
        for(const char* name:{"stage-simple.bin","stage-2d.bin","select-localized.bin","menu-extra.bin","replay-select.bin","story-select.bin","actor-extra.bin","story-portraits.bin","practice-ui.bin","tutorial-ui.bin","ending-ui.bin"}) {
            const std::string additional=std::string(assets)+"/"+name;
            FILE* additionalFile=std::fopen(additional.c_str(),"rb");
            if(additionalFile){std::fclose(additionalFile);load(additional);}
        }
        for(const auto& supplement:std::array<std::array<const char*,2>,2>{{{{"combat-extra.bin","combat-points.bin"}},{{"ending-type1.bin","ending-type1-points.bin"}}}}) {
            const std::string extra=std::string(assets)+"/"+supplement[0];
            FILE* file=std::fopen(extra.c_str(),"rb");
            if(file){std::fclose(file);const unsigned firstTexture=unsigned(textures.size());load(extra);
                Reader input(std::string(assets)+"/"+supplement[1]);char magic[8];input.read(magic,8);
                if(std::memcmp(magic,"TH155P01",8))throw std::runtime_error("Unsupported supplementary point metadata");
                const unsigned count=input.number();
                for(unsigned i=0;i<count;++i){NativePointMaterial material;input.read(&material,sizeof material);
                    material.texture+=firstTexture;pointMaterials[{int(material.atlas),int(material.emitter)}]=material;}
                if(std::fgetc(input.file)!=EOF)throw std::runtime_error("Trailing supplementary point metadata");
            }
        }
        {
            const std::string name=std::string(assets)+"/stage-models.bin";FILE* file=std::fopen(name.c_str(),"rb");
            if(file){std::fclose(file);Reader input(name);char magic[8];input.read(magic,8);
                if(std::memcmp(magic,"TH155M01",8) || input.number()!=meshes.size())throw std::runtime_error("Stage model binding differs from prepared geometry");
                input.read(canonicalStageWorld,sizeof canonicalStageWorld);
                for(auto& mesh:meshes)input.read(mesh.local,sizeof mesh.local);
                stageBindingAvailable=true;
            }
        }
        {
            stageRanges[0]={0,unsigned(meshes.size())};
            const std::string name=std::string(assets)+"/stage-model-catalog.bin";FILE* file=std::fopen(name.c_str(),"rb");
            if(file){std::fclose(file);Reader input(name);char magic[8];input.read(magic,8);
                if(std::memcmp(magic,"TH155S01",8))throw std::runtime_error("Unsupported stage model catalog");
                stageModels=native_stage_model_load((std::string(assets)+"/stage-model-bindings.bin").c_str());
                const unsigned count=input.number();
                for(unsigned i=0;i<count;++i){const unsigned id=input.number(),length=input.number();std::string path(length,'\0');input.read(&path[0],length);
                    const unsigned first=unsigned(meshes.size());load(std::string(assets)+"/"+path);
                    for(unsigned j=first;j<meshes.size();++j)std::memcpy(meshes[j].local,meshes[j].matrix,sizeof meshes[j].local);
                    if(!stageRanges.emplace(id,std::make_pair(first,unsigned(meshes.size()))).second)throw std::runtime_error("Duplicate stage model identifier");
                }
            }
        }
        {
            NativeEmbeddedMaterials materials;materials.load(std::string(assets)+"/embedded-materials.bin");
            std::vector<unsigned> ids;ids.reserve(materials.textures.size());
            for(const auto& name:materials.textures)ids.push_back(actor_texture(native_actor_image(actor_file((std::string(assets)+"/"+name).c_str()),{})));
            for(auto material:materials.points){if(material.texture!=~0u)material.texture=ids.at(material.texture);pointMaterials[{int(material.atlas),int(material.emitter)}]=material;}
            for(auto material:materials.meshes){if(material.texture!=~0u)material.texture=ids.at(material.texture);
                if(material.secondary!=~0u)material.secondary=ids.at(material.secondary);
                if(material.tertiary!=~0u)material.tertiary=ids.at(material.tertiary);
                embeddedMeshMaterials[{int(material.atlas),int(material.emitter)}]=material;}
        }
        preparedTextureCount=unsigned(textures.size());
        fontAssets=assets;fontRenderer.reset(new NativeFontRenderer(device.p,context.p));reset();
    }
    void load(const std::string& path) {
        Reader input(path);char magic[8];input.read(magic,8);
        if(std::memcmp(magic,"TH155V02",8))throw std::runtime_error("Native graphics must be prepared with the current exporter");
        const unsigned firstTexture=unsigned(textures.size());textures.resize(firstTexture+input.number());
        for(unsigned ti=firstTexture;ti<textures.size();++ti) {
            auto& texture=textures[ti];
            texture.width=input.number();texture.height=input.number();
            const auto format=DXGI_FORMAT(input.number());
            texture.format=format;
            texture.package=path;texture.packageBytes=input.number();texture.packageOffset=std::ftell(input.file);
            std::vector<unsigned char> pixels(texture.packageBytes);input.read(pixels.data(),pixels.size());
            texture.opaqueClient=texture.width==1280 && texture.height==720 &&
                (format==DXGI_FORMAT_R8G8B8A8_UNORM || format==DXGI_FORMAT_B8G8R8A8_UNORM);
            if(texture.opaqueClient) {
                for(size_t i=3;i<pixels.size();i+=4)if(pixels[i]!=255){texture.opaqueClient=false;break;}
            }
            // Keep immutable package offsets. Upload only textures actually bound
            // by a draw; eager upload of every stage exhausts x86 software GPUs.
        }
        unsigned count=input.number();
        for(unsigned i=0;i<count;++i) {
            int atlas=int(input.number()),image=int(input.number());images[{atlas,image}]=firstTexture+input.number();
        }
        count=input.number();
        for(unsigned i=0;i<count;++i) {
            std::array<int,5> key;input.read(key.data(),20);auto& layers=frames[key];layers.resize(input.number());
            input.read(layers.data(),layers.size()*sizeof(Layer));
            for(auto& layer:layers)layer.texture+=firstTexture;
        }
        const unsigned firstMesh=unsigned(meshes.size());meshes.resize(firstMesh+input.number());
        for(unsigned mi=firstMesh;mi<meshes.size();++mi) {
            auto& mesh=meshes[mi];
            input.read(mesh.matrix,64);unsigned vertices=input.number(),indices=input.number();
            std::vector<float> positions(vertices*3),uv(vertices*2);std::vector<unsigned short> indexData(indices);
            input.read(positions.data(),positions.size()*4);input.read(uv.data(),uv.size()*4);input.read(indexData.data(),indices*2);
            std::vector<Vertex> vertexData(vertices);
            for(unsigned i=0;i<vertices;++i)vertexData[i]={positions[i*3],positions[i*3+1],positions[i*3+2],1,uv[i*2],uv[i*2+1]};
            D3D11_BUFFER_DESC desc={};desc.Usage=D3D11_USAGE_IMMUTABLE;desc.ByteWidth=unsigned(vertexData.size()*sizeof(Vertex));desc.BindFlags=D3D11_BIND_VERTEX_BUFFER;
            D3D11_SUBRESOURCE_DATA data={vertexData.data(),0,0};check(device->CreateBuffer(&desc,&data,&mesh.vertices.p),"Upload stage vertices");
            desc.ByteWidth=indices*2;desc.BindFlags=D3D11_BIND_INDEX_BUFFER;data.pSysMem=indexData.data();
            check(device->CreateBuffer(&desc,&data,&mesh.indices.p),"Upload stage indices");
            mesh.batches.resize(input.number());input.read(mesh.batches.data(),mesh.batches.size()*sizeof(Batch));
            for(auto& batch:mesh.batches)if(batch.texture!=~0u)batch.texture+=firstTexture;
        }
        if(std::fgetc(input.file)!=EOF)throw std::runtime_error("Trailing native graphics data");
    }
    ID3D11ShaderResourceView* texture_view(unsigned index) {
        auto& texture=textures.at(index);if(texture.view.p)return texture.view.p;
        Reader input(texture.package);
        if(std::fseek(input.file,texture.packageOffset,SEEK_SET))throw std::runtime_error("Cannot seek prepared texture");
        std::vector<unsigned char> pixels(texture.packageBytes);input.read(pixels.data(),pixels.size());
        D3D11_TEXTURE2D_DESC desc={};desc.Width=texture.width;desc.Height=texture.height;
        desc.MipLevels=desc.ArraySize=desc.SampleDesc.Count=1;desc.Format=texture.format;
        desc.Usage=D3D11_USAGE_IMMUTABLE;desc.BindFlags=D3D11_BIND_SHADER_RESOURCE;
        const bool compressed=texture.format==DXGI_FORMAT_BC1_UNORM || texture.format==DXGI_FORMAT_BC2_UNORM || texture.format==DXGI_FORMAT_BC3_UNORM;
        // The V02 byte count includes the entire packed DDS chain. Legacy
        // packages ending at level zero are still single-level resources.
        D3D11_SUBRESOURCE_DATA data[D3D11_REQ_MIP_LEVELS]={};
        unsigned w=texture.width,h=texture.height;
        size_t offset=0;desc.MipLevels=0;
        for(;;){
            const unsigned pitch=compressed?((w+3)/4)*(texture.format==DXGI_FORMAT_BC1_UNORM?8:16):w*(texture.format==DXGI_FORMAT_B5G5R5A1_UNORM?2:4);
            data[desc.MipLevels++]={pixels.data()+offset,pitch,0};
            offset+=size_t(pitch)*(compressed?(h+3)/4:h);
            if(offset==pixels.size())break;
            if(!compressed || offset>pixels.size() || (w==1 && h==1) || desc.MipLevels==D3D11_REQ_MIP_LEVELS)
                throw std::runtime_error("Invalid prepared texture level size");
            w=w>1?w/2:1;h=h>1?h/2:1;
        }
        Com<ID3D11Texture2D> resource;
        check(device->CreateTexture2D(&desc,data,&resource.p),"Upload native texture");
        check(device->CreateShaderResourceView(resource.p,nullptr,&texture.view.p),"Create native texture view");
        return texture.view.p;
    }
    void load_effects(const std::string& path) {
        Reader input(path);char magic[8];input.read(magic,8);
        if(std::memcmp(magic,"TH155E01",8))throw std::runtime_error("Unsupported native effect metadata");
        unsigned count=input.number();
        for(unsigned i=0;i<count;++i) {
            NativePointMaterial material;input.read(&material,sizeof material);
            pointMaterials[{int(material.atlas),int(material.emitter)}]=material;
        }
        count=input.number();
        for(unsigned i=0;i<count;++i) {
            std::array<int,4> key;input.read(key.data(),16);auto& layers=trailFrames[key];layers.resize(input.number());
            input.read(layers.data(),layers.size()*sizeof(NativeTrailLayer));
        }
        ringTexture=input.number();dashTexture=input.number();
        if(std::fgetc(input.file)!=EOF)throw std::runtime_error("Trailing native effect metadata");
    }
    void load_circles(const std::string& path) {
        Reader input(path);char magic[8];input.read(magic,8);
        if(std::memcmp(magic,"TH155C01",8))throw std::runtime_error("Unsupported native circle metadata");
        const unsigned count=input.number();
        for(unsigned i=0;i<count;++i){std::array<int,5> key;input.read(key.data(),20);
            input.read(&circleFrames[key],sizeof(NativeCircleMaterial));}
        if(std::fgetc(input.file)!=EOF)throw std::runtime_error("Trailing native circle metadata");
    }
    std::uint8_t actorStencilCursor=0;
    void reset() {
        actorFrame=NativeActorFrame();actorStats={};
        actorTextures.clear();textures.resize(preparedTextureCount);
        const float zero[4]={};context->ClearRenderTargetView(bright.output.p,zero);context->ClearRenderTargetView(blur.output.p,zero);
        gauge.clear();channels.clear();battle.clear();fontRows.items.clear();stageDirty=true;missing=0;menuMode=false;
        stageInstances.clear();stageInstancePacket.clear();multiStage=false;stageAccumulating=false;
    }
    void update(const char* packet) {
        if(!std::strncmp(packet,"NEW|",4)){reset();packet+=4;}
        menuMode=std::strncmp(packet,"MENU|",5)==0;
        if(menuMode){
            const char* split=std::strchr(packet+5,'|');
            fontRows=RenderArray::parse(split?std::string(packet+5,split):std::string(packet+5));
            menuFade=split?rows(std::string(split+1))[0]:RenderRow();return;
        }
        channels.clear();const char* start=packet;
        for(const char* p=packet;;++p)if(*p=='|' || !*p){channels.emplace_back(start,p);if(!*p)break;start=p+1;}
        if(channels.size()!=23 && channels.size()!=24)throw std::runtime_error("Native renderer needs the complete battle packet");
        fontRows=channels.size()==24?RenderArray::parse(channels[23]):RenderArray();
        battle=rows(channels[0]);
        if(battle.size()<3 || battle[0].size()!=14)throw std::runtime_error("Native camera packet differs");
        const auto& camera=battle[0];native_camera_projection(float(camera[1]),float(camera[2]),float(camera[10]),float(camera[11]),cameraProjection,float(camera[12]),float(camera[13]));
        for(auto& row:rows(channels[1])) {
            if(row.size()!=21 && row.size()!=24)throw std::runtime_error("Native HUD packet differs");gauge[int(row[0])]=std::move(row);
        }
    }
    void sprite_state(bool byteSampling=false) {
        context->IASetInputLayout(layout.p);context->IASetPrimitiveTopology(D3D11_PRIMITIVE_TOPOLOGY_TRIANGLELIST);
        context->VSSetShader(spriteVS.p,nullptr,0);context->PSSetShader(byteSampling?actorPS.p:spritePS.p,nullptr,0);
        context->VSSetConstantBuffers(0,1,&drawBuffer.p);context->PSSetConstantBuffers(0,1,&drawBuffer.p);context->PSSetSamplers(0,1,&sampler[0].p);
    }
    void effect_draw(unsigned texture,int mode,int blending,int polar=0,const float* local=nullptr,
                     const float* tint=nullptr,D3D11_PRIMITIVE_TOPOLOGY topology=D3D11_PRIMITIVE_TOPOLOGY_TRIANGLELIST,
                     const float* clipMatrix=nullptr,ID3D11BlendState* explicitBlend=nullptr,const unsigned char* cartesian=nullptr,
                     const NativeEmbeddedMeshMaterial* maskedMaterial=nullptr) {
        if(effectStream.empty())return;
        const bool untexturedPoint=mode==6,point=mode>=3 && !untexturedPoint && blending!=6,animated=mode==4,circle=mode==5;
        if(mode>=3)mode=untexturedPoint?2:circle?0:mode-3;
        const unsigned bytes=unsigned(effectStream.size()*sizeof(NativeEffectVertex));
        if(bytes>effectCapacity) {
            if(effectBuffer.p){effectBuffer.p->Release();effectBuffer.p=nullptr;}
            effectCapacity=65536;while(effectCapacity<bytes)effectCapacity*=2;
            D3D11_BUFFER_DESC desc={};desc.ByteWidth=effectCapacity;desc.BindFlags=D3D11_BIND_VERTEX_BUFFER;
            desc.Usage=D3D11_USAGE_DYNAMIC;desc.CPUAccessFlags=D3D11_CPU_ACCESS_WRITE;
            check(device->CreateBuffer(&desc,nullptr,&effectBuffer.p),"Grow effect vertex stream");
        }
        D3D11_MAPPED_SUBRESOURCE mapped;check(context->Map(effectBuffer.p,0,D3D11_MAP_WRITE_DISCARD,0,&mapped),"Map effect vertices");
        std::memcpy(mapped.pData,effectStream.data(),bytes);context->Unmap(effectBuffer.p,0);
        DrawConstants constants={};std::memcpy(constants.matrix,cameraProjection,64);
        if(clipMatrix)std::memcpy(constants.matrix,clipMatrix,64);
        for(int i=0;i<4;++i)constants.color[i]=tint?tint[i]:1;
        constants.options[0]=float(blending);constants.options[1]=float(mode);constants.options[2]=float(polar);
        if(cartesian){
            // A material without a flow map has zero displacement. Retail
            // binds a black fallback. A null SRV can retain prior-frame
            // sampling on Wine, so also disable its contribution explicitly.
            if(maskedMaterial && maskedMaterial->tertiary!=~0u)
                constants.uiOrigin[2]=EffectPoint::real(cartesian+0x9c);
            constants.uiOrigin[3]=1;
        }
        context->UpdateSubresource(drawBuffer.p,0,nullptr,&constants,0,0);
        if(local)context->UpdateSubresource(localBuffer.p,0,nullptr,local,0,0);
        context->VSSetConstantBuffers(0,1,&drawBuffer.p);context->PSSetConstantBuffers(0,1,&drawBuffer.p);
        context->VSSetConstantBuffers(2,1,&localBuffer.p);
        context->IASetInputLayout(untexturedPoint?untexturedPointLayout.p:point?(animated?animatedPointLayout.p:pointLayout.p):effectLayout.p);context->IASetPrimitiveTopology(topology);
        const unsigned strideBytes=sizeof(NativeEffectVertex),offset=0;context->IASetVertexBuffers(0,1,&effectBuffer.p,&strideBytes,&offset);
        context->VSSetShader(untexturedPoint?untexturedPointVS.p:circle?circleVS.p:point?(animated?animatedPointVS.p:pointVS.p):polar==2?worldRingVS.p:effectVS.p,nullptr,0);
        context->PSSetShader(untexturedPoint?(blending==6?untexturedScreenPointPS.p:untexturedPointPS.p):cartesian?cartesianRingPS.p:circle?spritePS.p:point?(animated?animatedPointPS.p:pointPS.p):polar?polarRingPS.p:effectPS.p,nullptr,0);
        context->PSSetSamplers(0,1,&sampler[0].p);
        ID3D11ShaderResourceView* view=mode==2 || texture==~0u?nullptr:texture_view(texture);context->PSSetShaderResources(0,1,&view);
        if(cartesian){ID3D11ShaderResourceView* auxiliary[2]={nullptr,nullptr};
            if(maskedMaterial){if(maskedMaterial->secondary!=~0u)auxiliary[0]=texture_view(maskedMaterial->secondary);
                if(maskedMaterial->tertiary!=~0u)auxiliary[1]=texture_view(maskedMaterial->tertiary);}
            context->PSSetShaderResources(1,2,auxiliary);
            ID3D11SamplerState* samples[2]={sampler[0].p,sampler[0].p};context->PSSetSamplers(1,2,samples);}
        context->OMSetBlendState(explicitBlend?explicitBlend:blending==6?screenBlend.p:blend[blending==1?0:blending==3?2:1].p,nullptr,0xffffffff);
        context->Draw(unsigned(effectStream.size()),0);++effectStats.draw_calls;effectStats.vertices+=unsigned(effectStream.size());
    }
    void menu_point(unsigned texture,const NativeEffectVertex (&vertices)[4],const float* projection) {
        NativeUiVertex projected[4];float left=1280,top=720,right=0,bottom=0;
        for(unsigned i=0;i<4;++i) {
            const float* p=vertices[i].position;
            projected[i]={p[0]*projection[0]+projection[12],p[1]*projection[5]+projection[13],vertices[i].uv[0],vertices[i].uv[1],false};
            const float x=float(double(projected[i].x)*640.+640.),y=float(double(projected[i].y)*-360.+360.);
            left=(std::min)(left,x);right=(std::max)(right,x);top=(std::min)(top,y);bottom=(std::max)(bottom,y);
        }
        NativeUiTriangle triangles[14];
        // The small screen-space particle triangles retain their original
        // interpolation planes outside the viewport (rasterizer guard band).
        const unsigned count=native_ui_triangles(projected,triangles,false,false);
        D3D11_BOX box={UINT((std::max)(0.f,std::floor(left))),UINT((std::max)(0.f,std::floor(top))),0,
            UINT((std::min)(1280.f,std::ceil(right))),UINT((std::min)(720.f,std::ceil(bottom))),1};
        if(!count || box.left>=box.right || box.top>=box.bottom)return;
        context->OMSetRenderTargets(0,nullptr,nullptr);
        context->CopySubresourceRegion(previous.texture.p,0,box.left,box.top,0,frame.texture.p,0,&box);
        select(frame,1280,720,true);context->PSSetShaderResources(1,1,&previous.view.p);
        ID3D11ShaderResourceView* view=texture_view(texture);context->PSSetShaderResources(0,1,&view);
        context->IASetInputLayout(layout.p);context->IASetPrimitiveTopology(D3D11_PRIMITIVE_TOPOLOGY_TRIANGLELIST);
        unsigned stride=sizeof(Vertex),offset=0;context->IASetVertexBuffers(0,1,&quad.p,&stride,&offset);
        context->VSSetShader(spriteVS.p,nullptr,0);context->PSSetShader(menuParticlePS.p,nullptr,0);context->OMSetBlendState(nullptr,nullptr,0xffffffff);
        context->VSSetConstantBuffers(0,1,&drawBuffer.p);context->PSSetConstantBuffers(0,1,&drawBuffer.p);
        DrawConstants constants={};constants.matrix[0]=constants.matrix[5]=constants.matrix[10]=constants.matrix[15]=1;
        // Apply the same nearest-even filter weights as other UI sprites
        // when the cursor emits a textured alpha-blended particle.
        constants.options[0]=1;
        for(unsigned k=0;k<4;++k)constants.color[k]=float((vertices[0].color>>(8*k))&255)/255.f;
        for(unsigned t=0;t<count;++t) {
            Vertex stream[3];for(unsigned j=0;j<3;++j) {
                const auto& v=triangles[t].vertex[j];float x,y;native_ui_snap_position(v.x,v.y,x,y);stream[j]={x,y,.5f,1,v.u,v.v};
            }
            D3D11_MAPPED_SUBRESOURCE mapped;check(context->Map(quad.p,0,D3D11_MAP_WRITE_DISCARD,0,&mapped),"Map menu particle triangle");
            std::memcpy(mapped.pData,stream,sizeof stream);context->Unmap(quad.p,0);
            std::memcpy(constants.uiGradient,triangles[t].dx,8);std::memcpy(constants.uiGradient+2,triangles[t].dy,8);std::memcpy(constants.uiOrigin,triangles[t].origin,8);
            context->UpdateSubresource(drawBuffer.p,0,nullptr,&constants,0,0);context->Draw(3,0);++effectStats.draw_calls;effectStats.vertices+=3;
        }
        ID3D11ShaderResourceView* empty=nullptr;context->PSSetShaderResources(1,1,&empty);
    }
    void points(int atlas,const std::vector<RenderRow>& particles,int firstEmitter=0,int lastEmitter=255,size_t start=0,size_t end=size_t(-1),const float* projection=nullptr,ID3D11BlendState* explicitBlend=nullptr) {
        if(!projection && effectCameraBound)projection=effectProjection;
        const NativePointMaterial* active=nullptr;effectStream.clear();
        auto flush=[&](){if(active)effect_draw(active->texture,active->geometry==4?6:active->animated?4:3,active->blend,0,nullptr,nullptr,D3D11_PRIMITIVE_TOPOLOGY_TRIANGLELIST,projection,active->blend==1?explicitBlend:nullptr);effectStream.clear();};
        end=(std::min)(end,particles.size());
        for(size_t index=start;index<end;++index) {
            const auto& row=particles[index];const int emitter=int(row.at(0));
            if(emitter<firstEmitter || emitter>lastEmitter)continue;
            auto material=pointMaterials.find({atlas,emitter});
            if(material==pointMaterials.end()){++missing;continue;}
            if(!useDriverUiSampling && projection && explicitBlend==uiBlend[0].p && material->second.blend==1 && !material->second.animated && material->second.geometry!=4) {
                flush();active=nullptr;NativeEffectVertex quad[4];
                if(native_point_quad(row,material->second,quad)){menu_point(material->second.texture,quad,projection);++effectStats.point_quads;}
                continue;
            }
            if(active!=&material->second){flush();active=&material->second;}
            if(row.size()<((active->geometry==2 || active->geometry==4)?21u:15u))throw std::runtime_error("Incomplete native point geometry");
            if(active->geometry==4){NativeEffectVertex triangle[3];
                if(native_point_triangle(row,triangle)){effectStream.insert(effectStream.end(),triangle,triangle+3);++pointTriangles;}
                continue;
            }
            NativeEffectVertex quad[4];
            if(native_point_quad(row,*active,quad)){effect_quad(effectStream,quad);++effectStats.point_quads;}
        }
        flush();
    }
    void trail(int atlas,int bank,int motion,int take,const RenderRow& row,const double* tint=nullptr) {
        auto frame=trailFrames.find({{atlas,bank,motion,take}});
        if(frame==trailFrames.end()){++missing;return;}
        for(const auto& layer:frame->second) {
            const auto& texture=textures.at(layer.texture);effectStream.clear();
            native_trail_vertices(row,layer,texture.width,texture.height,effectStream);
            if(effectStream.empty())continue;
            // Retail 559bf8 draws generated_vertex_count - 2: the oldest
            // history pair supports the mesh calculation but is not submitted.
            effectStream.resize(effectStream.size()-2);
            const float color[4]={float(((layer.color>>16)&255)/255.*(tint?tint[0]:1)),float(((layer.color>>8)&255)/255.*(tint?tint[1]:1)),
                float((layer.color&255)/255.*(tint?tint[2]:1)),float((layer.color>>24)/255.*(tint?tint[3]:1))};
            effect_draw(layer.texture,0,2,0,nullptr,color,D3D11_PRIMITIVE_TOPOLOGY_TRIANGLESTRIP);
            ++effectStats.trail_layers;
        }
    }
    void circle(const RenderRow& row,int atlas=5,const float* projection=nullptr) {
        if(row[12]<=0)return;
        const auto found=circleFrames.find({{atlas,int(row[6]),int(row[3]),int(row[4]),0}});
        if(found==circleFrames.end()){++missing;return;}
        const auto& material=found->second;const auto& texture=textures.at(material.texture);
        NativeCircleInput input={};input.segments=material.segments;input.width=texture.width;input.height=texture.height;
        for(int i=0;i<6;++i)input.anime[i]=float(row[13+i]);input.color[0]=render_word(row[19]);input.color[1]=render_word(row[20]);
        native_circle_vertices(input,effectStream);
        const auto world=native_sprite_world(float(row[0]),float(row[1]),float(row[2]),float(row[5]),float(row[7]),float(row[8]));
        const float* m=material.matrix;const NativeSpriteTransform local={m[0],m[1],m[4],m[5],m[12],m[13],1};
        float matrix[16];native_sprite_matrix(world,local,projection?projection:cameraProjection,matrix);
        const float inverse=1.f/255;const float tint[]={float(row[9])*(((material.color>>16)&255)*inverse),
            float(row[10])*(((material.color>>8)&255)*inverse),float(row[11])*((material.color&255)*inverse),
            float(row[12])*((material.color>>24)*inverse)};
        effect_draw(material.texture,5,material.blend,0,nullptr,tint,D3D11_PRIMITIVE_TOPOLOGY_TRIANGLESTRIP,matrix);
        ++effectStats.circle_meshes;
    }
    void ring(const RenderRow& row,bool textured,bool dash=false,const float* projection=nullptr,unsigned texture=~0u,int blending=2,int polar=0) {
        if(!projection && effectCameraBound)projection=effectProjection;
        if(row.at(1)==0 || row[1]==4)return;
        const size_t matrixOffset=dash?20:9;
        if(row.size()!=matrixOffset+16)throw std::runtime_error("Incomplete native ring matrix");
        float matrix[16];for(int i=0;i<16;++i)matrix[i]=float(row[matrixOffset+i]);
        effectStream.clear();native_ring_vertices(row,effectStream,textured,dash);
        effect_draw(texture==~0u?(dash?dashTexture:ringTexture):texture,textured?0:2,blending,polar?polar:textured?2:1,matrix,nullptr,D3D11_PRIMITIVE_TOPOLOGY_TRIANGLELIST,projection);++effectStats.ring_meshes;
    }
    void sparks(const RenderArray& particles,bool wide,bool spiral=false,const float* projection=nullptr) {
        effectStream.clear();
        for(const auto& particle:particles.items) {
            const auto row=particle.numbers();
            if(spiral) {
                for(unsigned i=0;i+1<row.size()/12;++i)
                    for(unsigned n:{1u,4u,0u,4u,3u,0u,0u,3u,2u,3u,5u,2u})effectStream.push_back(native_raw_vertex(row,12*i+4*n));
            } else if(wide) {
                for(size_t i=0;i+16<=row.size();i+=8)
                    for(unsigned n:{0u,2u,1u,1u,2u,3u})effectStream.push_back(native_raw_vertex(row,i+4*n));
            } else {
                for(size_t i=0;i+8<=row.size();i+=4)for(unsigned n:{0u,4u})effectStream.push_back(native_raw_vertex(row,i+n));
            }
        }
        effect_draw(0,2,spiral?1:2,0,nullptr,nullptr,wide || spiral?D3D11_PRIMITIVE_TOPOLOGY_TRIANGLELIST:D3D11_PRIMITIVE_TOPOLOGY_LINELIST,projection?projection:effectCameraBound?effectProjection:nullptr);
        effectStats.spark_vertices+=unsigned(effectStream.size());
    }
    void hit_root(const RenderArray& root,const float* projection=nullptr) {
            const int identity=int(root.items.at(0).value);
            if(identity==-1) {
                const unsigned handle=unsigned(root.items.at(1).value);
                for(const auto& draw:actorFrame.common_effects)if(draw.handle==handle){for(const auto& effect:draw.roots)embedded_root(effect,projection);return;}
                throw std::runtime_error("common PAT draw handle is missing");
            }
            for(const auto& batch:root.items.at(2).items) {
                const int kind=int(batch.items.at(1).value);const auto& particles=batch.items.at(2);
                if(kind==1) {
                    std::vector<RenderRow> data;for(const auto& p:particles.items)data.push_back(p.numbers());points(12+identity,data,0,255,0,size_t(-1),projection);
                } else if(kind==3)for(const auto& p:particles.items)ring(p.numbers(),true,false,projection);
                else sparks(particles,batch.items.at(3).value!=0,false,projection);
            }
    }
    void hits(bool actorOwned=false){for(const auto& root:RenderArray::parse(channels[14]).items)
        if((root.items.size()>3 && root.items[3].value!=0)==actorOwned)hit_root(root);}
    void stun() {
        for(const auto& root:RenderArray::parse(channels[16]).items) {
            std::vector<RenderRow> data;for(const auto& p:root.items.at(0).items)data.push_back(p.numbers());points(19,data);
            sparks(root.items.at(1),false,true);
        }
    }
    void stage_mesh(const Mesh& mesh,const float* world,const float* projection,unsigned material=~0u,bool animated=false) {
        DrawConstants constants={};
        // Match the stage SIMD reduction order before depth interpolation.
        native_font_multiply(world,projection,constants.matrix);
        if(animated){
            for(int row=0;row<4;++row)for(int col=0;col<row;++col)
                std::swap(constants.matrix[col*4+row],constants.matrix[row*4+col]);
            context->VSSetShader(rigidStageVS.p,nullptr,0);
        }
        for(float& c:constants.color)c=1;
        context->UpdateSubresource(drawBuffer.p,0,nullptr,&constants,0,0);
        const unsigned strideBytes=sizeof(Vertex),offset=0;
        context->IASetVertexBuffers(0,1,&mesh.vertices.p,&strideBytes,&offset);
        context->IASetIndexBuffer(mesh.indices.p,DXGI_FORMAT_R16_UINT,0);
        for(const auto& batch:mesh.batches) {
            const auto texture=material==~0u?batch.texture:material;
            ID3D11ShaderResourceView* view=texture==~0u?nullptr:texture_view(texture);
            context->PSSetShaderResources(0,1,&view);context->DrawIndexed(batch.count,batch.first,0);
            ++stageStats.mesh_draw_calls;
            if(material!=~0u)++stageStats.dynamic_material_draw_calls;
            if(animated)++stageStats.animated_mesh_draw_calls;
        }
        if(animated)context->VSSetShader(stageVS.p,nullptr,0);
    }
    void stage_instance(const StageInstance& instance,const float* projection) {
        const auto range=stageRanges.at(instance.asset);
        context->OMSetBlendState(blend[instance.additive?1:0].p,nullptr,0xffffffff);
        for(unsigned offset=0;offset<range.second-range.first;++offset){const auto ordinal=instance.meshOrder.empty()?offset:instance.meshOrder.at(offset);const unsigned i=range.first+ordinal;
            const auto animated=instance.animated.find(ordinal);
            const float* world=animated==instance.animated.end()
                ?instance.nodes[stageModels.at(instance.asset).meshes[ordinal].node].data():animated->second.data();
            const auto material=instance.materials.find(ordinal);
            stage_mesh(meshes[i],world,projection,material==instance.materials.end()?~0u:material->second,animated!=instance.animated.end());}
    }
    void stage_draw() {
        bool changed=stageDirty;float projection[16];
        if(actorFrame.connections){
            if(!actorFrame.has_stage_projection)throw std::runtime_error("Native actor scene stage camera is not connected");
            std::memcpy(projection,actorFrame.stage_projection,64);if(std::memcmp(projection,stageProjection,64))changed=true;
        }else{
            const auto& camera=battle[0];for(int i=0;i<4;++i)if(previousEye[i]!=camera[6+i])changed=true;
            for(int i=0;i<4;++i)previousEye[i]=camera[6+i];
            for(int i=0;i<2;++i){if(previousEye[4+i]!=camera[12+i])changed=true;previousEye[4+i]=camera[12+i];}
            float sine,cosine;EffectMath::quaternionSinCos(float(camera[9])*.5f,sine,cosine);
            const float fy=cosine/sine,fx=fy/(1280.f/720.f),z=300000.f/299999.f;
            float perspective[16]={fx,0,0,0,0,fy,0,0,0,0,z,1,0,0,-z,0};
            const float offset[16]={1,0,0,0,0,1,0,0,0,0,1,0,2.f*(float(camera[12])/1280.f),-2.f*(float(camera[13])/720.f),0,1};
            native_font_multiply(perspective,offset,perspective);
            const float view[16]={-1,0,0,0,0,-1,0,0,0,0,1,0,float(camera[6]),float(camera[7]),-float(camera[8]),1};
            native_font_multiply(view,perspective,projection);
        }
        // A transparent depth writer may leave the previous color visible
        // under an additive pass. Re-execute those draws even at a fixed camera.
        bool accumulate=false;
        if(stageFilterBound && multiStage && stageModelVisible)
            for(const auto& instance:stageInstances)if(instance.additive){accumulate=true;break;}
        if(!changed && !accumulate && !stageAccumulating)return;
        stageDirty=false;
        select(stage,1280,720,true);sprite_state();context->RSSetState(cull.p);
        context->OMSetDepthStencilState(depthOn.p,0);context->OMSetBlendState(blend[0].p,nullptr,0xffffffff);
        context->PSSetShader(spritePS.p,nullptr,0);
        context->VSSetShader(stageVS.p,nullptr,0);
        if(!accumulate || !stageAccumulating){
            const float clear[4]={0,0,0,1};context->ClearRenderTargetView(stage.output.p,clear);
        }
        stageAccumulating=accumulate;
        context->ClearDepthStencilView(depthView.p,D3D11_CLEAR_DEPTH,1,0);
        std::memcpy(stageProjection,projection,sizeof projection);
        if(stageBridge && !stageModelVisible){unbind();return;}
        if(multiStage) {
            auto currentDepth=depthOn.p;
            for(const auto& instance:stageInstances){
                if(instance.foreground)continue;
                // Additive meshes test against the opaque scene without occluding each other.
                auto nextDepth=instance.overlay?depthOff.p:instance.additive?depthRead.p:depthOn.p;
                if(nextDepth!=currentDepth){
                    currentDepth=nextDepth;
                    context->RSSetState(currentDepth==depthOn.p?cull.p:unculled.p);
                    context->OMSetDepthStencilState(currentDepth,0);
                }
                stage_instance(instance,projection);
            }
            unbind();return;
        }
        const auto range=stageRanges.at(0);
        for(unsigned index=range.first;index<range.second;++index) {
            const auto& mesh=meshes[index];
            float model[16];const float* world=mesh.matrix;
            if(stageBridge && !canonicalStage) {
                for(int r=0;r<4;++r)for(int c=0;c<4;++c)
                    model[4*r+c]=((mesh.local[4*r+2]*stageWorld[8+c]+mesh.local[4*r]*stageWorld[c])+
                                  (mesh.local[4*r+3]*stageWorld[12+c]+mesh.local[4*r+1]*stageWorld[4+c]));
                world=model;
            }
            stage_mesh(mesh,world,projection);
        }
        unbind();
    }
    void post(Target& out,Target& source,ID3D11PixelShader* shader,PostConstants& constants,unsigned width,unsigned height,unsigned vertices=3) {
        context->UpdateSubresource(postBuffer.p,0,nullptr,&constants,0,0);
        select(out,width,height);context->PSSetShader(shader,nullptr,0);context->PSSetShaderResources(0,1,&source.view.p);
        context->Draw(vertices,0);unbind();
    }
    void menu_overlay(float red,float green,float blue,float opacity,bool spriteAlpha,ID3D11ShaderResourceView* sprite=nullptr) {
        PostConstants fade={};
        fade.parameters[0]=red;fade.parameters[1]=green;fade.parameters[2]=blue;fade.parameters[3]=opacity;
        fade.weights[0]=spriteAlpha?1.f:0.f;
        fade.weights[1]=sprite?1.f:0.f;
        if(sprite)context->PSSetShaderResources(1,1,&sprite);
        context->RSSetState(unculled.p);context->OMSetDepthStencilState(depthOff.p,0);
        context->VSSetShader(postVS.p,nullptr,0);context->IASetInputLayout(nullptr);
        context->IASetPrimitiveTopology(D3D11_PRIMITIVE_TOPOLOGY_TRIANGLELIST);
        context->PSSetConstantBuffers(1,1,&postBuffer.p);context->OMSetBlendState(nullptr,nullptr,0xffffffff);
        post(previous,frame,menuFadePS.p,fade,1280,720);
        std::swap(previous,frame);
    }
    void background(bool visible) {
        if(!visible){const float black[4]={0,0,0,1};context->ClearRenderTargetView(frame.output.p,black);return;}
        stage_draw();context->RSSetState(unculled.p);context->OMSetDepthStencilState(depthOff.p,0);
        context->VSSetShader(postVS.p,nullptr,0);context->IASetInputLayout(nullptr);
        context->IASetPrimitiveTopology(D3D11_PRIMITIVE_TOPOLOGY_TRIANGLELIST);
        context->PSSetConstantBuffers(1,1,&postBuffer.p);
        ID3D11SamplerState* states[]={sampler[0].p,sampler[1].p,sampler[2].p};context->PSSetSamplers(0,3,states);
        if(!stageFilterBound){
            // bg23 connects its models directly;it declares no RenderTarget/Filter.
            PostConstants direct={};context->OMSetBlendState(nullptr,nullptr,0xffffffff);
            context->PSSetShaderResources(1,1,&stage.view.p);post(frame,stage,presentPS.p,direct,1280,720);return;
        }
        PostConstants constants={};constants.parameters[0]=bloomThreshold;constants.parameters[1]=1.f/(1.f-bloomThreshold);constants.parameters[2]=bloomAlpha;
        context->OMSetBlendState(blend[0].p,nullptr,0xffffffff);post(bright,stage,extractPS.p,constants,bloomWidth,bloomHeight);
        context->OMSetBlendState(nullptr,nullptr,0xffffffff);
        std::memcpy(constants.weights,bloomWeights,sizeof bloomWeights);
        context->VSSetConstantBuffers(1,1,&postBuffer.p);
        context->VSSetShader(blurVS.p,nullptr,0);
        context->IASetPrimitiveTopology(D3D11_PRIMITIVE_TOPOLOGY_TRIANGLESTRIP);
        // InitBloom's count describes successively smaller targets. The
        // stage compositor samples only level zero, after one blur per axis.
        constants.stride[0]=1.f/bloomWidth;constants.stride[1]=0;post(blur,bright,blurPS.p,constants,bloomWidth,bloomHeight,4);
        constants.stride[0]=0;constants.stride[1]=1.f/bloomHeight;post(bright,blur,blurPS.p,constants,bloomWidth,bloomHeight,4);
        context->VSSetShader(postVS.p,nullptr,0);
        context->IASetPrimitiveTopology(D3D11_PRIMITIVE_TOPOLOGY_TRIANGLELIST);
        context->PSSetShaderResources(1,1,&bright.view.p);
        constants.parameters[3]=bloomStrength;
        post(frame,stage,presentPS.p,constants,1280,720);
    }
    void stage_spec(const RenderRow& fade) {
        const bool animated=fade.size()>10 && fade[9]==6;
        const bool extended=fade.size()>10 && (fade[9]==5 || animated);
        const bool multiple=fade.size()>10 && (fade[9]==4 || extended);
        const bool bridge=fade.size()>10 && (fade[9]==1 || multiple);
        const bool visible=!bridge || fade[10]!=0;
        const unsigned instances=multiple?unsigned(fade[10]):0;
        const size_t post=11+21*instances;size_t stageFields=multiple?post+9:bridge && visible?40:11;
        if(extended){size_t at=stageFields;at+=1+4*unsigned(fade.at(at));const unsigned orders=unsigned(fade.at(at++));
            for(unsigned i=0;i<orders;++i){const auto n=unsigned(fade.at(at+1));at+=2+n;}
            if(animated)at+=1+18*unsigned(fade.at(at));stageFields=at;}
        if(multiStage!=multiple){stageDirty=true;multiStage=multiple;}
        effectCameraBound=fade.size()==stageFields+20 && fade[stageFields]==3;
        const bool slots=effectCameraBound || (fade.size()==stageFields+4 && fade[stageFields]==2);
        if(effectCameraBound)for(unsigned i=0;i<16;++i)effectProjection[i]=float(fade[stageFields+4+i]);
        actorVisible=!slots || fade[stageFields+1]!=0;
        infoVisible=!slots || fade[stageFields+2]!=0;
        if(stageBridge!=bridge || stageModelVisible!=visible)stageDirty=true;
        stageBridge=bridge;stageModelVisible=visible;
        const bool previousFilter=stageFilterBound;
        stageFilterBound=true;
        unsigned width=128,height=72;float radius=30,strength=2,alpha=.2f,threshold=.7f;
        if(multiple) {
            if(fade.size()!=stageFields && !slots)throw std::runtime_error("Incomplete stage instance packet");
            RenderRow state(fade.begin()+11,fade.begin()+post);
            if(extended)state.insert(state.end(),fade.begin()+post+9,fade.begin()+stageFields);
            if(state!=stageInstancePacket){
                stageDirty=true;stageInstancePacket=std::move(state);stageInstances.clear();
                for(unsigned i=0;i<instances;++i){const size_t at=11+21*i;StageInstance instance={};instance.asset=unsigned(fade[at]);instance.additive=fade[at+4]==1;instance.overlay=fade[at+4]==2;instance.foreground=fade[at+4]==3;
                    stageRanges.at(instance.asset);for(unsigned k=0;k<16;++k)instance.world[k]=float(fade[at+5+k]);instance.nodes=native_stage_node_transforms(stageModels.at(instance.asset),instance.world);
                    stageInstances.push_back(std::move(instance));}
                if(extended){size_t at=post+9;const unsigned count=unsigned(fade[at++]);
                    for(unsigned i=0;i<count;++i){auto& instance=stageInstances.at(unsigned(fade[at]));const auto mesh=unsigned(fade[at+1]);const auto range=stageRanges.at(instance.asset);
                        if(mesh>=range.second-range.first)throw std::runtime_error("Stage material mesh is outside its model");
                        instance.materials[mesh]=images.at({int(fade[at+2]),int(fade[at+3])});at+=4;}
                    const unsigned orders=unsigned(fade[at++]);for(unsigned i=0;i<orders;++i){auto& instance=stageInstances.at(unsigned(fade[at++]));const auto count=unsigned(fade[at++]);const auto range=stageRanges.at(instance.asset);
                        if(count!=range.second-range.first)throw std::runtime_error("Stage mesh order has an incomplete model");
                        for(unsigned k=0;k<count;++k){const auto ordinal=unsigned(fade[at++]);if(ordinal>=count)throw std::runtime_error("Stage mesh order is outside its model");instance.meshOrder.push_back(ordinal);}}
                    if(animated){const auto count=unsigned(fade[at++]);for(unsigned i=0;i<count;++i){auto& instance=stageInstances.at(unsigned(fade[at++]));const auto mesh=unsigned(fade[at++]);const auto range=stageRanges.at(instance.asset);
                        if(mesh>=range.second-range.first)throw std::runtime_error("Animated stage mesh is outside its model");
                        auto& matrix=instance.animated[mesh];for(unsigned k=0;k<16;++k)matrix[k]=float(fade[at++]);}}
                }
            }
            width=unsigned(fade[post+2]);height=unsigned(fade[post+3]);
            radius=float(fade[post+5]);strength=float(fade[post+6]);alpha=float(fade[post+7]);threshold=float(fade[post+8]);
            stageFilterBound=fade[post]!=0 && fade[post+1]!=0 && width!=0 && height!=0;
        } else if(bridge && visible) {
            if((fade.size()!=40 && !slots) || fade[11]!=0 || fade[12]!=0 || fade[13]!=0 || fade[14]!=1 || !stageBindingAvailable)
                throw std::runtime_error("Stage controller does not match prepared shrine model");
            canonicalStage=true;
            for(int i=0;i<16;++i){float v=float(fade[15+i]);if(stageWorld[i]!=v)stageDirty=true;stageWorld[i]=v;if(v!=canonicalStageWorld[i])canonicalStage=false;}
            width=unsigned(fade[33]);height=unsigned(fade[34]);
            radius=float(fade[36]);strength=float(fade[37]);alpha=float(fade[38]);threshold=float(fade[39]);
        }
        if(!stageFilterBound)return;
        if(width!=bloomWidth || height!=bloomHeight){bright=Target();blur=Target();target(bright,width,height);target(blur,width,height);}
        else if(!previousFilter || radius!=bloomRadius || strength!=bloomStrength || alpha!=bloomAlpha || threshold!=bloomThreshold){
            // A new bloom setup can reuse the same target dimensions. Extraction
            // blends against the previous bright pass, so discard its history.
            const float zero[4]={};context->ClearRenderTargetView(bright.output.p,zero);
        }
        bloomWidth=width;bloomHeight=height;bloomStrength=strength;bloomAlpha=alpha;bloomThreshold=threshold;
        if(radius!=bloomRadius){bloomRadius=radius;native_bloom_kernel(radius,bloomWeights);}
    }
    void rectangle(unsigned texture,double sx,double sy,double width,double height,const Transform& matrix,
                   unsigned argb,double opacity,int mode,double red=1,double green=1,double blue=1,double skewX=0,double skewY=0,bool byteSampling=false,
                   const float* clipMatrix=nullptr,ID3D11BlendState* explicitBlend=nullptr,ID3D11PixelShader* explicitPS=nullptr,const std::array<NativeDynamicVertex,4>* dynamicQuad=nullptr) {
        // Transparent retail draws still replace destination alpha.
        if(dynamicQuad?(width==0 || height==0):(width<=0 || height<=0))return;
        auto& image=textures.at(texture);Vertex vertices[6];const int order[]={0,1,2,2,1,3};
        const unsigned vertexCount=clipMatrix?4:6;
        const float du=1.f/image.width,dv=1.f/image.height;
        const double corners[4][2]={{-.5*skewX,-.5*skewY},{width-.5*skewX,.5*skewY},
            {.5*skewX,height-.5*skewY},{width+.5*skewX,height+.5*skewY}};
        for(unsigned i=0;i<vertexCount;++i) {
            int k=clipMatrix?int(i):order[i];double x=dynamicQuad?(*dynamicQuad)[k].x:corners[k][0],y=dynamicQuad?(*dynamicQuad)[k].y:corners[k][1];
            vertices[i]={float(matrix.a*x+matrix.c*y+matrix.x),float(matrix.b*x+matrix.d*y+matrix.y),0,1,
                clipMatrix?float(sx+(k%2?width:0))*du:float((sx+(k%2?width:0))/image.width),
                clipMatrix?float(sy+(k/2?height:0))*dv:float((sy+(k/2?height:0))/image.height)};
            if(dynamicQuad){vertices[i].u=(*dynamicQuad)[k].u;vertices[i].v=(*dynamicQuad)[k].v;}
        }
        D3D11_MAPPED_SUBRESOURCE mapped;
        DrawConstants constants={};constants.matrix[0]=1.f/640;constants.matrix[5]=-1.f/360;
        constants.matrix[10]=constants.matrix[15]=1;constants.matrix[12]=-1;constants.matrix[13]=1;
        if(clipMatrix)std::memcpy(constants.matrix,clipMatrix,64);
        constants.color[0]=float(((argb>>16)&255)/255.*red);constants.color[1]=float(((argb>>8)&255)/255.*green);
        constants.color[2]=float((argb&255)/255.*blue);constants.color[3]=float(opacity);
        constants.options[0]=float(mode);
#ifdef TH155_TEST_UI_GPU_INPUT_TRACE
        if(clipMatrix)UiGpuInputTrace::record(texture,image.width,image.height,unsigned(explicitPS!=nullptr),&constants,vertices);
#endif
        if(drawingHud)constants.options[1]=float(hudFilter);
        if(explicitPS==uiTintPS.p) {
            const float span=(image.width-.5f)*du;
            constants.options[1]=1.f-span;
            context->PSSetConstantBuffers(0,1,&drawBuffer.p);
        }
        if(useDriverUiSampling && (explicitPS==uiInterpolatedPS.p || explicitPS==menuParticlePS.p)) {
            // Sprite uses border addressing. PAT layers retain their wrap sampler.
            if(explicitPS==uiInterpolatedPS.p)context->PSSetSamplers(0,1,&uiSpriteSampler.p);
            context->PSSetShader(spritePS.p,nullptr,0);
            explicitPS=nullptr;
            if(explicitBlend==uiAddBlend.p)explicitBlend=uiBlend[1].p;
        }
        if(explicitPS==uiInterpolatedPS.p || explicitPS==menuParticlePS.p || explicitPS==backgroundPS.p) {
            NativeUiVertex projected[4];NativeUiTriangle triangles[14];
            for(unsigned i=0;i<4;++i)projected[i]={
                vertices[i].x*clipMatrix[0]+vertices[i].y*clipMatrix[4]+clipMatrix[12],
                vertices[i].x*clipMatrix[1]+vertices[i].y*clipMatrix[5]+clipMatrix[13],vertices[i].u,vertices[i].v};
            const unsigned count=native_ui_triangles(projected,triangles);
#ifdef TH155_TEST_UI_GPU_INPUT_TRACE
            UiGpuInputTrace::triangles(triangles,count);
#endif
            const bool alpha=(explicitPS==uiInterpolatedPS.p || explicitPS==menuParticlePS.p) && explicitBlend!=uiAddBlend.p;
            constants.options[0]=explicitPS==menuParticlePS.p?float(mode):alpha?1.f:2.f;
            if(alpha) {
                float left=1280,top=720,right=0,bottom=0;
                for(unsigned i=0;i<4;++i) {
                    const float x=projected[i].x*640.f+640.f,y=projected[i].y*-360.f+360.f;
                    left=(std::min)(left,x);right=(std::max)(right,x);top=(std::min)(top,y);bottom=(std::max)(bottom,y);
                }
                D3D11_BOX box={UINT((std::max)(0.f,std::floor(left))),UINT((std::max)(0.f,std::floor(top))),0,
                    UINT((std::min)(1280.f,std::ceil(right))),UINT((std::min)(720.f,std::ceil(bottom))),1};
                if(!count || box.left>=box.right || box.top>=box.bottom)return;
                context->OMSetRenderTargets(0,nullptr,nullptr);
                context->CopySubresourceRegion(previous.texture.p,0,box.left,box.top,0,frame.texture.p,0,&box);
                select(frame,1280,720,true);context->PSSetShaderResources(1,1,&previous.view.p);
            }
            std::memset(constants.matrix,0,sizeof constants.matrix);
            constants.matrix[0]=constants.matrix[5]=constants.matrix[10]=constants.matrix[15]=1;
            context->PSSetConstantBuffers(0,1,&drawBuffer.p);
            const unsigned strideBytes=sizeof(Vertex),offset=0;context->IASetVertexBuffers(0,1,&quad.p,&strideBytes,&offset);
            context->IASetPrimitiveTopology(D3D11_PRIMITIVE_TOPOLOGY_TRIANGLELIST);
            ID3D11ShaderResourceView* view=texture_view(texture);context->PSSetShaderResources(0,1,&view);context->PSSetShader(explicitPS,nullptr,0);
            context->OMSetBlendState(alpha?nullptr:explicitBlend,nullptr,0xffffffff);
            for(unsigned i=0;i<count;++i) {
                const auto& t=triangles[i];
                for(unsigned j=0;j<3;++j)vertices[j]={t.vertex[j].x,t.vertex[j].y,.5f,1,t.vertex[j].u,t.vertex[j].v};
                check(context->Map(quad.p,0,D3D11_MAP_WRITE_DISCARD,0,&mapped),"Map clipped UI vertices");
                std::memcpy(mapped.pData,vertices,3*sizeof(Vertex));context->Unmap(quad.p,0);
                std::memcpy(constants.uiGradient,t.dx,8);std::memcpy(constants.uiGradient+2,t.dy,8);
                std::memcpy(constants.uiOrigin,t.origin,8);
                context->UpdateSubresource(drawBuffer.p,0,nullptr,&constants,0,0);context->Draw(3,0);
            }
            if(alpha){ID3D11ShaderResourceView* empty=nullptr;context->PSSetShaderResources(1,1,&empty);}
            return;
        }
        check(context->Map(quad.p,0,D3D11_MAP_WRITE_DISCARD,0,&mapped),"Map sprite vertices");
        std::memcpy(mapped.pData,vertices,vertexCount*sizeof(Vertex));context->Unmap(quad.p,0);
        context->UpdateSubresource(drawBuffer.p,0,nullptr,&constants,0,0);
        const unsigned strideBytes=sizeof(Vertex),offset=0;context->IASetVertexBuffers(0,1,&quad.p,&strideBytes,&offset);
        ID3D11ShaderResourceView* view=texture_view(texture);context->PSSetShaderResources(0,1,&view);
        if(drawingHud) {
            float left=1280,top=720,right=0,bottom=0;
            for(const auto& v:vertices){left=(std::min)(left,v.x);top=(std::min)(top,v.y);right=(std::max)(right,v.x);bottom=(std::max)(bottom,v.y);}
            if(left>=1280 || top>=720 || right<=0 || bottom<=0)return;
            D3D11_BOX box={unsigned((std::max)(0.f,std::floor(left))),unsigned((std::max)(0.f,std::floor(top))),0,
                unsigned((std::min)(1280.f,std::ceil(right))),unsigned((std::min)(720.f,std::ceil(bottom))),1};
            if(box.left>=box.right || box.top>=box.bottom)return;
            context->OMSetRenderTargets(0,nullptr,nullptr);
            context->CopySubresourceRegion(previous.texture.p,0,box.left,box.top,0,frame.texture.p,0,&box);
            select(frame);context->PSSetShaderResources(1,1,&previous.view.p);
            context->PSSetShader(hudPS.p,nullptr,0);context->PSSetConstantBuffers(0,1,&drawBuffer.p);
            context->OMSetBlendState(nullptr,nullptr,0xffffffff);context->Draw(6,0);
            ID3D11ShaderResourceView* empty=nullptr;context->PSSetShaderResources(1,1,&empty);
        } else {
            const int index=mode==2?1:mode==3?2:0;
            //PAT stores the fixed blend slot,not an EFT technique index.
            //4b4f01 forwards it unchanged;slot5 also selects the alpha-zero
            //discard shader and disables color writes for the stencil mask.
            if(mode==4 && !explicitBlend)explicitBlend=multiplyBlend.p;
            if(mode==5 && !explicitPS){explicitPS=stencilPS.p;explicitBlend=noColourBlend.p;}
            if(explicitPS)context->PSSetShader(explicitPS,nullptr,0);
            context->OMSetBlendState(explicitBlend?explicitBlend:mode==0?nullptr:(byteSampling?actorBlend[index].p:blend[index].p),nullptr,0xffffffff);context->Draw(vertexCount,0);
            if(mode==4)++patMultiplyDraws;else if(mode==5)++patMaskDraws;
        }
    }
    void layers(int atlas,int bank,int motion,int take,int key,const Transform& transform,double opacity=1,
                double clip=-1,double red=1,double green=1,double blue=1,bool rawSampling=false,const NativeSpriteTransform* world=nullptr,const float* projection=nullptr,
                const float* uiMatrix=nullptr,ID3D11BlendState* explicitBlend=nullptr,ID3D11PixelShader* explicitPS=nullptr,bool uiMaterialBlend=false,const float* uiProjection=nullptr) {
        auto found=frames.find({{atlas,motion,take,key,bank}});
        if(found==frames.end()){++missing;return;}
        for(const auto& layer:found->second) {
            // The PAT key alpha controls submission; parent alpha may be zero or negative.
            if(uiMaterialBlend && !(layer.color>>24))continue;
            // Retail PAT sprites use Sample*color before fixed-function blend,
            // including BGRA8 projectile layers. Keep the legacy path aligned
            // with draw_actor instead of quantizing/premultiplying twice.
            const bool byteSampling=false;
            sprite_state(byteSampling);
            if(world || uiMatrix){context->VSSetShader(stageVS.p,nullptr,0);context->IASetPrimitiveTopology(D3D11_PRIMITIVE_TOPOLOGY_TRIANGLESTRIP);}
            const float* v=layer.values;Transform local;local.a=v[4];local.b=v[5];local.c=v[6];local.d=v[7];local.x=v[8];local.y=v[9];
            Transform matrix=transform.then(local);double width=v[2];
            if(clip>=0 && clip<width && matrix.a!=0)width=(std::ceil(matrix.x+matrix.a*clip-.5)-matrix.x)/matrix.a;
            float wvp[16];
            if(world){const NativeSpriteTransform frame={v[4],v[5],v[6],v[7],v[8],v[9],1};
                native_sprite_matrix(*world,frame,projection?projection:cameraProjection,wvp);matrix=Transform();}
            if(uiMatrix){const float local[]={v[4],v[5],0,0,v[6],v[7],0,0,0,0,1,0,v[8],v[9],0,1};
                // PAT local*UI world is rounded before the screen projection.
                native_font_multiply(local,uiMatrix,wvp);if(uiProjection)native_font_multiply(wvp,uiProjection,wvp);matrix=Transform();}
            auto* layerBlend=explicitBlend;
            if(uiMaterialBlend && !layerBlend)layerBlend=uiBlend[layer.blend==2?1:layer.blend==3?2:0].p;
            auto* layerPS=explicitPS;
            if(uiMaterialBlend && layer.blend>=1 && layer.blend<=3 && !layerPS)layerPS=menuParticlePS.p;
            rectangle(layer.texture,v[0],v[1],width,v[3],matrix,layer.color,opacity*((layer.color>>24)/255.),layer.blend,red,green,blue,layer.skew[0],layer.skew[1],byteSampling,(world || uiMatrix)?wvp:nullptr,layerBlend,layerPS);
        }
    }
    void actor(int atlas,int bank,int motion,int take,int key,double x,double y,double direction,double sx=1,double sy=1,
               double rz=0,double red=1,double green=1,double blue=1,double opacity=1,bool rawSampling=false,const float* projection=nullptr) {
        const auto world=native_sprite_world(float(x),float(y),float(direction),float(sx),float(sy),float(rz));
        layers(atlas,bank,motion,take,key,Transform(),opacity,-1,red,green,blue,rawSampling,&world,projection);
    }
    unsigned actor_texture(const std::shared_ptr<NativeActorImage>& source){
        auto found=actorTextures.find(source);if(found!=actorTextures.end())return found->second;
        Texture texture={};texture.width=source->width;texture.height=source->height;texture.format=DXGI_FORMAT(source->format);
        D3D11_TEXTURE2D_DESC desc={};desc.Width=texture.width;desc.Height=texture.height;desc.MipLevels=unsigned(source->levels.size());desc.ArraySize=desc.SampleDesc.Count=1;
        desc.Format=texture.format;desc.Usage=D3D11_USAGE_IMMUTABLE;desc.BindFlags=D3D11_BIND_SHADER_RESOURCE;
        std::vector<D3D11_SUBRESOURCE_DATA> data;data.reserve(source->levels.size());for(const auto& level:source->levels)data.push_back({source->pixels.data()+level.offset,level.pitch,0});Com<ID3D11Texture2D> resource;
        check(device->CreateTexture2D(&desc,data.data(),&resource.p),"Upload runtime actor texture");
        check(device->CreateShaderResourceView(resource.p,nullptr,&texture.view.p),"Create runtime actor texture view");
        const unsigned index=unsigned(textures.size());textures.push_back(std::move(texture));actorTextures.emplace(source,index);return index;
    }
    unsigned auxiliary_points(NativeEmbeddedRoot::Emitter& emitter,unsigned atlas,const NativeEmbeddedMeshMaterial& material,const float* projection){
        const auto& pointMaterial=pointMaterials.at({int(atlas),int(emitter.clock.index)});
        const auto& rows=emitter.draw_points();effectStream.clear();
        for(size_t i=0;i<rows.size();++i){NativeEffectVertex quad[4];
            if(native_auxiliary_point_quad(emitter.points[i],rows[i],pointMaterial,quad)){effect_quad(effectStream,quad);++effectStats.point_quads;}}
        if(effectStream.empty())return 0;
        //Original package8263b8(shader10) has the same mask/flow/log-exp
        //pixel operations as the existing Cartesian material. The secondary
        //mask stays bound even when the flow map is absent.
        effect_draw(material.texture,0,material.blend,0,nullptr,nullptr,D3D11_PRIMITIVE_TOPOLOGY_TRIANGLELIST,
            projection,nullptr,emitter.clock.descriptor,&material);
        return 1;
    }
    unsigned embedded_root(const std::shared_ptr<NativeEmbeddedRoot>& root,const float* projection=nullptr) {
        // PAT6 uses the camera committed by its render slot, including the
        // screen camera for ROUND/FIGHT. World EFT callers keep the bound camera.
        if(!projection && effectCameraBound)projection=effectProjection;
        unsigned draws=0;if(root && !root->terminated){
                //4cda10 ignores the Actor's tint/shader and dispatches the
                // root's own materials against the connected effect camera.
                context->OMSetDepthStencilState(depthOff.p,0);
                for(auto& emitter:root->emitters){
                    struct DrawObservation {
                        NativeEmbeddedObservation::Emitter* target;const unsigned& total;unsigned before;
                        ~DrawObservation(){if(target)target->draws+=total-before;}
                    } observation={emitter->observation,effectStats.draw_calls,effectStats.draw_calls};
                    if(emitter->shine){
                        const auto& material=embeddedMeshMaterials.at({int(root->resource->atlas),int(emitter->clock.index)});
                        emitter->draw_shine(effectStream);if(!effectStream.empty()){effect_draw(0,2,material.blend,0,nullptr,nullptr,D3D11_PRIMITIVE_TOPOLOGY_TRIANGLELIST,projection,material.blend==6?nullptr:uiBlend[material.blend==1?0:1].p);++effectStats.shine_meshes;++draws;}
                    }else if(emitter->spirals && !emitter->spirals->liveSlots.empty()){
                        const auto& material=embeddedMeshMaterials.at({int(root->resource->atlas),int(emitter->clock.index)});
                        const auto descriptor=emitter->clock.descriptor;const bool textured=EffectPoint::dword(descriptor+8)!=0;
                        effectStream.clear();const float camera[]={0,0,-1};
                        for(unsigned slot:emitter->spirals->liveSlots)
                            native_spiral_vertices(emitter->spirals->particles[slot],camera,effectStream,textured?descriptor:nullptr);
                        if(!effectStream.empty()){
                            effect_draw(textured?material.texture:0,textured?0:2,material.blend,0,nullptr,nullptr,D3D11_PRIMITIVE_TOPOLOGY_TRIANGLELIST,
                                projection,textured || material.blend==6?nullptr:uiBlend[material.blend==1?0:1].p);
                            effectStats.spark_vertices+=unsigned(effectStream.size());++effectStats.spiral_meshes;++draws;
                        }
                    }else if(!emitter->sparks.empty()){
                        const auto& material=embeddedMeshMaterials.at({int(root->resource->atlas),int(emitter->clock.index)});
                        effectStream.clear();const auto descriptor=emitter->clock.descriptor;
                        const bool textured=EffectPoint::dword(descriptor+8)!=0;
                        const bool wide=textured || ::fabs(EffectPoint::real(descriptor+0x124))+::fabs(EffectPoint::real(descriptor+0x12c))>=0.00001f;
                        const unsigned stride=textured?6:4;
                        for(const auto& spark:emitter->sparks){auto& words=emitter->sparkWords;words.clear();if(!(textured?spark.texturedVertices(words):spark.vertices(words)))throw std::runtime_error("PAT6 spark geometry is not implemented");
                            auto vertex=[&](unsigned i){NativeEffectVertex v={};memcpy(v.position,words.data()+i,12);v.color=words[i+3];if(textured)memcpy(v.uv,words.data()+i+4,8);return v;};
                            if(wide){for(unsigned i=0;i+4*stride<=words.size();i+=2*stride)for(unsigned n:{0u,2u,1u,1u,2u,3u})effectStream.push_back(vertex(i+stride*n));}
                            else {for(unsigned i=0;i+8<=words.size();i+=4)for(unsigned n:{0u,4u})effectStream.push_back(vertex(i+n));}
                        }
                        effect_draw(textured?material.texture:0,textured?0:2,material.blend,0,nullptr,nullptr,wide?D3D11_PRIMITIVE_TOPOLOGY_TRIANGLELIST:D3D11_PRIMITIVE_TOPOLOGY_LINELIST,
                            projection,textured || material.blend==6?nullptr:uiBlend[material.blend==1?0:1].p);
                        effectStats.spark_vertices+=unsigned(effectStream.size());if(!effectStream.empty())++effectStats.embedded_spark_meshes;++draws;
                    }else if(emitter->orb){
                        const auto& material=embeddedMeshMaterials.at({int(root->resource->atlas),int(emitter->clock.index)});
                        emitter->draw_orb(effectStream);
                        effect_draw(material.texture,0,material.blend,0,nullptr,nullptr,D3D11_PRIMITIVE_TOPOLOGY_TRIANGLELIST,
                            projection);++draws;
                    }else if(emitter->ring){
                        if(!emitter->ring->phase)continue;
                        const bool textured=EffectPoint::dword(emitter->clock.descriptor+8)!=0;
                        auto material=embeddedMeshMaterials.find({int(root->resource->atlas),int(emitter->clock.index)});
                        if(textured && material==embeddedMeshMaterials.end())throw std::runtime_error("missing PAT6 textured ring material");
                        if(EffectRing::maskedWorldMeshSupported(emitter->clock.descriptor) ||
                           ((EffectPoint::dword(emitter->clock.descriptor+0xdc)&8) && !emitter->ring->billboard)){
                            native_masked_ring_vertices(*emitter->ring,effectStream);float local[16];
                            native_world_ring_matrix(*emitter->ring,emitter->context.matrix,local);
                            effect_draw(material->second.texture,0,material->second.blend,2,local,nullptr,D3D11_PRIMITIVE_TOPOLOGY_TRIANGLELIST,
                                projection,nullptr,emitter->clock.descriptor,&material->second);
                            ++effectStats.ring_meshes;++effectStats.world_ring_meshes;++draws;continue;
                        }
                        if(!textured && !emitter->ring->billboard){
                            native_world_ring_vertices(*emitter->ring,effectStream);float local[16];native_world_ring_matrix(*emitter->ring,emitter->context.matrix,local);
                            effect_draw(0,2,material->second.blend,2,local,nullptr,D3D11_PRIMITIVE_TOPOLOGY_TRIANGLELIST,
                                projection,uiBlend[material->second.blend==1?0:1].p);
                            ++effectStats.ring_meshes;++effectStats.world_ring_meshes;++draws;continue;
                        }
                        if(!textured){
                            native_embedded_ring_vertices(*emitter->ring,effectStream);float local[16];
                            emitter->ring->matrix(emitter->context.matrix[12],emitter->context.matrix[13],emitter->context.matrix[14],local);
                            effect_draw(0,2,material->second.blend,1,local,nullptr,D3D11_PRIMITIVE_TOPOLOGY_TRIANGLELIST,
                                projection);++effectStats.ring_meshes;++draws;continue;
                        }
                        if(EffectPoint::dword(emitter->clock.descriptor+0xdc)&8){
                            native_cartesian_ring_vertices(*emitter->ring,effectStream);float local[16];
                            emitter->ring->matrix(emitter->context.matrix[12],emitter->context.matrix[13],emitter->context.matrix[14],local);
                            effect_draw(material->second.texture,0,material->second.blend,1,local,nullptr,D3D11_PRIMITIVE_TOPOLOGY_TRIANGLELIST,
                                projection,nullptr,emitter->clock.descriptor);
                            ++effectStats.ring_meshes;++effectStats.cartesian_ring_meshes;++draws;continue;
                        }
                        // Retail type3/package810bc8 maps polar X/Z to screen
                        // X/Y;type2/package813608 retains the world X/Z plane.
                        ring(emitter->draw_ring(),textured,textured,projection,material==embeddedMeshMaterials.end()?~0u:material->second.texture,material==embeddedMeshMaterials.end()?2:material->second.blend,emitter->ring->billboard?1:2);++draws;}
                    else if(!emitter->points.empty()){
                        auto auxiliary=embeddedMeshMaterials.find({int(root->resource->atlas),int(emitter->clock.index)});
                        if(auxiliary!=embeddedMeshMaterials.end())draws+=auxiliary_points(*emitter,root->resource->atlas,auxiliary->second,projection);
                        else{points(int(root->resource->atlas),emitter->draw_points(),0,255,0,size_t(-1),projection);++draws;}}}
        }return draws;
    }
    void composite_rectangle(unsigned texture,const ActorPatternLayer& layer,const ActorPatternLayerKey& frameKey,
                             const NativeCompositeSource& source,const NativeCompositeSource* paired,
                             const float* wvp,const float* color,bool stencil){
        const unsigned secondary=actor_texture(source.image),third=paired?actor_texture(paired->image):secondary;
        const auto& image=textures.at(texture);
        const unsigned blendMode=layer.header[5];
        if(blendMode>3)throw std::runtime_error("composite actor blend is not implemented");

        // Retail composes the unscaled index map first. Point sampling is
        // essential: linear interpolation destroys the exact zero channels
        // used by the shader to select the red and green pattern masks.
        // Each size retains its own target across actors. Retail uses a
        // square 512 pass even when only one dimension exceeds 256.
        const bool large=image.width>256 || image.height>256;
        const unsigned extent=large?512:256;
        auto& compositeTarget=compositeTargets[large?1:0];
        if(!compositeTarget.texture.p)target(compositeTarget,extent,extent);
        select(compositeTarget,extent,extent);
        context->OMSetBlendState(nullptr,nullptr,0xffffffff);
        auto upload=[&](float origin,float width,float height,float u,float v,float u1,float v1){
            Vertex vertices[4];
            for(unsigned i=0;i<4;++i)vertices[i]={origin+(i%2?width:0),origin+(i/2?height:0),0,1,i%2?u1:u,i/2?v1:v};
            D3D11_MAPPED_SUBRESOURCE mapped;check(context->Map(quad.p,0,D3D11_MAP_WRITE_DISCARD,0,&mapped),"Map composite vertices");
            std::memcpy(mapped.pData,vertices,sizeof vertices);context->Unmap(quad.p,0);
        };
        upload(.5f,float(image.width),float(image.height),0,0,1,1);
        struct Constants {float matrix[16],uv[4],uv1[4],tint[4],padding[4];};
        static_assert(sizeof(Constants)==sizeof(DrawConstants),"composite upload size differs");
        Constants constants={};
        constants.matrix[0]=2.f/extent;constants.matrix[5]=-2.f/extent;
        constants.matrix[10]=constants.matrix[15]=1;
        constants.matrix[12]=-1.f-1.f/extent;constants.matrix[13]=1.f+1.5f/extent;constants.matrix[14]=.5f;
        std::memcpy(constants.uv,source.uv.data(),16);
        constants.uv[0]+=frameKey.matrix[12];constants.uv[1]+=frameKey.matrix[13];
        if(paired){
            std::memcpy(constants.uv1,paired->uv.data(),16);
            constants.uv1[0]+=frameKey.matrix[12];constants.uv1[1]+=frameKey.matrix[13];
        }else constants.uv1[2]=constants.uv1[3]=1;
        std::fill_n(constants.tint,4,1.f);
        context->UpdateSubresource(drawBuffer.p,0,nullptr,&constants,0,0);
        const unsigned stride=sizeof(Vertex),offset=0;context->IASetInputLayout(layout.p);context->IASetVertexBuffers(0,1,&quad.p,&stride,&offset);
        context->IASetPrimitiveTopology(D3D11_PRIMITIVE_TOPOLOGY_TRIANGLESTRIP);context->VSSetShader(compositeVS.p,nullptr,0);
        context->VSSetConstantBuffers(0,1,&drawBuffer.p);context->PSSetShader(compositePS[layer.header[6]-2].p,nullptr,0);
        ID3D11ShaderResourceView* views[]={texture_view(texture),texture_view(secondary),texture_view(third)};context->PSSetShaderResources(0,3,views);
        ID3D11SamplerState* samplers[]={maskSampler.p,patternSampler.p,patternSampler.p};context->PSSetSamplers(0,3,samplers);
        context->Draw(4,0);

        // Filter the quantized RGBA result at the actor's actual screen
        // scale. The PAT rectangle excludes the texture's last guard texel.
        select(frame,1280,720,stencil);
        upload(0,float(frameKey.width),float(frameKey.height),float(frameKey.x)/extent,float(frameKey.y)/extent,
               float(frameKey.x+frameKey.width)/extent,float(frameKey.y+frameKey.height)/extent);
        DrawConstants draw={};std::memcpy(draw.matrix,wvp,64);
        const float inverse=1.f/255;
        draw.color[0]=color[0]*(((frameKey.color>>16)&255)*inverse);draw.color[1]=color[1]*(((frameKey.color>>8)&255)*inverse);
        draw.color[2]=color[2]*((frameKey.color&255)*inverse);draw.color[3]=color[3]*((frameKey.color>>24)*inverse);
        context->UpdateSubresource(drawBuffer.p,0,nullptr,&draw,0,0);
        context->VSSetShader(spriteVS.p,nullptr,0);context->PSSetShader(spritePS.p,nullptr,0);
        ID3D11ShaderResourceView* finalViews[]={compositeTarget.view.p,nullptr,nullptr};context->PSSetShaderResources(0,3,finalViews);
        context->PSSetSamplers(0,1,&compositeSampler.p);
        context->OMSetBlendState(blendMode?blend[blendMode-1].p:nullptr,nullptr,0xffffffff);context->Draw(4,0);
        ID3D11ShaderResourceView* empty=nullptr;context->PSSetShaderResources(0,1,&empty);++actorStats.composite_layers;
    }
    unsigned draw_actor(NativeActorImages& images,const ActorPatternTake& take,unsigned key,const float* world,const float* projection,const float* color,bool ui=false,const float* trim=nullptr,const std::uint32_t* vertex_colors=nullptr,const NativeStencilPlan* mask=nullptr,const std::vector<std::shared_ptr<NativeEmbeddedRoot>>* embedded=nullptr,const std::vector<std::array<float,2>>* trail=nullptr,const std::vector<NativeCompositeSource>* composites=nullptr,const std::vector<NativeTrailHistory>* pattern_trails=nullptr,int forceBlend=-1){
        // Do not silently drop unsupported material layers after submitting a
        // partial actor. Their separate generators must be connected first.
        for(const auto& layer:take.layers)if(layer.kind!=0 && layer.kind!=1 && layer.kind!=2 && layer.kind!=3 && (layer.kind!=128 || !composites) && (layer.kind!=7 || (!trail && (!pattern_trails || pattern_trails->size()!=take.layers.size()))) && (layer.kind!=6 || !embedded || embedded->size()!=take.layers.size()))throw std::runtime_error("actor special-layer drawing is not implemented: kind="+std::to_string(layer.kind)+" key="+std::to_string(key)+" take="+std::to_string(take.info)+" embedded="+std::to_string(embedded?embedded->size():0)+" layers="+std::to_string(take.layers.size())+" trail="+std::to_string(bool(trail))+" composites="+std::to_string(bool(composites)));
        const bool stencil=mask && mask->mode!=NativeStencilPlan::None;
        select(frame,1280,720,stencil);context->RSSetState(unculled.p);
        context->OMSetDepthStencilState(!stencil?depthOff.p:mask->mode==NativeStencilPlan::Write?stencilWrite.p:mask->mode==NativeStencilPlan::Equal?stencilEqual.p:stencilUnequal.p,stencil?mask->reference:0);
        drawingHud=false;unsigned draws=0;
        unsigned layer_index=0;for(const auto& layer:take.layers){const unsigned index=layer_index++;
            if(layer.kind==6){if(forceBlend<0)draws+=embedded_root((*embedded)[index],projection);continue;}
            const unsigned materialBlend=forceBlend<0?layer.blend():unsigned(forceBlend);
            select(this->frame,1280,720,stencil);context->RSSetState(unculled.p);
            context->OMSetDepthStencilState(!stencil?depthOff.p:mask->mode==NativeStencilPlan::Write?stencilWrite.p:mask->mode==NativeStencilPlan::Equal?stencilEqual.p:stencilUnequal.p,stencil?mask->reference:0);
            const auto& frame=layer.keys.at(key);const bool trimmed=trim && index==0;
            // 47f7e0 skips a zero key-color alpha before multiplying the
            // parent tint;zero parent alpha itself does not suppress a draw.
            if(frame.texture<0 || frame.width<=0 || frame.height<=0 || !(frame.color>>24))continue;
            if(layer.blend()>3 && !((layer.blend()==4 || layer.blend()==5) && !ui && (layer.kind==0 || layer.kind==3)))throw std::runtime_error("actor sprite blend is not implemented: blend="+std::to_string(layer.blend())+" kind="+std::to_string(layer.kind)+" take="+std::to_string(take.info)+" key="+std::to_string(key)+" layer="+std::to_string(index));
            const auto source=images.image_for_take(take,0,unsigned(frame.texture));const unsigned texture=actor_texture(source);
            if(layer.kind==7){
                NativeTrailLayer material={};material.uv[0]=trimmed?trim[0]:float(frame.x);material.uv[1]=trimmed?trim[1]:float(frame.y);
                material.uv[2]=trimmed?trim[2]:float(frame.width);material.uv[3]=trimmed?trim[3]:float(frame.height);
                const float radius=trimmed?trim[4]:float(layer.trail_radius);
                RenderRow row={0,0,0,0,0,th155::NativeTrailHistory::half_width(radius)};
                const auto& history=trail?*trail:pattern_trails->at(index).points;
                for(const auto& point:history){row.push_back(point[0]);row.push_back(point[1]);}
                effectStream.clear();native_trail_vertices(row,material,source->width,source->height,effectStream);
                if(effectStream.empty())continue;
                // Original559bf8 excludes the oldest supporting history pair.
                effectStream.resize(effectStream.size()-2);
                const float inverse=1.f/255.f;
                const float tint[]={color[0]*(((frame.color>>16)&255)*inverse),color[1]*(((frame.color>>8)&255)*inverse),color[2]*((frame.color&255)*inverse),color[3]*((frame.color>>24)*inverse)};
                effect_draw(texture,5,materialBlend,0,nullptr,tint,D3D11_PRIMITIVE_TOPOLOGY_TRIANGLESTRIP,projection);
                ++draws;++effectStats.trail_layers;continue;
            }
            float localWorld[16],wvp[16];native_font_multiply(frame.matrix.data(),world,localWorld);native_font_multiply(localWorld,projection,wvp);
            if(layer.kind==128){
                const auto slots=native_composite_slots(layer.header[6]);
                const auto source=std::find_if(composites->begin(),composites->end(),[&slots](const NativeCompositeSource& s){return s.slot==unsigned(slots[0]);});
                if(source==composites->end())throw std::runtime_error("composite actor global UV source was not collected");
                const NativeCompositeSource* paired=nullptr;
                if(slots[1]>=0){const auto second=std::find_if(composites->begin(),composites->end(),[&slots](const NativeCompositeSource& s){return s.slot==unsigned(slots[1]);});
                    if(second==composites->end())throw std::runtime_error("composite actor paired UV source was not collected");paired=&*second;}
                composite_rectangle(texture,layer,frame,*source,paired,wvp,color,stencil);++draws;continue;
            }
            if(layer.kind==1 || layer.kind==2){
                if(ui && trim)throw std::runtime_error("dynamic circle/tube UI transport is not implemented");
                NativeCircleInput input={};input.segments=unsigned(frame.parameters[0]);input.width=source->width;input.height=source->height;
                const float values[]={float(frame.x),float(frame.y),float(frame.width),float(frame.height),float(frame.parameters[1]),float(frame.parameters[2])};
                for(unsigned i=0;i<6;++i)input.anime[i]=trimmed?trim[i]:values[i];input.color[0]=input.color[1]=0xffffffff;
                if(vertex_colors)std::memcpy(input.color,vertex_colors,sizeof input.color);
                if(layer.kind==1)native_circle_vertices(input,effectStream);
                else {NativeTubeInput tube={};tube.segments=input.segments;tube.width=input.width;tube.height=input.height;
                    std::memcpy(tube.anime,input.anime,sizeof input.anime);tube.anime[6]=trimmed?trim[6]:float(frame.parameters[3]);std::memcpy(tube.color,input.color,sizeof input.color);native_tube_vertices(tube,effectStream);}
                const float inverse=1.f/255;
                const float tint[]={color[0]*(((frame.color>>16)&255)*inverse),color[1]*(((frame.color>>8)&255)*inverse),color[2]*((frame.color&255)*inverse),color[3]*((frame.color>>24)*inverse)};
                effect_draw(texture,5,materialBlend,0,nullptr,tint,D3D11_PRIMITIVE_TOPOLOGY_TRIANGLESTRIP,wvp);++draws;++effectStats.circle_meshes;continue;
            }
            // Retail PAT sprites submit the hardware-filtered straight color
            // to fixed-function blending,including BGRA8 STORY effect actors.
            const bool byteSampling=false;sprite_state(byteSampling);context->VSSetShader(stageVS.p,nullptr,0);
            context->IASetPrimitiveTopology(D3D11_PRIMITIVE_TOPOLOGY_TRIANGLESTRIP);
            if(trimmed){
                if(layer.kind!=0)throw std::runtime_error("dynamic rectangle material is not implemented");
                const auto quad=native_dynamic_rectangle(source->width,source->height,trim[0],trim[1],trim[2],trim[3]);
                rectangle(texture,trim[0],trim[1],trim[2],trim[3],Transform(),frame.color,double(color[3])*double(frame.color>>24)/255.,ui?0:materialBlend,color[0],color[1],color[2],0,0,byteSampling,wvp,ui?uiBlend[materialBlend==2?1:materialBlend==3?2:0].p:nullptr,nullptr,&quad);++draws;continue;
            }
            rectangle(texture,frame.x,frame.y,frame.width,frame.height,Transform(),frame.color,double(color[3])*double(frame.color>>24)/255.,ui?0:materialBlend,color[0],color[1],color[2],
                      layer.kind==3?frame.parameters[0]:0,layer.kind==3?frame.parameters[1]:0,byteSampling,wvp,ui?uiBlend[materialBlend==2?1:materialBlend==3?2:0].p:nullptr);++draws;
        }
        // Actors, direct EFTs and UI share one ordered pass. A following
        // effect uses the current output binding. Only the pass owner may
        // detach the target, otherwise that draw is silently discarded.
        return draws;
    }
    void feedback(int slot) {
        for(const auto& p:rows(channels[15])) {
            if(p.size()==28 && ((p[0]==1001 && (p[1]==0 || p[1]==2) && p[2]==6) || (p[0]==301 && p[1]==0 && p[2]==3))) {
                if(slot==(p[0]==301?0:1)) {
                    float projection[16];native_screen_effect_projection(projection);
                    ring(RenderRow(p.begin()+3,p.end()),false,false,p[0]==301?nullptr:projection);
                }
                continue;
            }
            if((p.size()==15 || p.size()==23) && p[0]==42 && p[13]==2) {
                if(slot!=2)continue;
                float projection[16];native_screen_effect_projection(projection);
                if(p.size()==23) {
                    RenderRow input={p[3],p[4],p[5],p[1],p[2],p[6],p[0],p[7],p[12],p[8],p[9],p[10],p[11]};
                    input.insert(input.end(),p.begin()+15,p.end());input.push_back(p[14]);circle(input,23,projection);
                } else actor(23,0,42,int(p[1]),int(p[2]),p[3],p[4],p[5],p[6],p[7],p[12],p[8],p[9],p[10],p[11],true,projection);
                continue;
            }
            if((p.size()==17 || p.size()==23) && (p[0]==301 || p[0]==1000 || (p[0]==1001 && p[1]>=0 && p[1]<=3))) {
                if(slot==(p[0]==301?0:1)) {
                    float projection[16];native_screen_effect_projection(projection);
                    const int atlas=p[0]==301?30:p[0]==1000?24+int(p[1]):p[1]==0?29:p[1]==1?22:29+int(p[1]);
                    points(atlas,{RenderRow(p.begin()+2,p.end())},0,255,0,size_t(-1),p[0]==301?nullptr:projection);
                }
                continue;
            }
            if(p.size()!=14 && p.size()!=15){++missing;continue;}
            if(p[13]!=slot)continue;
            const auto& camera=battle[0];const double zoom=slot?1:camera[3];
            const double c=std::cos(p[12]),s=std::sin(p[12]);Transform matrix;
            matrix.x=(p[3]-(slot?0:camera[1]))*zoom;matrix.y=(p[4]-(slot?0:camera[2]))*zoom;
            matrix.a=zoom*c*p[5]*p[6];matrix.b=zoom*s*p[5]*p[6];matrix.c=-zoom*s*p[7];matrix.d=zoom*c*p[7];
            layers(18,0,int(p[0]),int(p[1]),int(p[2]),matrix,p[11],-1,p[8],p[9],p[10]);
        }
    }
    void actors() {
        select(frame);sprite_state();context->RSSetState(unculled.p);context->OMSetDepthStencilState(depthOff.p,0);
        if(!actorVisible){if(infoVisible)feedback(1);return;}
        const auto changePoints=rows(channels[9]),rings=rows(channels[7]);
        for(const auto& batch:rows(channels[11])) {
            const size_t first=size_t(batch.at(0)),end=size_t(batch.at(1));
            if(first<end)points(9,changePoints,0,2,first,end);
            if(batch.at(2)>=0)ring(rings.at(size_t(batch[2])),false);
            if(first<end)points(9,changePoints,4,4,first,end);
        }
        const auto common=rows(channels[2]);
        auto commonDraw=[&](const RenderRow& p){
            if(p.size()==22 || p.size()==23)circle(p);
            else actor(5,0,int(p[6]),int(p[3]),int(p[4]),p[0],p[1],p[2],p[5],p[7],p[8],p[9],p[10],p[11],p[12],int(p[6])==1010);
        };
        auto commonLayer=[&](bool behind){for(const auto& p:common){
            if(p.size()!=14 && p.size()!=15 && p.size()!=22 && p.size()!=23){++missing;continue;}
            if((p.back()<190)!=behind)continue;
            commonDraw(p);
        }};
        commonLayer(true);
        const auto order=rows(channels[13]);const auto opacity=rows(channels[18]);
        for(double side:order.at(0)) {
            const auto& p=battle.at(size_t(side));actor(int(p[5]),int(side)-1,int(p[6]),int(p[7]),int(p[8]),p[0],p[1],p[4],1,1,0,1,1,1,opacity.at(0).at(size_t(side)-1));
            for(const auto& draw:actorFrame.replay_effects)if(draw.side==unsigned(side)-1)for(const auto& root:draw.roots)embedded_root(root);
        }
        for(const auto& p:rows(channels[8]))if(p.size()==9)
            actor(8,0,301,int(p[3]),int(p[4]),p[0],p[1],p[2],p[5],p[6],0,1,p[8],1,p[7]);
        // Retail GPU capture: muzzle EFT draws precede the shot trail and
        // the PAT projectile's subtract/add layers (draws 63..80 at tick 1026).
        points(0,rows(channels[5]));
        for(const auto& row:rows(channels[3]))trail(0,1,2009,6,row);
        for(const auto& row:rows(channels[19])) {
            RenderRow data(row.begin()+8,row.end());trail(int(row[0]),int(row[1]),int(row[2]),int(row[3]),data,row.data()+4);
        }
        for(size_t i=3;i<battle.size();++i) {
            const auto& p=battle[i];
            if(p.size()!=22){++missing;continue;}
            actor(int(p[13]),int(p[12]),int(p[14]),int(p[2]),int(p[15]),p[0],p[1],p[3],p[4],p[17],p[5],p[18],p[19],p[20],p[21],p[13]==0);
        }
        for(const auto& p:rows(channels[17])) {
            if(p.size()==15)actor(int(p[0]),int(p[1]),int(p[2]),int(p[3]),int(p[4]),p[5],p[6],p[7],p[8],p[9],p[14],p[10],p[11],p[12],p[13]);
            else if(p.size()==16 && p[15]==1) {
                const double c=std::cos(p[14]),s=std::sin(p[14]);Transform matrix;
                matrix.x=p[5];matrix.y=p[6];matrix.a=c*p[7]*p[8];matrix.b=s*p[7]*p[8];matrix.c=-s*p[9];matrix.d=c*p[9];
                layers(int(p[0]),int(p[1]),int(p[2]),int(p[3]),int(p[4]),matrix,p[13],-1,p[10],p[11],p[12],true);
            } else ++missing;
        }
        for(const auto& row:rows(channels[20]))ring(row,true,true);
        points(21,rows(channels[21]));points(7,rows(channels[6]));points(10,rows(channels[10]));
        for(const auto& p:rows(channels[12]))if(p.size()==12)
            actor(11,0,0,int(p[3]),int(p[4]),p[0],p[1],p[2],p[5]*float(std::cos(float(p[11]))),p[6],0,p[7],p[8],p[9],p[10]);
        feedback(0);
        hits();stun();
        // Common free objects and common PAT tasks connect to the same actor
        // slot. Equal priorities retain their shared connection order.
        const auto roots=RenderArray::parse(channels[14]);
        struct CommonDraw {const RenderRow* sprite;const RenderArray* effect;double priority;std::uint64_t sequence;};
        std::vector<CommonDraw> ordered;
        for(const auto& p:common)if((p.size()==14 || p.size()==15 || p.size()==22 || p.size()==23) && p.back()>=190)
            ordered.push_back({&p,nullptr,p.back(),p.size()==15 || p.size()==23?std::uint64_t(p[p.size()-2]):0});
        for(const auto& root:roots.items)if(root.items.size()>3 && root.items[3].value!=0)
            ordered.push_back({nullptr,&root,root.items.size()>=6?root.items[4].value:200,root.items.size()>=6?std::uint64_t(root.items[5].value):~std::uint64_t(0)});
        std::stable_sort(ordered.begin(),ordered.end(),[](const CommonDraw& a,const CommonDraw& b){return a.priority!=b.priority?a.priority<b.priority:a.sequence<b.sequence;});
        for(const auto& item:ordered)if(item.sprite)commonDraw(*item.sprite);else hit_root(*item.effect);
        if(infoVisible)feedback(1);
    }
    void hud() {
        drawingHud=true;
        std::vector<const std::vector<double>*> parts;for(const auto& pair:gauge)parts.push_back(&pair.second);
        std::sort(parts.begin(),parts.end(),[](const std::vector<double>* a,const std::vector<double>* b){return (*a)[1]!=(*b)[1]?(*a)[1]<(*b)[1]:(*a)[0]<(*b)[0];});
        for(const auto* part:parts) {
            const auto& p=*part;if(p[8]<=0 || p[7]==0)continue;
            Transform matrix;matrix.x=p[9];matrix.y=p[10];matrix.a=p[11];matrix.d=p[12];double opacity=(std::min)(p[8],1.);
            const double red=p.size()==24?p[21]:1,green=p.size()==24?p[22]:1,blue=p.size()==24?p[23]:1;
            hudFilter=p[2]==1?int(p[20]):1;
            if(p[2]==0)layers(int(p[3]),int(p[4]),int(p[5]),int(p[6]),0,matrix,opacity,p[7],red,green,blue);
            else {
                auto found=images.find({int(p[3]),int(p[4])});if(found==images.end()){++missing;continue;}
                if(p[2]==1) {
                    std::string value=std::to_string(int(p[17]));int digits=int(p[18]);
                    if(digits>int(value.size()))value=std::string(digits-value.size(),'0')+value;
                    for(int i=int(value.size())-1;i>=0;--i) {
                        Transform local;local.x=(i-int(value.size()))*(p[15]+p[19])+p[19];
                        rectangle(found->second,p[13]+p[15]*(value[i]-'0'),p[14],p[15],p[16],matrix.then(local),0xffffffff,opacity,1,red,green,blue);
                    }
                } else rectangle(found->second,p[13],p[14],p[15],p[16],matrix,0xffffffff,opacity,1,red,green,blue);
            }
        }
        drawingHud=false;unbind();
    }
    void fonts(bool backgroundOnly=false,bool includeStage=false,int firstSlot=0) {
        struct Item {const RenderArray* ui;const NativeActorDraw* actor;int slot;double priority;std::uint64_t sequence;const StageInstance* model;};
        std::vector<Item> ordered;ordered.reserve(fontRows.items.size()+actorFrame.draws.size());
        for(const auto& row:fontRows.items) {
            if(row.items.size()!=24 && row.items.size()!=27 && row.items.size()!=28)throw std::runtime_error("UI render row differs");
            const int slot=native_ui_slot_order(row.items.size()>=27?row.items[24].value:0);
            if((slot==4)==backgroundOnly)ordered.push_back({&row,nullptr,slot,row.items[1].value,std::uint64_t(row.items[2].value)});
        }
        if(!backgroundOnly)for(const auto& draw:actorFrame.draws)ordered.push_back({nullptr,&draw,native_actor_slot_order(draw.slot),double(draw.priority),draw.sequence});
        if(includeStage && multiStage)for(const auto& instance:stageInstances)
            if(instance.foreground)ordered.push_back({nullptr,nullptr,11,0,std::uint64_t(ordered.size()),&instance});
        if(ordered.empty())return;
        std::sort(ordered.begin(),ordered.end(),[](const Item& a,const Item& b){
            if(a.slot!=b.slot)return a.slot<b.slot;if(a.priority!=b.priority)return a.priority<b.priority;return a.sequence<b.sequence;});
        select(frame,1280,720,menuMode);
        context->RSSetState(unculled.p);
        std::map<int,unsigned> stencilRefs;
        for(const auto& item:ordered) {
            if(item.slot<firstSlot)continue;
            if(item.model){
                select(frame,1280,720,true);sprite_state();context->VSSetShader(stageVS.p,nullptr,0);
                context->RSSetState(unculled.p);context->OMSetDepthStencilState(depthOn.p,0);
                stage_instance(*item.model,stageProjection);
                context->OMSetDepthStencilState(depthOff.p,0);continue;
            }
            if(item.actor){const auto& draw=*item.actor;NativeStencilPlan mask;if(draw.stencil)mask=native_actor_stencil_plan(*draw.stencil,actorStencilCursor);
                if(!mask.draw)continue;
                const auto layers=draw_actor(*draw.images,*draw.take,draw.key,draw.world,draw.projection,draw.color,false,draw.dynamic?draw.rectangle:nullptr,draw.dynamic?draw.vertex_colors:nullptr,draw.stencil?&mask:nullptr,&draw.embedded,draw.dynamic?&draw.trail:nullptr,&draw.composites,&draw.pattern_trails);if(layers){++actorStats.actors;actorStats.layers+=layers;}continue;}
            const auto& p=item.ui->items;
            if(p[0].value==-7){
                const auto& payload=p[23].items;if(payload.empty())continue;
                if(payload.size()!=5)throw std::runtime_error("Incomplete Aura packet");
                const unsigned id=unsigned(payload[0].value);
                const auto found=std::find_if(actorFrame.draws.begin(),actorFrame.draws.end(),[id](const NativeActorDraw& a){return a.actor_id==id;});
                if(found==actorFrame.draws.end()){++missing;continue;}
                const auto& source=*found;NativeAura aura(int(payload[1].value),int(payload[2].value),0);
                aura.phase=int(payload[3].value);aura.scale=float(payload[4].value);aura.alpha=float(p[16].value);
                for(int index=aura.phase;index<aura.extent;index+=aura.spacing){float parameters[2];aura.parameters(index,parameters);
                    float world[16];std::memcpy(world,source.world,64);for(unsigned r=0;r<3;++r)for(unsigned c=0;c<4;++c)world[4*r+c]=world[4*r+c]*parameters[0];
                    const float tint[]={float(p[13].value),float(p[14].value),float(p[15].value),parameters[1]};
                    const auto layers=draw_actor(*source.images,*source.take,source.key,world,source.projection,tint,false,source.dynamic?source.rectangle:nullptr,source.dynamic?source.vertex_colors:nullptr,nullptr,&source.embedded,source.dynamic?&source.trail:nullptr,&source.composites,&source.pattern_trails,2);
                    actorStats.layers+=layers;
                    if(layers && !auraReported){auraReported=true;std::fprintf(stderr,"NATIVE_AURA_FIRST_DRAW actor%u motion%u take%u key%u layers%u\n",id,source.motion,source.take_index,source.key,layers);}
                }continue;
            }
            if(p[0].value==-6) {
                const auto& payload=p[23].items;if(payload.size()!=2 || payload[1].items.size()!=16)throw std::runtime_error("Incomplete combat EFT packet");
                float projection[16];for(unsigned i=0;i<16;++i)projection[i]=float(payload[1].items[i].value);
                hit_root(payload[0],projection);continue;
            }
            if(p[0].value==-2) {
                std::vector<RenderRow> particles;particles.reserve(p[23].items.size());
                for(const auto& record:p[23].items)particles.push_back(record.numbers());
                float projection[16];native_screen_effect_projection(projection);
                points(int(p[17].value),particles,0,255,0,size_t(-1),projection,uiBlend[0].p);continue;
            }
            const float worldXY=p.size()>=27?float(p[25].value):0,worldYX=p.size()>=27?float(p[26].value):0;
            const auto* extra=p.size()==28?&p[27].items:nullptr;float fullWorld[16];
            if(extra){if((extra->size()!=6 && extra->size()!=7) || (*extra)[0].items.size()!=16)throw std::runtime_error("UI matrix/style packet differs");
                for(unsigned i=0;i<16;++i)fullWorld[i]=float((*extra)[0].items[i].value);}
            unsigned stencilFlag=extra?unsigned((*extra)[3].value):0;
            if(p[0].value==-5) {
                if(stencilFlag)throw std::runtime_error("native animation stencil drawing is not implemented");
                const auto id=unsigned(p[17].value);const auto found=std::find_if(actorFrame.animations.begin(),actorFrame.animations.end(),[id](const NativeActorFrame::AnimationDraw& a){return a.id==id;});
                if(found==actorFrame.animations.end() || !found->images)throw std::runtime_error("UI native animation draw bank is not available");
                const float identity[]={1,0,0,0,0,1,0,0,0,0,1,0,0,0,0,1};float world[16];
                native_font_matrix(float(p[3].value),float(p[4].value),float(p[5].value),float(p[6].value),float(p[7].value),float(p[8].value),false,
                    float(p[9].value),float(p[10].value),float(p[11].value),float(p[12].value),world,worldXY,worldYX,extra?fullWorld:nullptr,identity);
                const float tint[]={float(p[13].value),float(p[14].value),float(p[15].value),float(p[16].value)};
                const float trim[]={float(p[18].value),float(p[19].value),float(p[20].value),float(p[21].value)};
                // background3d_3 draws PAT controllers after bloom in stage space.
                const float* projection=item.slot==7?stageProjection:backgroundOnly?cameraProjection:native_ui_projection;
                fontStats.sprite_draw_calls+=draw_actor(*found->images,*found->take,found->key,world,projection,tint,true,p[22].value!=0?trim:nullptr);continue;
            }
            if(stencilFlag && menuMode) {
                int owner=int((*extra)[2].value);auto it=stencilRefs.find(owner);
                if(it==stencilRefs.end())it=stencilRefs.emplace(owner,unsigned(stencilRefs.size()+1)).first;
                context->OMSetDepthStencilState(stencilFlag==1?stencilWrite.p:stencilFlag==2?stencilEqual.p:stencilUnequal.p,it->second);
            } else context->OMSetDepthStencilState(depthOff.p,0);
            ID3D11BlendState* uiState=stencilFlag==1?noColourBlend.p:uiBlend[0].p;
            ID3D11PixelShader* uiPS=stencilFlag==1?stencilPS.p:nullptr;
            if(extra && (*extra)[1].value!=0 && (*extra)[1].value!=1)++missing;
            if(p[0].value==-8) {
                const auto& number=p[23].items;
                const auto image=images.find({int(p[17].value),int(p[18].value)});
                if(image==images.end()){++missing;continue;}
                std::string value=std::to_string(int(number[1].value));
                if(number[4].value && int(number[2].value)>int(value.size()))value=std::string(int(number[2].value)-value.size(),'0')+value;
                sprite_state();drawingHud=true;hudFilter=int(number[0].value);
                for(int i=int(value.size())-1;i>=0;--i) {
                    const double offset=(i-int(value.size()))*(p[21].value+number[3].value)+number[3].value;
                    float pixelMatrix[16];native_font_matrix(float(p[3].value+offset*p[5].value),float(p[4].value),float(p[5].value),float(p[6].value),
                        float(p[7].value),float(p[8].value),false,float(p[9].value),float(p[10].value),float(p[11].value),float(p[12].value),pixelMatrix,worldXY,worldYX,extra?fullWorld:nullptr,nullptr);
                    Transform matrix;matrix.a=pixelMatrix[0];matrix.b=pixelMatrix[1];matrix.c=pixelMatrix[4];matrix.d=pixelMatrix[5];matrix.x=pixelMatrix[12];matrix.y=pixelMatrix[13];
                    rectangle(image->second,p[19].value+p[21].value*(value[i]-'0'),p[20].value,p[21].value,p[22].value,matrix,0xffffffff,p[16].value,1,p[13].value,p[14].value,p[15].value);
                }
                drawingHud=false;++fontStats.sprite_draw_calls;continue;
            }
            if(p[0].value==-3 || p[0].value==-4) {
                const bool patternUI=p[0].value==-3 && !(extra && !(*extra)[4].items.empty());
                const bool stageSprite=backgroundOnly || item.slot==10;
                const float* uiProjection=stageSprite?cameraProjection:native_ui_projection;
                float matrix[16];native_font_matrix(float(p[3].value),float(p[4].value),float(p[5].value),float(p[6].value),
                    float(p[7].value),float(p[8].value),false,float(p[9].value),float(p[10].value),float(p[11].value),float(p[12].value),matrix,worldXY,worldYX,extra?fullWorld:nullptr,patternUI?nullptr:uiProjection);
                if(p[0].value==-4) {
                    const float tint[]={float(p[13].value),float(p[14].value),float(p[15].value),float(p[16].value)};
                    const float left=float(p[19].value),top=float(p[20].value),right=left+float(p[21].value),bottom=top+float(p[22].value);
                    const float positions[4][2]={{left,top},{right,top},{left,bottom},{right,bottom}};
                    effectStream.clear();for(unsigned i=0;i<4;++i){NativeEffectVertex v={};v.position[0]=positions[i][0];v.position[1]=positions[i][1];v.color=0xffffffff;effectStream.push_back(v);}
                    effect_draw(0,2,1,0,nullptr,tint,D3D11_PRIMITIVE_TOPOLOGY_TRIANGLESTRIP,matrix,uiState);
                } else if(extra && !(*extra)[4].items.empty()) {
                    const auto& d=(*extra)[4].items;auto image=images.find({int(d[0].value),int(d[1].value)});
                    if(image==images.end()){++missing;continue;}
                    const float local[]={1,0,0,0,0,1,0,0,0,0,1,0,float(d[2].value),float(d[3].value),0,1};float wvp[16];native_font_multiply(local,matrix,wvp);
                    sprite_state();context->IASetPrimitiveTopology(D3D11_PRIMITIVE_TOPOLOGY_TRIANGLESTRIP);context->RSSetState(unculled.p);
                    const bool dynamic=d.size()==10 && d[9].value==1;
                    std::array<NativeDynamicVertex,4> quad;
                    if(dynamic){const auto& texture=textures[image->second];quad=native_dynamic_rectangle(texture.width,texture.height,float(d[7].value),float(d[8].value),float(d[4].value),float(d[5].value));}
                    // Actor submission releases the target. The post-actor
                    // background slot blends directly onto the current frame.
                    if(item.slot==10)select(frame,1280,720,menuMode);
                    if(!stageSprite && !uiPS)uiPS=menuParticlePS.p;
                    rectangle(image->second,d.size()>=9?d[7].value:0,d.size()>=9?d[8].value:0,d[4].value,d[5].value,Transform(),0xffffffff,p[16].value,1,p[13].value,p[14].value,p[15].value,0,0,false,wvp,uiState,stageSprite?backgroundPS.p:uiPS,dynamic?&quad:nullptr);
                    if(dynamic)++fontStats.dynamic_sprite_draw_calls;
                } else layers(int(p[17].value),int(p[18].value),int(p[19].value),int(p[20].value),int(p[21].value),Transform(),p[16].value,-1,p[13].value,p[14].value,p[15].value,true,nullptr,nullptr,matrix,stencilFlag==1?noColourBlend.p:nullptr,uiPS,true,uiProjection);
                ++fontStats.sprite_draw_calls;continue;
            }
            if(p[0].value==-1 || p[0].value==-9) {
                if(p[23].value!=1){++missing;continue;}
                const bool copiedAnimation=p[0].value==-9;
                auto image=images.find({int(p[17].value),int(p[18].value)});
                if(image==images.end()){++missing;continue;}
                // Sprite and String share the original local*world*screen
                // matrix order; all five selected VS sprite WVPs match exactly.
                float matrix[16];native_font_matrix(float(p[3].value),float(p[4].value),float(p[5].value),float(p[6].value),
                    float(p[7].value),float(p[8].value),false,float(p[9].value),float(p[10].value),float(p[11].value),float(p[12].value),matrix,worldXY,worldYX,extra?fullWorld:nullptr);
                sprite_state();context->IASetPrimitiveTopology(D3D11_PRIMITIVE_TOPOLOGY_TRIANGLESTRIP);
                context->RSSetState(unculled.p);
                const int material=extra && extra->size()>6?int((*extra)[6].value):1;
                auto* spriteBlend=stencilFlag==1?noColourBlend.p:uiBlend[material==2?1:material==3?2:0].p;
                const auto& texture=textures[image->second];
                const bool fullImage=texture.width==1280 && texture.height==720 && p[19].value==0 && p[20].value==0 &&
                    p[21].value==1280 && p[22].value==720;
                if(menuMode && !stencilFlag && material==2 && fullImage && matrix[0]>0 && matrix[5]<0 &&
                    matrix[1]==0 && matrix[4]==0 && matrix[3]==0 && matrix[7]==0 && matrix[15]==1) {
                    uiPS=uiInterpolatedPS.p;
                    spriteBlend=uiAddBlend.p;
                }
                // Axis-aligned subrectangles retain float sampling too. The
                // settings borders and bars expose hardware filter rounding
                // even when every script coordinate is an integer.
                // ObjectRenderer.filter1 retains the animation sampler's
                // byte filtering. Treating it as a Sprite's float sampler
                // changes half-byte alpha values on a scaled/clipped bar.
                if(menuMode && !stencilFlag && material==1)uiPS=copiedAnimation?menuParticlePS.p:uiInterpolatedPS.p;
                // A mirrored, unscaled Sprite can land on a half-texel boundary
                // (the second player's spell banner). Keep the D3D strip and
                // border sampler together so filtering precedes UNORM rounding.
                if(uiPS==uiInterpolatedPS.p && material==1 && matrix[0]==-native_ui_projection[0] &&
                   matrix[5]==native_ui_projection[5] && matrix[1]==0 && matrix[4]==0 &&
                   p[19].value==0 && p[20].value==0 && p[21].value==texture.width && p[22].value==texture.height) {
                    context->PSSetSamplers(0,1,&uiSpriteSampler.p);
                    uiPS=nullptr;
                }
                if(!copiedAnimation && fullImage && std::equal(matrix,matrix+16,native_ui_projection)) {
                    context->PSSetSamplers(0,1,&uiSpriteSampler.p);
                    // A tinted full-screen Sprite still samples the border.
                    // A constant overlay loses fractional coverage at its edge.
                    const bool alphaImage=!texture.opaqueClient && p[13].value==1 && p[14].value==1 &&
                        p[15].value==1 && p[16].value==1;
                    if(menuMode && !stencilFlag && material==1 && alphaImage) {
                        menu_overlay(0,0,0,float(p[16].value),true,texture_view(image->second));
                        select(frame,1280,720,true);
                        ++fontStats.sprite_draw_calls;
                        continue;
                    }
                    if(!uiPS && material==1 && p[16].value==1 &&
                        ((p[13].value>0 && p[13].value<1) || (p[14].value>0 && p[14].value<1) ||
                         (p[15].value>0 && p[15].value<1)))
                        uiPS=uiTintPS.p;
                }
                rectangle(image->second,p[19].value,p[20].value,p[21].value,p[22].value,Transform(),0xffffffff,
                    p[16].value,1,p[13].value,p[14].value,p[15].value,0,0,false,matrix,spriteBlend,uiPS);
                ++fontStats.sprite_draw_calls;continue;
            }
            if((p[21].value!=0 && !extra) || p[22].value!=1){++missing;continue;}
            const unsigned id=unsigned(p[0].value);
            std::string path=fontAssets+(id?"/font-"+std::to_string(id)+".bmp":"/talk-font.bmp");
            fontRenderer->load(id,path.c_str());NativeFontDraw draw={};
            native_font_matrix(float(p[3].value),float(p[4].value),float(p[5].value),float(p[6].value),float(p[7].value),float(p[8].value),p[17].value!=0,
                float(p[9].value),float(p[10].value),float(p[11].value),float(p[12].value),draw.matrix,worldXY,worldYX,extra?fullWorld:nullptr);
            for(unsigned i=0;i<4;++i)draw.color[i]=draw.color2[i]=float(p[13+i].value);
            draw.gradation=p[21].value!=0;
            if(extra)for(unsigned i=0;i<4;++i)draw.color2[i]=float((*extra)[5].items[i].value);
            draw.outline=p[18].value!=0;draw.threshold=float(p[19].value);draw.outlineScale=float(p[20].value);
            std::vector<NativeFont::Vertex> vertices;vertices.reserve(p[23].items.size());
            for(const auto& record:p[23].items) {
                if(record.items.size()!=7)throw std::runtime_error("Font vertex packet differs");
                const auto& v=record.items;vertices.push_back({float(v[0].value),float(v[1].value),float(v[2].value),uint32_t(v[3].value),float(v[4].value),float(v[5].value),float(v[6].value)});
            }
            fontRenderer->draw(id,vertices.data(),unsigned(vertices.size()),draw);
            if(!vertices.empty()){++fontStats.draw_calls;fontStats.vertices+=unsigned(vertices.size());}
        }
        unbind();
        // Font PS b0 contains outline parameters; later sprite draws use DrawConstants.
        context->PSSetConstantBuffers(0,1,&drawBuffer.p);
    }
    void draw_fade(const RenderRow& fade) {
        if(fade[0] && fade[1]>0) {
            float projection[16];native_screen_effect_projection(projection);
            const float tint[]={float(fade[2]),float(fade[3]),float(fade[4]),float(fade[1])};
            NativeEffectVertex quad[4]={};
            const float positions[4][2]={{-1,-1},{1281,-1},{-1,721},{1281,721}};
            effectStream.clear();
            for(int i=0;i<4;++i){quad[i].position[0]=positions[i][0];quad[i].position[1]=positions[i][1];quad[i].color=0xffffffff;effectStream.push_back(quad[i]);}
            effect_draw(0,2,1,0,nullptr,tint,D3D11_PRIMITIVE_TOPOLOGY_TRIANGLESTRIP,projection);
        }
    }
    void draw() {
        actorStats={};
        if(actorFrame.connections){
            missing=0;effectStats={};pointTriangles=patMultiplyDraws=patMaskDraws=0;fontStats={};stageStats={};drawingHud=false;actorStats.connections=actorFrame.connections;
            select(frame,1280,720,true);const float black[]={0,0,0,1};context->ClearRenderTargetView(frame.output.p,black);
            context->ClearDepthStencilView(depthView.p,D3D11_CLEAR_DEPTH|D3D11_CLEAR_STENCIL,1,0);
            const auto fade=menuMode?menuFade:rows(channels[22])[0];
            bool drawStage=false;
            if(!fade.empty()){
                stage_spec(fade);if(actorFrame.has_actor_projection)std::memcpy(cameraProjection,actorFrame.actor_projection,64);
                const bool simple=fade.size()>8 && fade[8]!=0;
                drawStage=fade[7]!=0 && !simple && stageBridge;
                if(drawStage)background(true);
                if(fade[7]!=0 && simple)fonts(true);
            }
            fonts(false,drawStage);if(!fade.empty()){select(frame);draw_fade(fade);}return;
        }
        if(menuMode) {
            missing=0;effectStats={};pointTriangles=patMultiplyDraws=patMaskDraws=0;fontStats={};stageStats={};drawingHud=false;select(frame,1280,720,true);
            const float black[]={0,0,0,1};context->ClearRenderTargetView(frame.output.p,black);
            context->ClearDepthStencilView(depthView.p,D3D11_CLEAR_DEPTH|D3D11_CLEAR_STENCIL,1,0);fonts();
            if(!menuFade.empty() && menuFade[0] && menuFade[1]>0)
                menu_overlay(float(menuFade[2]),float(menuFade[3]),float(menuFade[4]),float(menuFade[1]),false);
            return;
        }
        if(battle.empty())return;missing=0;effectStats={};pointTriangles=patMultiplyDraws=patMaskDraws=0;fontStats={};stageStats={};
        const auto fade=rows(channels[22])[0];const bool simple=fade.size()>8 && fade[8]!=0;
        stage_spec(fade);
        background(fade[7]!=0 && !simple);if(simple && fade[7]!=0)fonts(true);actors();hud();fonts();
        select(frame);context->RSSetState(unculled.p);context->OMSetDepthStencilState(depthOff.p,0);feedback(2);draw_fade(fade);
    }
    void capture_target(Target& target,const char* path) {
        D3D11_TEXTURE2D_DESC desc;target.texture->GetDesc(&desc);desc.BindFlags=0;desc.Usage=D3D11_USAGE_STAGING;desc.CPUAccessFlags=D3D11_CPU_ACCESS_READ;
        Com<ID3D11Texture2D> staging;check(device->CreateTexture2D(&desc,nullptr,&staging.p),"Create frame readback");
        context->CopyResource(staging.p,target.texture.p);D3D11_MAPPED_SUBRESOURCE data;
        check(context->Map(staging.p,0,D3D11_MAP_READ,0,&data),"Read native frame");
        FILE* out=std::fopen(path,"wb");if(!out){context->Unmap(staging.p,0);throw std::runtime_error("Cannot write native capture");}
        std::vector<unsigned char> row(desc.Width*4);bool ok=true;
        for(unsigned y=0;y<desc.Height;++y){
            const unsigned char* pixels=static_cast<const unsigned char*>(data.pData)+size_t(y)*data.RowPitch;
            if(desc.Format==DXGI_FORMAT_B8G8R8A8_UNORM){std::memcpy(row.data(),pixels,row.size());
                for(unsigned x=0;x<desc.Width;++x)std::swap(row[4*x],row[4*x+2]);pixels=row.data();}
            if(std::fwrite(pixels,4,desc.Width,out)!=desc.Width)ok=false;
        }
        context->Unmap(staging.p,0);if(std::fclose(out))ok=false;if(!ok)throw std::runtime_error("Native capture write failed");
    }
    void capture_png(const char* path) {
        D3D11_TEXTURE2D_DESC desc;frame.texture->GetDesc(&desc);desc.BindFlags=0;desc.Usage=D3D11_USAGE_STAGING;desc.CPUAccessFlags=D3D11_CPU_ACCESS_READ;
        Com<ID3D11Texture2D> staging;check(device->CreateTexture2D(&desc,nullptr,&staging.p),"Create snapshot readback");
        const unsigned stride=1+desc.Width*3;std::vector<unsigned char> pixels(size_t(stride)*desc.Height);
        context->CopyResource(staging.p,frame.texture.p);D3D11_MAPPED_SUBRESOURCE data;
        check(context->Map(staging.p,0,D3D11_MAP_READ,0,&data),"Read native snapshot");
        const bool bgra=desc.Format==DXGI_FORMAT_B8G8R8A8_UNORM;
        for(unsigned y=0;y<desc.Height;++y){
            auto target=pixels.data()+size_t(y)*stride;target[0]=0;
            const auto source=static_cast<const unsigned char*>(data.pData)+size_t(y)*data.RowPitch;
            for(unsigned x=0;x<desc.Width;++x){target[1+x*3]=source[x*4+(bgra?2:0)];target[2+x*3]=source[x*4+1];target[3+x*3]=source[x*4+(bgra?0:2)];}
        }
        context->Unmap(staging.p,0);
        uLongf length=compressBound(uLong(pixels.size()));std::vector<unsigned char> packed(length);
        if(compress2(packed.data(),&length,pixels.data(),uLong(pixels.size()),Z_DEFAULT_COMPRESSION)!=Z_OK)throw std::runtime_error("Faild to create snapshot.");
        // Retail4376f3 skips the PNG writer when fopen_s leaves a null FILE,
        // releases the readback storage and returns to the running game.
        FILE* file=std::fopen(path,"wb");if(!file)return;
        bool ok=true;
        auto word=[&](unsigned v){const unsigned char bytes[]={static_cast<unsigned char>(v>>24),static_cast<unsigned char>(v>>16),static_cast<unsigned char>(v>>8),static_cast<unsigned char>(v)};ok&=std::fwrite(bytes,1,4,file)==4;};
        auto chunk=[&](const char* type,const unsigned char* bytes,unsigned size){
            word(size);ok&=std::fwrite(type,1,4,file)==4;if(size)ok&=std::fwrite(bytes,1,size,file)==size;
            uLong crc=crc32(0,reinterpret_cast<const Bytef*>(type),4);if(size)crc=crc32(crc,bytes,size);word(unsigned(crc));
        };
        const unsigned char signature[]={137,80,78,71,13,10,26,10};ok&=std::fwrite(signature,1,8,file)==8;
        const unsigned char header[]={static_cast<unsigned char>(desc.Width>>24),static_cast<unsigned char>(desc.Width>>16),static_cast<unsigned char>(desc.Width>>8),static_cast<unsigned char>(desc.Width),static_cast<unsigned char>(desc.Height>>24),static_cast<unsigned char>(desc.Height>>16),static_cast<unsigned char>(desc.Height>>8),static_cast<unsigned char>(desc.Height),8,2,0,0,0};
        chunk("IHDR",header,sizeof header);chunk("IDAT",packed.data(),unsigned(length));chunk("IEND",nullptr,0);
        if(std::fclose(file))ok=false;if(!ok)throw std::runtime_error("Faild to create snapshot.");
    }
    void capture_layer(const char* layer,const char* path) {
        if(!std::strcmp(layer,"status")) {
            // Diagnostic only, after normal Present/readback. Redraw the live
            // info, status and higher slots over two opaque backgrounds.
            // This never substitutes those pixels for the normal frame.
            if(!actorFrame.connections || !menuMode)throw std::runtime_error("No live battle render slots");
            Target scratch,copy;
            target(scratch,1280,720,DXGI_FORMAT_B8G8R8A8_UNORM);
            target(copy,1280,720,DXGI_FORMAT_B8G8R8A8_UNORM);
            std::swap(scratch,frame);std::swap(copy,previous);
            const auto actorsBefore=actorStats;const auto fontsBefore=fontStats;const auto effectsBefore=effectStats;
            const auto cursor=actorStencilCursor;
            const unsigned triangles=pointTriangles,multiplies=patMultiplyDraws,masks=patMaskDraws,absent=missing;
            for(int white=0;white<2;++white) {
                const float value=float(white),rgba[]={value,value,value,1};
                actorStencilCursor=cursor;
                context->ClearRenderTargetView(frame.output.p,rgba);
                context->ClearDepthStencilView(depthView.p,D3D11_CLEAR_DEPTH|D3D11_CLEAR_STENCIL,1,0);
                fonts(false,false,12);
                capture_target(frame,(std::string(path)+(white?".white":".black")).c_str());
            }
            std::swap(scratch,frame);std::swap(copy,previous);
            actorStats=actorsBefore;fontStats=fontsBefore;effectStats=effectsBefore;actorStencilCursor=cursor;
            pointTriangles=triangles;patMultiplyDraws=multiplies;patMaskDraws=masks;
            if(missing!=absent)throw std::runtime_error("Missing status probe material");
            return;
        }
        if(!std::strcmp(layer,"constants")) {
            FILE* file=std::fopen(path,"wb");if(!file)throw std::runtime_error("Cannot write native draw constants");
            D3D11_DEPTH_STENCIL_DESC ds;depthOn->GetDesc(&ds);D3D11_TEXTURE2D_DESC dt;depth->GetDesc(&dt);
            const unsigned depthState[]={unsigned(ds.DepthEnable),unsigned(ds.DepthWriteMask),unsigned(ds.DepthFunc),unsigned(dt.Format)};
            bool ok=std::fwrite(stageProjection,4,16,file)==16 && std::fwrite(bloomWeights,4,8,file)==8 && std::fwrite(depthState,4,4,file)==4;
            if(std::fclose(file))ok=false;if(!ok)throw std::runtime_error("Native draw constants write failed");return;
        }
        if(!std::strcmp(layer,"stage")){capture_target(stage,path);return;}
        if(!std::strcmp(layer,"bloom")){capture_target(bright,path);return;}
        if(std::strcmp(layer,"background"))throw std::runtime_error("Unknown native capture layer");
        // Re-present existing targets once; do not advance temporal bloom or copy in the game loop.
        Target output;target(output,1280,720);context->RSSetState(unculled.p);context->OMSetDepthStencilState(depthOff.p,0);
        context->VSSetShader(postVS.p,nullptr,0);context->IASetInputLayout(nullptr);
        context->IASetPrimitiveTopology(D3D11_PRIMITIVE_TOPOLOGY_TRIANGLELIST);context->OMSetBlendState(nullptr,nullptr,0xffffffff);
        ID3D11SamplerState* states[]={sampler[0].p,sampler[1].p,sampler[2].p};context->PSSetSamplers(0,3,states);
        context->PSSetConstantBuffers(1,1,&postBuffer.p);
        auto glow=stageFilterBound?bright.view.p:stage.view.p;
        context->PSSetShaderResources(1,1,&glow);
        PostConstants constants={};constants.parameters[3]=stageFilterBound?bloomStrength:0.f;
        post(output,stage,presentPS.p,constants,1280,720);capture_target(output,path);
    }
};
NativeRenderer::NativeRenderer(HWND window,bool warp,const char* assets):impl(new Impl){impl->initialize(window,warp,assets);}
NativeRenderer::~NativeRenderer(){if(impl->swap.p && impl->fullscreen)impl->swap->SetFullscreenState(FALSE,nullptr);}
void NativeRenderer::update(const char* packet){impl->update(packet);}
void NativeRenderer::draw(){impl->draw();}
void NativeRenderer::set_actor_frame(NativeActorFrame frame){if(bool(frame.connections)!=bool(impl->actorFrame.connections))impl->stageDirty=true;impl->actorFrame=std::move(frame);}
unsigned NativeRenderer::draw_actor(NativeActorImages& images,const ActorPatternTake& take,unsigned key,const float* world,const float* projection,const float* color){const unsigned draws=impl->draw_actor(images,take,key,world,projection,color);impl->unbind();return draws;}
void NativeRenderer::reset(){impl->reset();}
void NativeRenderer::capture(const char* path){impl->capture_target(impl->frame,path);}
void NativeRenderer::capture_png(const char* path){impl->capture_png(path);}
void NativeRenderer::capture_layer(const char* layer,const char* path){impl->capture_layer(layer,path);}
void NativeRenderer::present(){if(impl->swap.p){impl->context->CopyResource(impl->backbuffer.p,impl->frame.texture.p);check(impl->swap->Present(impl->vsync?1:0,0),"Present native frame");}}
void NativeRenderer::set_window_mode(bool fullscreen,bool vsync) {
    native_window_mode_apply(impl->swap.p,impl->fullscreen,impl->vsync,fullscreen,vsync);
}
bool NativeRenderer::is_fullscreen() const {
    return observe_fullscreen()==1;
}
int NativeRenderer::observe_fullscreen() const {
    BOOL state=FALSE;
    if(!impl->swap.p || FAILED(impl->swap->GetFullscreenState(&state,nullptr)))return -1;
    return state==TRUE?1:0;
}
unsigned NativeRenderer::missing_visuals()const{return impl->missing;}
NativeEffectStats NativeRenderer::effect_stats()const{return impl->effectStats;}
unsigned NativeRenderer::point_triangle_count()const{return impl->pointTriangles;}
unsigned NativeRenderer::pat_multiply_count()const{return impl->patMultiplyDraws;}
unsigned NativeRenderer::pat_mask_count()const{return impl->patMaskDraws;}
NativeFontStats NativeRenderer::font_stats()const{return impl->fontStats;}
NativeActorRenderStats NativeRenderer::actor_stats()const{return impl->actorStats;}
NativeStageStats NativeRenderer::stage_stats()const{return impl->stageStats;}
}
