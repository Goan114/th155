// Original WMI classifier with synthetic COM services, and the new classifier
// with the same providers. No actual COM initialization or PnP query occurs.
#include "retail_image.h"
#include <wbemidl.h>
#include <cwchar>
#include <cstdio>
#include <cstring>
struct Object{void** table;};
static Object locator,services,enumerator,row;
static unsigned mode=0,next_calls=0,uninitializes=0;static bool protocol=true;
static const wchar_t* identifier=L"USB\\VID_045E&PID_028E&IG_00";
static HRESULT WINAPI fixture_com_init(void*){return mode==4?RPC_E_CHANGED_MODE:S_OK;}
static void WINAPI uninit(){++uninitializes;}
static HRESULT WINAPI make(REFCLSID clsid,LPUNKNOWN,DWORD flags,REFIID iid,LPVOID* out){
    protocol=protocol && IsEqualGUID(clsid,__uuidof(WbemLocator)) && IsEqualGUID(iid,__uuidof(IWbemLocator)) && flags==CLSCTX_INPROC_SERVER;
    if(mode==5)return E_FAIL;*out=&locator;return S_OK;
}
static HRESULT WINAPI blanket(IUnknown*,DWORD authentication,DWORD authorization,OLECHAR*,DWORD level,DWORD impersonation,RPC_AUTH_IDENTITY_HANDLE,DWORD flags){
    protocol=protocol && authentication==RPC_C_AUTHN_WINNT && authorization==RPC_C_AUTHZ_NONE && level==RPC_C_AUTHN_LEVEL_CALL && impersonation==RPC_C_IMP_LEVEL_IMPERSONATE && !flags;
    return mode==6?E_FAIL:S_OK;
}
static ULONG WINAPI release(Object*){return 0;}
static HRESULT WINAPI wmi_connect(Object*,BSTR space,BSTR,BSTR,BSTR,LONG flags,BSTR,IWbemContext*,IWbemServices** out){
    protocol=protocol && !std::wcscmp(space,L"\\\\.\\root\\cimv2") && !flags;*out=reinterpret_cast<IWbemServices*>(&services);return S_OK;
}
static HRESULT WINAPI enumerate(Object*,BSTR type,LONG flags,IWbemContext*,IEnumWbemClassObject** out){
    protocol=protocol && !std::wcscmp(type,L"Win32_PNPEntity") && !flags;
    if(mode==7)return E_FAIL;*out=reinterpret_cast<IEnumWbemClassObject*>(&enumerator);return S_OK;
}
static HRESULT WINAPI next(Object*,LONG timeout,ULONG size,IWbemClassObject** rows,ULONG* count){
    protocol=protocol && timeout==10000 && size==20;
    if(mode==8){*count=0;return E_FAIL;}
    if(next_calls++){*count=0;return S_FALSE;}
    rows[0]=reinterpret_cast<IWbemClassObject*>(&row);*count=1;return S_OK;
}
static HRESULT WINAPI get(Object*,LPCWSTR key,LONG flags,VARIANT* out,CIMTYPE*,LONG*){
    protocol=protocol && !std::wcscmp(key,L"DeviceID") && !flags;VariantInit(out);
    if(mode==9)return E_FAIL;
    if(mode==10){out->vt=VT_I4;out->lVal=7;return S_OK;}
    out->vt=VT_BSTR;out->bstrVal=SysAllocString(identifier);return S_OK;
}
static const wchar_t* __cdecl search(const wchar_t* text,const wchar_t* token){return std::wcsstr(text,token);}
static int __cdecl scan(const wchar_t* text,const wchar_t* format,unsigned* out){return swscanf_s(text,format,out);}
#define CoInitialize fixture_com_init
#define CoUninitialize uninit
#define CoCreateInstance make
#define CoSetProxyBlanket blanket
#include "../src/native_xinput.h"
#undef CoInitialize
#undef CoUninitialize
#undef CoCreateInstance
#undef CoSetProxyBlanket
static void hook(unsigned at,void* target){auto p=retail+at-0x400000;p[0]=0xe9;*reinterpret_cast<int*>(p+1)=reinterpret_cast<unsigned char*>(target)-(p+5);}
static_assert(_MSC_FULL_VER==190024210 && sizeof(void*)==4,"Original compiler required");
int main(int argc,char** argv){
    if(argc!=2 || !map_retail(argv[1]))return 2;
    void* locator_table[4]={};locator_table[2]=release;locator_table[3]=wmi_connect;locator.table=locator_table;
    void* services_table[19]={};services_table[2]=release;services_table[18]=enumerate;services.table=services_table;
    void* enum_table[5]={};enum_table[2]=release;enum_table[4]=next;enumerator.table=enum_table;
    void* row_table[5]={};row_table[2]=release;row_table[4]=get;row.table=row_table;
    *reinterpret_cast<void**>(retail+0x388578)=reinterpret_cast<void*>(fixture_com_init);
    *reinterpret_cast<void**>(retail+0x388574)=reinterpret_cast<void*>(uninit);
    *reinterpret_cast<void**>(retail+0x388570)=reinterpret_cast<void*>(make);
    *reinterpret_cast<void**>(retail+0x38856c)=reinterpret_cast<void*>(blanket);
    *reinterpret_cast<void**>(retail+0x3883a8)=reinterpret_cast<void*>(SysFreeString);
    *reinterpret_cast<void**>(retail+0x3883ac)=reinterpret_cast<void*>(SysAllocString);
    // Host CRT text helpers only; classifier branch/COM logic is unchanged.
    hook(0x6fb173,reinterpret_cast<void*>(search));hook(0x43d410,reinterpret_cast<void*>(scan));
    auto original=reinterpret_cast<bool(__fastcall*)(const GUID*)>(retail+0x3c390);
    unsigned paired=0;
    for(mode=0;mode<11;++mode){
        identifier=mode==1?L"USB\\VID_045E&PID_028E":mode==2?L"USB\\VID_045E&PID_028F&IG_00":mode==3?L"ROOT\\IG_00":L"USB\\VID_045E&PID_028E&IG_00";
        GUID product={};product.Data1=mode==3?0:0x028e045e;
        next_calls=uninitializes=0;protocol=true;const bool expected=original(&product);const unsigned original_uninit=uninitializes;
        if(!protocol)return 3;
        next_calls=uninitializes=0;protocol=true;const bool actual=th155::native_is_xinput_product(product);
        const bool wanted=mode==0 || mode==3 || mode==4 || mode==6;
        if(!protocol || expected!=actual || actual!=wanted || original_uninit!=uninitializes){
            std::fprintf(stderr,"classification differs mode%u original%d native%d protocol%d uninit%u/%u\n",mode,int(expected),int(actual),int(protocol),original_uninit,uninitializes);return 4;
        }
        ++paired;
    }
    std::printf("{\"passed\":true,\"paired_cases\":%u,\"classification_results_equal\":true,\"COM_parameters_checked\":true,\"CoUninitialize_counts_equal\":true,\"real_WMI_or_input_access\":false,\"original_CRT_helper_instruction_hooks\":2,\"original_import_providers_replaced\":true,\"original_classifier_body_unchanged\":true,\"game_startup\":false}\n",paired);
}
