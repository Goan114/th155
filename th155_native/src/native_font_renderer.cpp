#include "native_font_renderer.h"
#include "render_font_vs.h"
#include "render_font_grad_vs.h"
#include "render_font_ps.h"
#include "render_font_outline_ps.h"
#include "render_font_interpolated_ps.h"
#include "native_ui_geometry.h"
#include <map>
#include <cstdio>
#include <cfloat>
#include <cstring>
#include <stdexcept>
#include <cmath>
#include <algorithm>
namespace th155 {
namespace {
template<class T> struct Com {
    T* p=nullptr;~Com(){if(p)p->Release();}T* operator->()const{return p;}
};
void check(HRESULT hr,const char* name){if(FAILED(hr))throw std::runtime_error(name);}
}
struct NativeFontRenderer::Impl {
    ID3D11Device* device;ID3D11DeviceContext* context;
    Com<ID3D11VertexShader> vs,gradVS;Com<ID3D11PixelShader> ps,outlinePS,interpolatedPS;
    Com<ID3D11InputLayout> layout;Com<ID3D11SamplerState> sampler;
    Com<ID3D11BlendState> blend;Com<ID3D11RasterizerState> raster;Com<ID3D11DepthStencilState> depth;
    Com<ID3D11Buffer> vertices,indices,constants,outlineConstants;
    Com<ID3D11Buffer> triangleVertices,samplingConstants;
    Com<ID3D11Texture2D> previous;Com<ID3D11ShaderResourceView> previousView;
    D3D11_TEXTURE2D_DESC previousDesc={};
    bool useDriverUiSampling=false;
    std::map<unsigned,ID3D11ShaderResourceView*> fonts;unsigned capacity=0;
    ~Impl(){for(auto& f:fonts)f.second->Release();context->Release();device->Release();}
    void initialize(ID3D11Device* d,ID3D11DeviceContext* c) {
        // Preserve original indexed glyph interpolation on WineD3D.
        useDriverUiSampling=GetModuleHandleW(L"wined3d.dll")!=nullptr;
        device=d;context=c;device->AddRef();context->AddRef();
        check(device->CreateVertexShader(NativeFontVS,sizeof NativeFontVS,nullptr,&vs.p),"Create font VS");
        check(device->CreateVertexShader(NativeFontGradVS,sizeof NativeFontGradVS,nullptr,&gradVS.p),"Create gradient font VS");
        check(device->CreatePixelShader(NativeFontPS,sizeof NativeFontPS,nullptr,&ps.p),"Create font PS");
        check(device->CreatePixelShader(NativeFontOutlinePS,sizeof NativeFontOutlinePS,nullptr,&outlinePS.p),"Create outline font PS");
        check(device->CreatePixelShader(NativeFontInterpolatedPS,sizeof NativeFontInterpolatedPS,nullptr,&interpolatedPS.p),"Create interpolated font PS");
        const D3D11_INPUT_ELEMENT_DESC attributes[]={
            {"POSITION",0,DXGI_FORMAT_R32G32B32_FLOAT,0,0,D3D11_INPUT_PER_VERTEX_DATA,0},
            {"COLOR",0,DXGI_FORMAT_R8G8B8A8_UNORM,0,12,D3D11_INPUT_PER_VERTEX_DATA,0},
            {"TEXCOORD",0,DXGI_FORMAT_R32G32B32_FLOAT,0,16,D3D11_INPUT_PER_VERTEX_DATA,0}};
        check(device->CreateInputLayout(attributes,3,NativeFontVS,sizeof NativeFontVS,&layout.p),"Create font input layout");
        D3D11_SAMPLER_DESC s={};s.Filter=D3D11_FILTER_COMPARISON_MIN_MAG_MIP_LINEAR;
        s.AddressU=s.AddressV=s.AddressW=D3D11_TEXTURE_ADDRESS_WRAP;s.ComparisonFunc=D3D11_COMPARISON_ALWAYS;
        s.MinLOD=-FLT_MAX;s.MaxLOD=FLT_MAX;
        check(device->CreateSamplerState(&s,&sampler.p),"Create font sampler");
        D3D11_BLEND_DESC b={};auto& rt=b.RenderTarget[0];rt.BlendEnable=TRUE;
        rt.SrcBlend=D3D11_BLEND_SRC_ALPHA;rt.DestBlend=D3D11_BLEND_INV_SRC_ALPHA;
        rt.BlendOp=rt.BlendOpAlpha=D3D11_BLEND_OP_ADD;rt.SrcBlendAlpha=D3D11_BLEND_ONE;rt.DestBlendAlpha=D3D11_BLEND_ZERO;rt.RenderTargetWriteMask=15;
        check(device->CreateBlendState(&b,&blend.p),"Create font blend");
        D3D11_RASTERIZER_DESC r={};r.FillMode=D3D11_FILL_SOLID;r.CullMode=D3D11_CULL_NONE;r.DepthClipEnable=TRUE;
        check(device->CreateRasterizerState(&r,&raster.p),"Create font rasterizer");
        D3D11_DEPTH_STENCIL_DESC z={};z.DepthWriteMask=D3D11_DEPTH_WRITE_MASK_ALL;z.DepthFunc=D3D11_COMPARISON_LESS;
        check(device->CreateDepthStencilState(&z,&depth.p),"Create font depth state");
        D3D11_BUFFER_DESC buffer={};buffer.BindFlags=D3D11_BIND_CONSTANT_BUFFER;buffer.ByteWidth=96;
        check(device->CreateBuffer(&buffer,nullptr,&constants.p),"Create font constants");
        buffer.ByteWidth=16;check(device->CreateBuffer(&buffer,nullptr,&outlineConstants.p),"Create font outline constants");
        buffer.ByteWidth=48;check(device->CreateBuffer(&buffer,nullptr,&samplingConstants.p),"Create font sampling constants");
        buffer.ByteWidth=3*sizeof(NativeFont::Vertex);buffer.BindFlags=D3D11_BIND_VERTEX_BUFFER;
        buffer.Usage=D3D11_USAGE_DYNAMIC;buffer.CPUAccessFlags=D3D11_CPU_ACCESS_WRITE;
        check(device->CreateBuffer(&buffer,nullptr,&triangleVertices.p),"Create font triangle stream");
    }
    void load(unsigned id,const char* path) {
        if(fonts.count(id))return;
        FILE* file=std::fopen(path,"rb");if(!file)throw std::runtime_error("Missing font bitmap");
        std::fseek(file,0,SEEK_END);long bytes=std::ftell(file);std::rewind(file);
        std::vector<unsigned char> data(bytes>0?bytes:0);
        bool ok=bytes>0 && std::fread(data.data(),1,data.size(),file)==data.size();std::fclose(file);
        if(!ok)throw std::runtime_error("Incomplete font bitmap");
        auto font=NativeFont::read(data);unsigned offset=NativeFont::u32(data.data()+10),pitch=font.width*4;
        std::vector<unsigned char> topdown(size_t(pitch)*font.height);
        for(unsigned y=0;y<font.height;++y)std::memcpy(topdown.data()+size_t(y)*pitch,data.data()+offset+size_t(font.height-1-y)*pitch,pitch);
        D3D11_TEXTURE2D_DESC desc={};desc.Width=font.width;desc.Height=font.height;
        desc.MipLevels=desc.ArraySize=desc.SampleDesc.Count=1;desc.Format=DXGI_FORMAT_B8G8R8A8_UNORM;
        desc.Usage=D3D11_USAGE_IMMUTABLE;desc.BindFlags=D3D11_BIND_SHADER_RESOURCE;
        D3D11_SUBRESOURCE_DATA initial={topdown.data(),pitch,0};Com<ID3D11Texture2D> image;
        check(device->CreateTexture2D(&desc,&initial,&image.p),"Upload font atlas");
        ID3D11ShaderResourceView* view=nullptr;check(device->CreateShaderResourceView(image.p,nullptr,&view),"Create font SRV");fonts.emplace(id,view);
    }
    bool interpolated(ID3D11ShaderResourceView* font,const NativeFont::Vertex* data,unsigned count,const NativeFontDraw& draw) {
        if(draw.gradation || draw.matrix[3]!=0 || draw.matrix[7]!=0 || draw.matrix[11]!=0 || draw.matrix[15]!=1)return false;
        // Keep hardware clipping for text crossing a depth plane. The affine
        // path below preserves XY coverage and does not split in Z.
        for(unsigned i=0;i<count;++i) {
            const auto& v=data[i];float z=v.x*draw.matrix[2]+v.y*draw.matrix[6];z=z+v.z*draw.matrix[10];z=z+draw.matrix[14];
            if(z<0 || z>1)return false;
        }
        D3D11_VIEWPORT viewport;unsigned num=1;context->RSGetViewports(&num,&viewport);
        if(viewport.Width!=1280 || viewport.Height!=720 || viewport.TopLeftX!=0 || viewport.TopLeftY!=0)return false;
        Com<ID3D11RenderTargetView> target;context->OMGetRenderTargets(1,&target.p,nullptr);if(!target.p)return false;
        Com<ID3D11Resource> resource;target->GetResource(&resource.p);Com<ID3D11Texture2D> texture;
        if(FAILED(resource->QueryInterface(__uuidof(ID3D11Texture2D),(void**)&texture.p)))return false;
        D3D11_TEXTURE2D_DESC desc;texture->GetDesc(&desc);
        if(desc.Format!=DXGI_FORMAT_R8G8B8A8_UNORM && desc.Format!=DXGI_FORMAT_B8G8R8A8_UNORM)return false;
        if(!previous.p || previousDesc.Width!=desc.Width || previousDesc.Height!=desc.Height || previousDesc.Format!=desc.Format) {
            if(previousView.p){previousView.p->Release();previousView.p=nullptr;}if(previous.p){previous.p->Release();previous.p=nullptr;}
            previousDesc=desc;desc.BindFlags=D3D11_BIND_SHADER_RESOURCE;desc.Usage=D3D11_USAGE_DEFAULT;desc.CPUAccessFlags=0;
            check(device->CreateTexture2D(&desc,nullptr,&previous.p),"Create font background");check(device->CreateShaderResourceView(previous.p,nullptr,&previousView.p),"Create font background view");
        }
        NativeFontDraw identity=draw;std::memset(identity.matrix,0,64);identity.matrix[0]=identity.matrix[5]=identity.matrix[10]=identity.matrix[15]=1;
        context->UpdateSubresource(constants.p,0,nullptr,identity.matrix,0,0);
        context->IASetInputLayout(layout.p);context->IASetPrimitiveTopology(D3D11_PRIMITIVE_TOPOLOGY_TRIANGLELIST);
        unsigned stride=sizeof(NativeFont::Vertex),offset=0;context->IASetVertexBuffers(0,1,&triangleVertices.p,&stride,&offset);
        context->VSSetShader(vs.p,nullptr,0);context->VSSetConstantBuffers(0,1,&constants.p);
        context->PSSetShader(interpolatedPS.p,nullptr,0);context->PSSetShaderResources(0,1,&font);context->PSSetConstantBuffers(1,1,&samplingConstants.p);
        context->RSSetState(raster.p);context->OMSetDepthStencilState(depth.p,0);context->OMSetBlendState(nullptr,nullptr,0xffffffff);
        for(unsigned glyph=0;glyph<count;glyph+=4) {
            NativeUiVertex quad[4];float left=1280,top=720,right=0,bottom=0;const float* m=draw.matrix;
            for(unsigned i=0;i<4;++i) {
                const auto& v=data[glyph+i];float x=v.x*m[0]+v.y*m[4];x=x+v.z*m[8];x=x+m[12];
                float y=v.x*m[1]+v.y*m[5];y=y+v.z*m[9];y=y+m[13];quad[i]={x,y,v.u,v.v,false};
                float px=float(double(x)*640.+640.),py=float(double(y)*-360.+360.);
                left=(std::min)(left,px);right=(std::max)(right,px);top=(std::min)(top,py);bottom=(std::max)(bottom,py);
            }
            NativeUiTriangle triangles[14];unsigned n=native_ui_triangles(quad,triangles,true,false);
            D3D11_BOX box={unsigned((std::max)(0.f,std::floor(left))),unsigned((std::max)(0.f,std::floor(top))),0,
                unsigned((std::min)(1280.f,std::ceil(right))),unsigned((std::min)(720.f,std::ceil(bottom))),1};
            if(box.left>=box.right || box.top>=box.bottom)continue;
            context->OMSetRenderTargets(0,nullptr,nullptr);context->CopySubresourceRegion(previous.p,0,box.left,box.top,0,resource.p,0,&box);
            context->PSSetShaderResources(1,1,&previousView.p);context->OMSetRenderTargets(1,&target.p,nullptr);
            for(unsigned t=0;t<n;++t) {
                NativeFont::Vertex stream[3];for(unsigned i=0;i<3;++i) {
                    auto& v=triangles[t].vertex[i];float x,y;native_ui_snap_position(v.x,v.y,x,y);stream[i]={x,y,.5f,data[glyph].mask,v.u,v.v,0};
                }
                D3D11_MAPPED_SUBRESOURCE map;check(context->Map(triangleVertices.p,0,D3D11_MAP_WRITE_DISCARD,0,&map),"Map font triangle");
                std::memcpy(map.pData,stream,sizeof stream);context->Unmap(triangleVertices.p,0);
                float params[12]={};std::memcpy(params,triangles[t].dx,8);std::memcpy(params+2,triangles[t].dy,8);std::memcpy(params+4,triangles[t].origin,8);
                params[8]=draw.threshold;params[9]=draw.outlineScale;params[10]=draw.outline?1.f:0.f;
                context->UpdateSubresource(samplingConstants.p,0,nullptr,params,0,0);context->Draw(3,0);
            }
            ID3D11ShaderResourceView* empty=nullptr;context->PSSetShaderResources(1,1,&empty);
        }
        return true;
    }
    void draw(unsigned id,const NativeFont::Vertex* data,unsigned count,const NativeFontDraw& draw) {
        if(!count)return;
        if(count%4 || count>65536)throw std::runtime_error("Unsupported font vertex count");
        auto font=fonts.find(id);if(font==fonts.end())throw std::runtime_error("Unloaded font atlas");
        if(!useDriverUiSampling && interpolated(font->second,data,count,draw))return;
        if(count>capacity) {
            if(vertices.p){vertices.p->Release();vertices.p=nullptr;}if(indices.p){indices.p->Release();indices.p=nullptr;}
            capacity=256;while(capacity<count)capacity*=2;
            D3D11_BUFFER_DESC buffer={};buffer.BindFlags=D3D11_BIND_VERTEX_BUFFER;buffer.ByteWidth=capacity*sizeof(NativeFont::Vertex);
            buffer.Usage=D3D11_USAGE_DYNAMIC;buffer.CPUAccessFlags=D3D11_CPU_ACCESS_WRITE;
            check(device->CreateBuffer(&buffer,nullptr,&vertices.p),"Create font vertex buffer");
            std::vector<unsigned short> index(capacity/4*6);
            for(unsigned i=0;i<capacity/4;++i){const unsigned values[]={4*i,4*i+1,4*i+2,4*i+1,4*i+2,4*i+3};for(unsigned k=0;k<6;++k)index[6*i+k]=static_cast<unsigned short>(values[k]);}
            buffer={};buffer.BindFlags=D3D11_BIND_INDEX_BUFFER;buffer.ByteWidth=unsigned(index.size()*2);buffer.Usage=D3D11_USAGE_IMMUTABLE;
            D3D11_SUBRESOURCE_DATA initial={index.data(),0,0};check(device->CreateBuffer(&buffer,&initial,&indices.p),"Create font index buffer");
        }
        D3D11_MAPPED_SUBRESOURCE map;check(context->Map(vertices.p,0,D3D11_MAP_WRITE_DISCARD,0,&map),"Map font vertices");
        std::memcpy(map.pData,data,count*sizeof(NativeFont::Vertex));context->Unmap(vertices.p,0);
        context->UpdateSubresource(constants.p,0,nullptr,draw.matrix,0,0);
        const float params[]={draw.threshold,draw.outlineScale,0,0};context->UpdateSubresource(outlineConstants.p,0,nullptr,params,0,0);
        context->IASetInputLayout(layout.p);context->IASetPrimitiveTopology(D3D11_PRIMITIVE_TOPOLOGY_TRIANGLELIST);
        const unsigned stride=sizeof(NativeFont::Vertex),offset=0;context->IASetVertexBuffers(0,1,&vertices.p,&stride,&offset);
        context->IASetIndexBuffer(indices.p,DXGI_FORMAT_R16_UINT,0);
        context->VSSetShader(draw.gradation?gradVS.p:vs.p,nullptr,0);context->PSSetShader(draw.outline?outlinePS.p:ps.p,nullptr,0);
        context->VSSetConstantBuffers(0,1,&constants.p);context->PSSetConstantBuffers(0,1,&outlineConstants.p);
        context->PSSetShaderResources(0,1,&font->second);context->PSSetSamplers(0,1,&sampler.p);
        context->RSSetState(raster.p);context->OMSetDepthStencilState(depth.p,0);context->OMSetBlendState(blend.p,nullptr,0xffffffff);
        context->DrawIndexed(count/4*6,0,0);
    }
};
NativeFontRenderer::NativeFontRenderer(ID3D11Device* d,ID3D11DeviceContext* c):impl(new Impl){impl->initialize(d,c);}
NativeFontRenderer::~NativeFontRenderer()=default;
void NativeFontRenderer::load(unsigned id,const char* path){impl->load(id,path);}
void NativeFontRenderer::draw(unsigned id,const NativeFont::Vertex* v,unsigned n,const NativeFontDraw& d){impl->draw(id,v,n,d);}
}
