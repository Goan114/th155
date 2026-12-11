// Reuse the controlled SDK adapter; no real devices, WMI or focus queries.
#define main axis_fixture_main
#include "native_pad_axis_init.cpp"
#undef main
static void jump(unsigned address,void* function){auto p=retail+address-0x400000;p[0]=0xe9;*reinterpret_cast<int*>(p+1)=int(static_cast<unsigned char*>(function)-(p+5));}
static void __fastcall capability_storage(void*,void*,const unsigned*){}
int main(int argc,char** argv){
    if(argc!=2 || !map_retail(argv[1]))return 2;
    // Execute original CreateDevice -> format -> cooperation -> caps -> axes.
    // Skip its later vector/string/XInput persistence by returning via its own
    // epilogue. The prefix and original per-axis callback remain unchanged.
    jump(0x43c0a9,retail+0x3c2f6);
    jump(0x43c8c0,reinterpret_cast<void*>(capability_storage));
    void* table[32]={};table[2]=release;table[3]=caps;table[4]=objects;table[6]=property;
    table[7]=table[8]=table[25]=simple;table[9]=read;table[11]=data;table[13]=cooperate;key.table=native.table=table;
    void* api_table[11]={};api_table[2]=release;api_table[3]=create;api_table[4]=enumerate;api.table=api_table;
    *reinterpret_cast<void**>(retail+0x4daeec)=&api;
    *reinterpret_cast<HWND*>(retail+0x4dad30)=reinterpret_cast<HWND>(0x10001);
    auto original=reinterpret_cast<BOOL(WINAPI*)(const DIDEVICEINSTANCEW*,void*)>(retail+0x3bfe0);
    unsigned equal=0;
    std::printf("{\"cases\":[");
    for(mode=3;mode<=6;++mode){
        Device expected;expected.table=table;target=&expected;enumeration_count=2;create_attempts=0;
        enumerate(&api,0,original,nullptr,0);const unsigned original_attempts=create_attempts;
        target=&native;native.initialization.clear();native.requests.clear();create_attempts=0;
        th155::NativeInput input(reinterpret_cast<HWND>(0x10001));const unsigned native_attempts=create_attempts;
        const auto pads=input.poll().pads.size();
        const bool same=original_attempts==native_attempts && expected.initialization==native.initialization && expected.requests.size()==native.requests.size() &&
            (expected.requests.empty() || !std::memcmp(expected.requests.data(),native.requests.data(),expected.requests.size()*sizeof(DIPROPRANGE))) && pads==(mode==6?0:2);
        if(same)++equal;
        std::printf("%s{\"mode\":%u,\"passed\":%s,\"original_creates\":%u,\"native_creates\":%u,\"native_pads\":%u,\"original_requests\":[",mode==3?"":",",mode,same?"true":"false",original_attempts,native_attempts,unsigned(pads));
        for(unsigned i=0;i<expected.initialization.size();++i)std::printf("%s%u",i?",":"",expected.initialization[i]);
        std::printf("],\"native_requests\":[");for(unsigned i=0;i<native.initialization.size();++i)std::printf("%s%u",i?",":"",native.initialization[i]);std::printf("]}");
    }
    std::printf("],\"passed\":%s,\"equal_cases\":%u,\"total_cases\":4,\"SDK_request_order_and_values_compared\":true,\"no_real_devices\":true,\"original_post_axis_return_patch\":true,\"original_capability_storage_adapter\":true,\"original_full_persistence_executed\":false}\n",equal==4?"true":"false",equal);
    return equal==4?0:3;
}
