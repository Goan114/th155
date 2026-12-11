// Execute the original mode entry with a controlled COM dependency, including
// rejected requests. No desktop mode, live game or original instructions change.
#include "retail_image.h"
#include "../src/native_window_mode.h"
#include <cstring>
#include <dxgi.h>
static_assert(_MSC_FULL_VER==190024210 && sizeof(void*)==4,"Original compiler required");
struct Swap {
    void** table;
    HRESULT status=S_OK;
    BOOL actual=FALSE;
    unsigned calls=0;
    BOOL requested=FALSE;
    bool null_output=true;
    HRESULT SetFullscreenState(BOOL value,IDXGIOutput* output){
        ++calls;requested=value;null_output=output==nullptr;
        if(SUCCEEDED(status))actual=value;
        return status;
    }
};
HRESULT WINAPI set_fullscreen(Swap* self,BOOL value,IDXGIOutput* output){return self->SetFullscreenState(value,output);}
int main(int argc,char** argv){
    if(argc!=2 || !map_retail(argv[1]))return 2;
    const unsigned char entry[]={0x55,0x8b,0xec,0x8a,0x4d,0x10,0x33,0xc0};
    if(std::memcmp(retail+0xe6e0,entry,sizeof entry))return 3;
    void* table[11]={};table[10]=set_fullscreen;
    Swap original,native;original.table=native.table=table;
    *reinterpret_cast<Swap**>(retail+0x4daea0)=&original;
    *reinterpret_cast<unsigned*>(retail+0x4dae7c)=1; // original cached Windowed=true
    typedef void(__cdecl* SetMode)(int,int,bool,bool,int);
    auto apply_original=reinterpret_cast<SetMode>(retail+0xe6e0);
    bool fullscreen=false,vsync=true;
    struct Request{bool fullscreen,vsync;HRESULT status;};
    const Request requests[]={
        {false,true,S_OK},{true,true,S_OK},{true,false,E_FAIL},
        {false,false,DXGI_ERROR_NOT_CURRENTLY_AVAILABLE},
        {false,true,S_OK},{true,false,E_FAIL},{true,true,S_OK},
        {false,false,S_OK},{true,false,S_OK},{false,true,E_FAIL}
    };
    unsigned rejected=0;
    for(const auto& request:requests){
        original.status=native.status=request.status;
        const unsigned before=original.calls;
        apply_original(0,0,request.fullscreen,request.vsync,0);
        th155::native_window_mode_apply(&native,fullscreen,vsync,request.fullscreen,request.vsync);
        if(original.calls!=native.calls || original.actual!=native.actual || original.requested!=native.requested ||
           !original.null_output || !native.null_output || fullscreen!=(*reinterpret_cast<unsigned*>(retail+0x4dae7c)!=1) ||
           vsync!=(retail[0x49af01]!=0) || vsync!=(retail[0x4dad2d]!=0))return 4;
        if(original.calls>before && FAILED(request.status))++rejected;
    }
    // Offscreen rendering has no swap chain; requested state still belongs to config.
    th155::native_window_mode_apply<Swap>(nullptr,fullscreen,vsync,true,false);
    if(!fullscreen || vsync)return 5;
    std::printf("{\"passed\":true,\"requests\":%u,\"setter_calls\":%u,\"rejected_setter_calls\":%u,\"cache_and_vsync_match\":true,\"offscreen_request_state\":true,\"original_entry\":\"0x40e6e0\",\"controlled_COM_dependency\":true,\"instruction_patches\":false,\"desktop_mode_changed\":false,\"game_startup\":false}\n",unsigned(sizeof requests/sizeof *requests),original.calls,rejected);
}
