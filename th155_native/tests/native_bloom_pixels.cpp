// Execute the original blur VS/PS on WARP with observed sampler/target states.
// Input: eight float32 weights followed by 128x72 RGBA8 source frames.
// Output: horizontal then vertical RGBA8 results for every source frame.
// Optional bright VS/PS arguments enable extraction + temporal feedback and
// prepend each extraction output. The controlled history starts at black.
// --stage-black or --stage-white runs one 1280x720 RGBA8 frame through the
// hardware driver 96 times. Record all three passes on the first and last draw.
#include <d3d11.h>
#include <float.h>
#include <stdio.h>
#include <vector>
#include <stdexcept>
#include <string.h>

template<class T> struct Com {
    T* p; Com():p(0){} ~Com(){if(p)p->Release();}
    T* operator->(){return p;}
};
static void check(HRESULT hr,const char* label) {
    if(FAILED(hr))throw std::runtime_error(label);
}
static std::vector<unsigned char> read(const char* path) {
    FILE* f=0;if(fopen_s(&f,path,"rb"))throw std::runtime_error("input open");
    fseek(f,0,SEEK_END);long n=ftell(f);rewind(f);
    if(n<=0){fclose(f);throw std::runtime_error("empty input");}
    std::vector<unsigned char> bytes(n);bool ok=fread(&bytes[0],1,n,f)==size_t(n);fclose(f);
    if(!ok)throw std::runtime_error("input read");return bytes;
}
static int run(int argc,char** argv) {
    const bool captureDriver=argc>1 && !strcmp(argv[argc-1],"--capture-driver");
    if(captureDriver)--argc;
    const bool stage=argc==8 && (!strcmp(argv[7],"--stage-black") || !strcmp(argv[7],"--stage-white"));
    const bool temporal=argc==7 || stage;
    if(argc!=5 && !temporal)return 2;
    const unsigned width=128,height=72,frameBytes=width*height*4;
    const unsigned sourceWidth=stage ? 1280 : width,sourceHeight=stage ? 720 : height;
    std::vector<unsigned char> vertex=read(argv[1]),pixel=read(argv[2]),input=read(argv[3]);
    if(stage) {
        if(input.size()!=32+sourceWidth*sourceHeight*4)return 2;
    } else if(input.size()<=32 || (input.size()-32)%frameBytes || (input.size()-32)/frameBytes>32)return 2;
    Com<ID3D11Device> device;Com<ID3D11DeviceContext> context;
    check(D3D11CreateDevice(0,(stage || captureDriver) ? D3D_DRIVER_TYPE_HARDWARE : D3D_DRIVER_TYPE_WARP,0,0,0,0,
                            D3D11_SDK_VERSION,&device.p,0,&context.p),"D3D11 device");
    Com<IDXGIDevice> dxgi;Com<IDXGIAdapter> adapter;DXGI_ADAPTER_DESC adapterInfo;
    check(device->QueryInterface(__uuidof(IDXGIDevice),(void**)&dxgi.p),"DXGI device");
    check(dxgi->GetAdapter(&adapter.p),"DXGI adapter");check(adapter->GetDesc(&adapterInfo),"DXGI adapter description");
    printf("{\"vendor_id\":%u,\"device_id\":%u,\"adapter_luid\":[%u,%u]}\n",
           adapterInfo.VendorId,adapterInfo.DeviceId,adapterInfo.AdapterLuid.LowPart,unsigned(adapterInfo.AdapterLuid.HighPart));
    Com<ID3D11VertexShader> vs;Com<ID3D11PixelShader> ps;Com<ID3D11InputLayout> layout;
    check(device->CreateVertexShader(&vertex[0],vertex.size(),0,&vs.p),"original blur VS");
    check(device->CreatePixelShader(&pixel[0],pixel.size(),0,&ps.p),"original blur PS");
    Com<ID3D11VertexShader> brightVS;Com<ID3D11PixelShader> brightPS;
    if(temporal) {
        std::vector<unsigned char> v=read(argv[5]),p=read(argv[6]);
        check(device->CreateVertexShader(&v[0],v.size(),0,&brightVS.p),"original extract VS");
        check(device->CreatePixelShader(&p[0],p.size(),0,&brightPS.p),"original extract PS");
    }
    D3D11_INPUT_ELEMENT_DESC attributes[]={
        {"POSITION",0,DXGI_FORMAT_R32G32B32A32_FLOAT,0,0,D3D11_INPUT_PER_VERTEX_DATA,0},
        {"TEXCOORD",0,DXGI_FORMAT_R32G32_FLOAT,0,16,D3D11_INPUT_PER_VERTEX_DATA,0}};
    check(device->CreateInputLayout(attributes,2,&vertex[0],vertex.size(),&layout.p),"fullscreen layout");
    // D3D top-left corresponds to UV (0,0). Raw WebGL source rows use the
    // same UV-indexed ordering; the symmetric kernel permits direct comparison.
    const float corners[]={-1,1,0,1,0,0, 3,1,0,1,2,0, -1,-3,0,1,0,2};
    D3D11_BUFFER_DESC bd={};bd.ByteWidth=sizeof(corners);bd.BindFlags=D3D11_BIND_VERTEX_BUFFER;
    D3D11_SUBRESOURCE_DATA initial={corners,0,0};Com<ID3D11Buffer> vb,cb;
    check(device->CreateBuffer(&bd,&initial,&vb.p),"fullscreen vertices");
    bd.ByteWidth=48;bd.BindFlags=D3D11_BIND_CONSTANT_BUFFER;
    check(device->CreateBuffer(&bd,0,&cb.p),"blur constants");
    D3D11_TEXTURE2D_DESC td={};td.Width=width;td.Height=height;
    td.MipLevels=td.ArraySize=td.SampleDesc.Count=1;td.Format=DXGI_FORMAT_R8G8B8A8_UNORM;
    td.BindFlags=D3D11_BIND_RENDER_TARGET|D3D11_BIND_SHADER_RESOURCE;
    Com<ID3D11Texture2D> textures[3],staging;
    Com<ID3D11ShaderResourceView> views[3];Com<ID3D11RenderTargetView> targets[3];
    for(unsigned i=0;i<3;++i) {
        td.Width=i ? width : sourceWidth;td.Height=i ? height : sourceHeight;
        check(device->CreateTexture2D(&td,0,&textures[i].p),"RGBA8 blur texture");
        check(device->CreateShaderResourceView(textures[i].p,0,&views[i].p),"blur resource view");
        check(device->CreateRenderTargetView(textures[i].p,0,&targets[i].p),"blur render view");
    }
    td.BindFlags=0;td.Usage=D3D11_USAGE_STAGING;td.CPUAccessFlags=D3D11_CPU_ACCESS_READ;
    check(device->CreateTexture2D(&td,0,&staging.p),"readback texture");
    D3D11_SAMPLER_DESC sd={};sd.Filter=D3D11_FILTER_COMPARISON_MIN_MAG_MIP_LINEAR;
    sd.AddressU=sd.AddressV=sd.AddressW=D3D11_TEXTURE_ADDRESS_BORDER;
    sd.ComparisonFunc=D3D11_COMPARISON_ALWAYS;sd.MinLOD=-FLT_MAX;sd.MaxLOD=FLT_MAX;
    Com<ID3D11SamplerState> sampler;check(device->CreateSamplerState(&sd,&sampler.p),"original black border sampler");
    sd.AddressU=sd.AddressV=sd.AddressW=D3D11_TEXTURE_ADDRESS_CLAMP;
    Com<ID3D11SamplerState> clamp;check(device->CreateSamplerState(&sd,&clamp.p),"original clamp sampler");
    D3D11_BLEND_DESC blend={};D3D11_RENDER_TARGET_BLEND_DESC& rt=blend.RenderTarget[0];
    rt.BlendEnable=TRUE;rt.SrcBlend=D3D11_BLEND_SRC_ALPHA;rt.DestBlend=D3D11_BLEND_INV_SRC_ALPHA;
    rt.SrcBlendAlpha=D3D11_BLEND_ONE;rt.DestBlendAlpha=D3D11_BLEND_ZERO;
    rt.BlendOp=rt.BlendOpAlpha=D3D11_BLEND_OP_ADD;rt.RenderTargetWriteMask=15;
    Com<ID3D11BlendState> normal;check(device->CreateBlendState(&blend,&normal.p),"original normal blend");
    D3D11_RASTERIZER_DESC rd={};rd.FillMode=D3D11_FILL_SOLID;rd.CullMode=D3D11_CULL_NONE;rd.DepthClipEnable=TRUE;
    Com<ID3D11RasterizerState> raster;check(device->CreateRasterizerState(&rd,&raster.p),"fullscreen rasterizer");
    D3D11_VIEWPORT viewport={0,0,float(width),float(height),0,1};unsigned stride=24,offset=0;
    context->IASetInputLayout(layout.p);context->IASetVertexBuffers(0,1,&vb.p,&stride,&offset);
    context->IASetPrimitiveTopology(D3D11_PRIMITIVE_TOPOLOGY_TRIANGLELIST);
    context->VSSetShader(vs.p,0,0);context->PSSetShader(ps.p,0,0);
    context->VSSetConstantBuffers(0,1,&cb.p);context->PSSetConstantBuffers(0,1,&cb.p);
    context->PSSetSamplers(0,1,&sampler.p);context->RSSetState(raster.p);context->RSSetViewports(1,&viewport);
    FILE* output=0;if(fopen_s(&output,argv[4],"wb"))throw std::runtime_error("output open");
    auto capture=[&](unsigned target) {
        context->CopyResource(staging.p,textures[target].p);
        D3D11_MAPPED_SUBRESOURCE mapped;check(context->Map(staging.p,0,D3D11_MAP_READ,0,&mapped),"blur readback");
        bool ok=true;for(unsigned y=0;y<height;++y)
            if(fwrite((char*)mapped.pData+y*mapped.RowPitch,4,width,output)!=width)ok=false;
        context->Unmap(staging.p,0);if(!ok){fclose(output);throw std::runtime_error("output write");}
    };
    const float initialValue=stage && !strcmp(argv[7],"--stage-white") ? 1.f : 0.f;
    const float clear[4]={initialValue,initialValue,initialValue,initialValue};
    context->ClearRenderTargetView(targets[1].p,clear);context->ClearRenderTargetView(targets[2].p,clear);
    const size_t frames=stage ? 96 : (input.size()-32)/frameBytes;
    for(size_t frame=0;frame<frames;++frame) {
        const bool record=!stage || frame==0 || frame+1==frames;
        if(!stage || frame==0)
            context->UpdateSubresource(textures[0].p,0,0,&input[32+frame*frameBytes],sourceWidth*4,0);
        if(temporal) {
            const float threshold=.7f;
            float constants[12]={threshold,1.f/(1.f-threshold),.2f};
            context->UpdateSubresource(cb.p,0,0,constants,0,0);
            context->VSSetShader(brightVS.p,0,0);context->PSSetShader(brightPS.p,0,0);
            context->PSSetSamplers(0,1,&clamp.p);context->PSSetShaderResources(0,1,&views[0].p);
            context->OMSetBlendState(normal.p,0,0xffffffff);context->OMSetRenderTargets(1,&targets[1].p,0);
            context->Draw(3,0);context->OMSetRenderTargets(0,0,0);
            ID3D11ShaderResourceView* empty=0;context->PSSetShaderResources(0,1,&empty);
            if(record)capture(1);
            context->OMSetBlendState(0,0,0xffffffff);
            context->VSSetShader(vs.p,0,0);context->PSSetShader(ps.p,0,0);context->PSSetSamplers(0,1,&sampler.p);
        }
        for(unsigned axis=0;axis<2;++axis) {
            float constants[12]={};memcpy(constants,&input[0],32);
            constants[8+axis]=8.f/(axis?height:width);
            constants[10+axis]=.5f/(axis?height:width);
            context->UpdateSubresource(cb.p,0,0,constants,0,0);
            unsigned source=temporal?axis+1:axis,target=temporal?2-axis:axis+1;
            context->PSSetShaderResources(0,1,&views[source].p);
            context->OMSetRenderTargets(1,&targets[target].p,0);
            context->Draw(3,0);context->OMSetRenderTargets(0,0,0);
            ID3D11ShaderResourceView* empty=0;context->PSSetShaderResources(0,1,&empty);
            if(record)capture(target);
        }
    }
    bool ok=!ferror(output);fclose(output);context->ClearState();return ok?0:3;
}
int main(int argc,char** argv) {
    try{return run(argc,argv);}catch(const std::exception& e){fprintf(stderr,"%s\n",e.what());return 3;}
}
