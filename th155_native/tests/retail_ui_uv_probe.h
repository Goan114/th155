// Diagnostic only: inspect UV words in the actual retail draw context.
// Restore the entire original target and all changed bindings before forwarding.
#ifndef TH155_RETAIL_UI_UV_PROBE_H
#define TH155_RETAIL_UI_UV_PROBE_H
#include "../build/native/ui-capture-uv-ps.h"
static unsigned uiUVDraw=~0u,uiUVX,uiUVY;
static HRESULT ui_uv_probe(ID3D11DeviceContext* c,UINT count,UINT start,unsigned observed[7]) {
    if(count!=4)return E_INVALIDARG;
    Com<ID3D11RenderTargetView> rtv;Com<ID3D11DepthStencilView> dsv;c->OMGetRenderTargets(1,&rtv.p,&dsv.p);if(!rtv.p)return E_FAIL;
    Com<ID3D11Resource> resource;rtv->GetResource(&resource.p);Com<ID3D11Texture2D> target;HRESULT hr=resource->QueryInterface(__uuidof(ID3D11Texture2D),(void**)&target.p);if(FAILED(hr))return hr;
    D3D11_TEXTURE2D_DESC desc;target->GetDesc(&desc);if(uiUVX>=desc.Width || uiUVY>=desc.Height || desc.MipLevels!=1 || desc.ArraySize!=1 || desc.SampleDesc.Count!=1 || desc.Format!=DXGI_FORMAT_B8G8R8A8_UNORM)return E_INVALIDARG;
    Com<ID3D11DepthStencilState> depth;UINT reference=0;c->OMGetDepthStencilState(&depth.p,&reference);D3D11_DEPTH_STENCIL_DESC ds={};if(depth.p)depth->GetDesc(&ds);if(ds.DepthEnable || ds.StencilEnable)return E_NOTIMPL;
    Com<ID3D11PixelShader> oldPS;c->PSGetShader(&oldPS.p,nullptr,nullptr);Com<ID3D11Buffer> oldCB;c->PSGetConstantBuffers(1,1,&oldCB.p);
    Com<ID3D11BlendState> oldBlend;FLOAT factor[4];UINT mask;c->OMGetBlendState(&oldBlend.p,factor,&mask);
    Com<ID3D11Texture2D> snapshot,staging;desc.BindFlags=0;desc.MiscFlags=0;desc.CPUAccessFlags=0;desc.Usage=D3D11_USAGE_DEFAULT;hr=device->CreateTexture2D(&desc,nullptr,&snapshot.p);if(FAILED(hr))return hr;
    desc.Width=desc.Height=1;desc.Usage=D3D11_USAGE_STAGING;desc.CPUAccessFlags=D3D11_CPU_ACCESS_READ;hr=device->CreateTexture2D(&desc,nullptr,&staging.p);if(FAILED(hr))return hr;
    Com<ID3D11PixelShader> ps;hr=device->CreatePixelShader(NativeUiCaptureUVPS,sizeof NativeUiCaptureUVPS,nullptr,&ps.p);if(FAILED(hr))return hr;
    Com<ID3D11Buffer> cb;D3D11_BUFFER_DESC bd={16,D3D11_USAGE_DEFAULT,D3D11_BIND_CONSTANT_BUFFER};hr=device->CreateBuffer(&bd,nullptr,&cb.p);if(FAILED(hr))return hr;
    c->OMSetRenderTargets(0,nullptr,nullptr);c->CopyResource(snapshot.p,target.p);c->OMSetRenderTargets(1,&rtv.p,dsv.p);
    struct Restore {
        ID3D11DeviceContext* c;ID3D11Texture2D* target;ID3D11Texture2D* snapshot;ID3D11RenderTargetView* rtv;ID3D11DepthStencilView* dsv;ID3D11PixelShader* ps;ID3D11Buffer* cb;ID3D11BlendState* blend;FLOAT* factor;UINT mask;
        ~Restore(){c->OMSetRenderTargets(0,nullptr,nullptr);c->CopyResource(target,snapshot);c->OMSetRenderTargets(1,&rtv,dsv);c->PSSetShader(ps,nullptr,0);c->PSSetConstantBuffers(1,1,&cb);c->OMSetBlendState(blend,factor,mask);}
    }restore={c,target.p,snapshot.p,rtv.p,dsv.p,oldPS.p,oldCB.p,oldBlend.p,factor,mask};
    c->PSSetShader(ps.p,nullptr,0);c->PSSetConstantBuffers(1,1,&cb.p);c->OMSetBlendState(nullptr,nullptr,0xffffffff);
    for(unsigned channel=0;channel<7;++channel){unsigned data[4]={channel};c->UpdateSubresource(cb.p,0,nullptr,data,0,0);const float sentinel[]={173.f/255,222.f/255,173.f/255,222.f/255};c->ClearRenderTargetView(rtv.p,sentinel);realDraw(c,count,start);
        D3D11_BOX box={uiUVX,uiUVY,0,uiUVX+1,uiUVY+1,1};c->CopySubresourceRegion(staging.p,0,0,0,0,target.p,0,&box);D3D11_MAPPED_SUBRESOURCE mapped;
        hr=c->Map(staging.p,0,D3D11_MAP_READ,0,&mapped);if(FAILED(hr))return hr;const auto* pixel=(const unsigned char*)mapped.pData;
        observed[channel]=unsigned(pixel[2])|(unsigned(pixel[1])<<8)|(unsigned(pixel[0])<<16)|(unsigned(pixel[3])<<24);c->Unmap(staging.p,0);
    }
    if(observed[2]==0xdeaddead)return S_FALSE;
    observed[0]^=observed[2];observed[1]^=observed[2];
    return S_OK;
}
static void record_ui_uv_probe(ID3D11DeviceContext* c,UINT count,UINT start) {
    Com<ID3D11ShaderResourceView> source;c->PSGetShaderResources(0,1,&source.p);
    if(source.p){Com<ID3D11Resource> resource;source->GetResource(&resource.p);char name[64];sprintf_s(name,"draw-%03u-uv-source.bin",drawNumber);save_texture(c,resource.p,name);}
    unsigned values[11]={drawNumber,uiUVX,uiUVY,0,0,0,0,0,0,0,0};
    values[3]=unsigned(ui_uv_probe(c,count,start,values+4));char name[64];sprintf_s(name,"draw-%03u-uv-probe.bin",drawNumber);save(name,values,sizeof values);fprintf(logFile," ui_uv_probe_hr=%08x",values[3]);
    Com<ID3D11Buffer> cb;c->VSGetConstantBuffers(0,1,&cb.p);sprintf_s(name,"draw-%03u-uv-vs0.bin",drawNumber);save_buffer(c,cb.p,name,80);
    Com<ID3D11Buffer> vb;UINT stride,offset;c->IAGetVertexBuffers(0,1,&vb.p,&stride,&offset);sprintf_s(name,"draw-%03u-uv-vb.bin",drawNumber);save_buffer(c,vb.p,name,offset+stride*(start+count));fprintf(logFile," uv_vb_stride=%u uv_vb_offset=%u",stride,offset);
}
#endif
