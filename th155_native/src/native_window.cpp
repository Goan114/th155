#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <direct.h>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <string>
#include <stdexcept>
#include <fstream>
#include "battle_runtime.h"
#include "native_audio.h"
#include "native_replay_input.h"
#include "native_renderer.h"
#include "native_input.h"
#include "native_text_input.h"
#include "native_screenshot.h"
#include "native_window_messages.h"
#include "native_window_cursor.h"

namespace {
struct BattleSession {~BattleSession(){stop_battle();}};
struct InputFile {FILE* file=nullptr;~InputFile(){if(file)std::fclose(file);}};
th155::NativeWindowCursor<> windowCursor;
th155::NativeRenderer* windowRenderer=nullptr;
struct WindowRendererBinding {
    explicit WindowRendererBinding(th155::NativeRenderer& value){windowRenderer=&value;}
    ~WindowRendererBinding(){windowRenderer=nullptr;}
};
#ifdef TH155_INPUT_VIEWER
bool viewerPaused=false,viewerStep=false;
#endif
LRESULT CALLBACK window_proc(HWND window,UINT message,WPARAM wParam,LPARAM lParam) {
#ifdef TH155_INPUT_VIEWER
    if(message==WM_KEYDOWN && (wParam==VK_F8 || wParam==VK_F9)){
        if(!(lParam&(1L<<30))){if(wParam==VK_F8)viewerPaused=!viewerPaused;else{viewerPaused=true;viewerStep=true;}}
        return 0;
    }
#endif
    LRESULT textResult=0;
    if(NativeTextInputVM::handle_message(window,message,wParam,lParam,&textResult))return textResult;
    if(th155::native_window_message_suppressed(message,wParam))return 0;
    if(windowCursor.handle(window,message,wParam,lParam,[](){return windowRenderer && windowRenderer->is_fullscreen();}))return 0;
    if(message==WM_CLOSE){DestroyWindow(window);return 0;}
    if(message==WM_DESTROY){NativeTextInputVM::terminate();PostQuitMessage(0);return 0;}
    return DefWindowProcW(window,message,wParam,lParam);
}
std::string absolute(const char* path) {
    char buffer[MAX_PATH];if(!_fullpath(buffer,path,MAX_PATH))throw std::runtime_error("Invalid native path");
    return buffer;
}
int run(int argc,char** argv) {
    if(argc<2) {
        std::fprintf(stderr,"Usage: native-window.exe ASSET_DIRECTORY [--warp] [--offscreen] [--inputs FILE | --physical-inputs FILE | --render-packet FILE] [--capture RGBA] [--frames N] [--settle N]\n");
        return 2;
    }
    std::vector<std::pair<unsigned,std::string>> readbacks;
    bool probeStatus=false;
    bool warp=false,offscreen=false,replay=false;unsigned frameLimit=0,settle=0,renderEvery=1,renderStart=0,renderEnd=0;std::string inputs,physicalInputs,capture,packetFile,renderPacket,historyFile,stageCapture,backgroundCapture,bloomCapture,constantsCapture;
#ifdef TH155_INPUT_VIEWER
    unsigned fastForward=0;bool holdOpen=false,viewerShown=false;
#endif
    for(int i=2;i<argc;++i) {
        if(!std::strcmp(argv[i],"--warp"))warp=true;
        else if(!std::strcmp(argv[i],"--replay"))replay=true;
        else if(!std::strcmp(argv[i],"--offscreen"))offscreen=true;
#ifdef TH155_INPUT_VIEWER
        else if(!std::strcmp(argv[i],"--fast-forward") && i+1<argc){char* end;unsigned long n=std::strtoul(argv[++i],&end,10);if(!*argv[i]||*end||!n||n>1000000)throw std::runtime_error("Invalid viewer fast-forward count");fastForward=unsigned(n);}
        else if(!std::strcmp(argv[i],"--hold-open"))holdOpen=true;
#endif
        else if(!std::strcmp(argv[i],"--inputs") && i+1<argc)inputs=absolute(argv[++i]);
        else if(!std::strcmp(argv[i],"--physical-inputs") && i+1<argc)physicalInputs=absolute(argv[++i]);
        else if(!std::strcmp(argv[i],"--render-range") && i+2<argc){renderStart=unsigned(std::stoul(argv[++i]));renderEnd=unsigned(std::stoul(argv[++i]));}
        else if(!std::strcmp(argv[i],"--render-every") && i+1<argc){
            char* end;unsigned long value=std::strtoul(argv[++i],&end,10);
            if(*end || !value || value>1000000)throw std::runtime_error("Invalid render sampling interval");
            renderEvery=unsigned(value);
        }
        else if(!std::strcmp(argv[i],"--probe-status"))probeStatus=true;
        else if(!std::strcmp(argv[i],"--capture-step") && i+2<argc){
            char* end;unsigned long step=std::strtoul(argv[++i],&end,10);
            if(*end || !step || step>1000000 || readbacks.size()>=20 ||
               (!readbacks.empty() && step<=readbacks.back().first))
                throw std::runtime_error("Expected up to 20 increasing capture steps");
            readbacks.emplace_back(unsigned(step),absolute(argv[++i]));
        }
        else if(!std::strcmp(argv[i],"--capture") && i+1<argc)capture=absolute(argv[++i]);
        else if(!std::strcmp(argv[i],"--render-packet") && i+1<argc)packetFile=absolute(argv[++i]);
        else if(!std::strcmp(argv[i],"--render-history") && i+1<argc)historyFile=absolute(argv[++i]);
        else if(!std::strcmp(argv[i],"--capture-stage") && i+1<argc)stageCapture=absolute(argv[++i]);
        else if(!std::strcmp(argv[i],"--capture-background") && i+1<argc)backgroundCapture=absolute(argv[++i]);
        else if(!std::strcmp(argv[i],"--capture-bloom") && i+1<argc)bloomCapture=absolute(argv[++i]);
        else if(!std::strcmp(argv[i],"--capture-constants") && i+1<argc)constantsCapture=absolute(argv[++i]);
        else if((!std::strcmp(argv[i],"--frames") || !std::strcmp(argv[i],"--settle")) && i+1<argc) {
            bool isSettle=!std::strcmp(argv[i],"--settle");char* end;unsigned long count=std::strtoul(argv[++i],&end,10);
            if(!*argv[i] || *end || count>1000000)throw std::runtime_error("Invalid frame count");
            if(isSettle)settle=unsigned(count);else frameLimit=unsigned(count);
        } else throw std::runtime_error("Unknown native window option");
    }
    if(!packetFile.empty()) {
        if(!offscreen || !inputs.empty() || !physicalInputs.empty())throw std::runtime_error("Render packet mode requires --offscreen without input traces");
        FILE* file=std::fopen(packetFile.c_str(),"rb");if(!file)throw std::runtime_error("Cannot open diagnostic render packet");
        std::fseek(file,0,SEEK_END);long length=std::ftell(file);std::rewind(file);
        if(length<=0){std::fclose(file);throw std::runtime_error("Empty diagnostic render packet");}
        renderPacket.resize(size_t(length));bool ok=std::fread(&renderPacket[0],1,renderPacket.size(),file)==renderPacket.size();
        std::fclose(file);if(!ok)throw std::runtime_error("Diagnostic render packet read failed");
    }
    if(!historyFile.empty() && packetFile.empty())throw std::runtime_error("Render history requires render packet mode");
    if(replay && (inputs.empty() || !packetFile.empty()))throw std::runtime_error("Replay battle mode requires --inputs without --render-packet");
    if(!readbacks.empty() && (!offscreen || physicalInputs.empty()))throw std::runtime_error("Capture steps require offscreen physical inputs");
    if(probeStatus && readbacks.empty())throw std::runtime_error("Status probe requires capture steps");
    size_t nextReadback=0;
    if(renderEvery!=1 && (!offscreen || physicalInputs.empty()))throw std::runtime_error("Render sampling requires offscreen physical inputs");
    if(renderStart && (!offscreen || physicalInputs.empty() || renderEnd<renderStart))throw std::runtime_error("Invalid dense render range");
    if(!inputs.empty() && !physicalInputs.empty())throw std::runtime_error("Choose either masks or physical input trace");
#ifdef TH155_INPUT_VIEWER
    if((fastForward||holdOpen) && (offscreen||physicalInputs.empty()))throw std::runtime_error("Viewer controls require visible physical-input playback");
    if(fastForward && frameLimit && fastForward>frameLimit)throw std::runtime_error("Fast-forward exceeds viewer frame limit");
#endif
    InputFile input,physical;unsigned physicalHeader[4]={};th155::NativeRawInput physicalState;
    if(!physicalInputs.empty()){
        physical.file=std::fopen(physicalInputs.c_str(),"rb");
        if(!physical.file || std::fread(physicalHeader,1,16,physical.file)!=16 || std::memcmp(physicalHeader,"TH155INP",8) || physicalHeader[3]>32)throw std::runtime_error("Invalid physical input trace");
        physicalState.active=true;physicalState.pads.resize(physicalHeader[3]);
    }
    if(!inputs.empty()) {
        input.file=std::fopen(inputs.c_str(),"r");if(!input.file)throw std::runtime_error("Cannot open native input masks");
    }
    if(offscreen && !input.file && !physical.file && !frameLimit)frameLimit=1;
    if(_chdir(argv[1]))throw std::runtime_error("Cannot select native asset directory");
    if(renderPacket.empty() && !th155::NativeBootDirectories::prepare()){
        MessageBoxA(nullptr,th155::NativeBootDirectories::error_message(),"",MB_OK);
        return 0;
    }
    th155::NativeScreenshot screenshots;
    SetProcessDPIAware();HWND window=nullptr;
    if(!offscreen) {
        WNDCLASSW wc={};wc.lpfnWndProc=window_proc;wc.hInstance=GetModuleHandleW(nullptr);
        wc.lpszClassName=L"TH155NativeRebuild";wc.hCursor=LoadCursor(nullptr,IDC_ARROW);
        if(!RegisterClassW(&wc))throw std::runtime_error("Cannot register native window");
        const DWORD style=WS_OVERLAPPED|WS_CAPTION|WS_SYSMENU|WS_MINIMIZEBOX;RECT rect={0,0,1280,720};
        AdjustWindowRect(&rect,style,FALSE);
        window=CreateWindowW(wc.lpszClassName,L"TH155 C++ - Development",style,CW_USEDEFAULT,CW_USEDEFAULT,
            rect.right-rect.left,rect.bottom-rect.top,nullptr,nullptr,wc.hInstance,nullptr);
        if(!window)throw std::runtime_error("Cannot create native window");
    }
    th155::NativeRenderer renderer(window,warp,".");
    WindowRendererBinding rendererBinding(renderer);
    auto captureLayers=[&](){
        if(!stageCapture.empty())renderer.capture_layer("stage",stageCapture.c_str());
        if(!backgroundCapture.empty())renderer.capture_layer("background",backgroundCapture.c_str());
        if(!bloomCapture.empty())renderer.capture_layer("bloom",bloomCapture.c_str());
        if(!constantsCapture.empty())renderer.capture_layer("constants",constantsCapture.c_str());
    };
    if(!renderPacket.empty()) {
        unsigned primed=0,historyMissing=0;
        if(!historyFile.empty()) {
            std::ifstream history(historyFile);if(!history)throw std::runtime_error("Cannot open render history");
            std::string packet;
            while(std::getline(history,packet)){renderer.update(packet.c_str());renderer.draw();++primed;if(renderer.missing_visuals())++historyMissing;}
            if(!history.eof())throw std::runtime_error("Render history read failed");
        }
        renderer.update(renderPacket.c_str());for(unsigned i=0;i<=settle;++i)renderer.draw();
        if(!capture.empty())renderer.capture(capture.c_str());
        captureLayers();
        const auto stats=renderer.effect_stats();const auto fonts=renderer.font_stats();
        std::printf("{\"render_packet\":true,\"updates\":0,\"history_frames\":%u,\"rendered_frames\":%u,\"logic_tick\":%d,\"last_missing_visual_channels\":%u,"
            "\"frames_with_missing_visuals\":%u,\"last_effect_draw_calls\":%u,\"last_effect_vertices\":%u,\"last_circle_meshes\":%u,\"last_font_draw_calls\":%u,\"last_font_vertices\":%u,\"last_ui_sprite_draw_calls\":%u,\"stage_mesh_draw_calls\":%u,\"animated_stage_mesh_draw_calls\":%u}\n",primed,primed+settle+1,std::atoi(renderPacket.c_str()),renderer.missing_visuals(),historyMissing,stats.draw_calls,stats.vertices,stats.circle_meshes,fonts.draw_calls,fonts.vertices,fonts.sprite_draw_calls,renderer.stage_stats().mesh_draw_calls,renderer.stage_stats().animated_mesh_draw_calls);
        return 0;
    }
    BattleSession session;
    NativeTextInputVM::set_window(window);
#ifdef TH155_INPUT_VIEWER
    // Keep the normal event consumer, without a real-time sound device during fast-forward.
    th155::NativeAudio audio(nullptr);th155::AudioEvents audioEvents;
#else
    th155::NativeAudio audio(window);th155::AudioEvents audioEvents;
#endif
    ReplayInputHeader header;
    if(replay && !header.read(input.file))throw std::runtime_error("Invalid replay input header");
    if(!(replay?start_replay_battle(header.seed_ptr()):start_battle()))throw std::runtime_error("Native battle initialization failed");
    std::unique_ptr<th155::NativeInput> hardware;
    if(window && !input.file && !physical.file)hardware.reset(new th155::NativeInput(window));
    take_battle_audio(&audioEvents);audio.process(audioEvents);
    if(window){
#ifdef TH155_INPUT_VIEWER
        if(!fastForward){ShowWindow(window,SW_SHOW);viewerShown=true;}
#else
        ShowWindow(window,SW_SHOW);
#endif
    }
    LARGE_INTEGER frequency,now;QueryPerformanceFrequency(&frequency);QueryPerformanceCounter(&now);
    double deadline=double(now.QuadPart),period=double(frequency.QuadPart)/60;
    LONGLONG fpsStart=now.QuadPart;unsigned fpsFrames=0;int displayFPS=60;
    unsigned updates=0,rendered=0,missing=0,menuFrames=0;bool running=true;int tick=0,firstMissing=0;
    unsigned modeChanges=0;int modeFullscreen=0,modeVsync=1;
    auto applyWindowMode=[&](){if(read_battle_window_mode(&modeFullscreen,&modeVsync)) {
        renderer.set_window_mode(modeFullscreen!=0,modeVsync!=0);++modeChanges;
    }};
    applyWindowMode();
    th155::NativeEffectStats totalEffects;unsigned totalPatMultiply=0,totalPatMask=0,totalPointTriangles=0,compositeLayers=0,dynamicSprites=0,stageMeshes=0,dynamicStageMaterials=0,animatedStageMeshes=0;
    auto account=[&](){totalPatMultiply+=renderer.pat_multiply_count();totalPatMask+=renderer.pat_mask_count();totalPointTriangles+=renderer.point_triangle_count();const auto s=renderer.stage_stats();stageMeshes+=s.mesh_draw_calls;dynamicStageMaterials+=s.dynamic_material_draw_calls;animatedStageMeshes+=s.animated_mesh_draw_calls;compositeLayers+=renderer.actor_stats().composite_layers;dynamicSprites+=renderer.font_stats().dynamic_sprite_draw_calls;const auto e=renderer.effect_stats();totalEffects.draw_calls+=e.draw_calls;totalEffects.vertices+=e.vertices;
        totalEffects.point_quads+=e.point_quads;totalEffects.trail_layers+=e.trail_layers;totalEffects.ring_meshes+=e.ring_meshes;totalEffects.spark_vertices+=e.spark_vertices;totalEffects.circle_meshes+=e.circle_meshes;totalEffects.spiral_meshes+=e.spiral_meshes;};
    while(running && (!frameLimit || updates<frameLimit)) {
        MSG message;while(PeekMessageW(&message,nullptr,0,0,PM_REMOVE)) {
            if(message.message==WM_QUIT){running=false;break;}
            TranslateMessage(&message);DispatchMessageW(&message);
        }
        if(!running)break;
#ifdef TH155_INPUT_VIEWER
        const bool warming=fastForward && updates<fastForward;
        if(viewerShown && viewerPaused && !viewerStep){QueryPerformanceCounter(&now);deadline=double(now.QuadPart);Sleep(10);continue;}
        viewerStep=false;
#endif
        if(!offscreen) {
#ifdef TH155_INPUT_VIEWER
            if(!warming){
#endif
            QueryPerformanceCounter(&now);
            if(double(now.QuadPart)<deadline || IsIconic(window)){Sleep(1);if(IsIconic(window))deadline=double(now.QuadPart);continue;}
            if(double(now.QuadPart)-deadline>period*5)deadline=double(now.QuadPart);
            deadline+=period;
#ifdef TH155_INPUT_VIEWER
            }
#endif
        }
        int left=0,right=0,fps=displayFPS;
        if(physical.file){
            if(updates==physicalHeader[2]){if(std::fgetc(physical.file)!=EOF)throw std::runtime_error("Trailing physical input trace data");break;}
            if(std::fread(physicalState.keys,1,256,physical.file)!=256 || std::fread(physicalState.pads.data(),sizeof(th155::NativePadState),physicalState.pads.size(),physical.file)!=physicalState.pads.size())throw std::runtime_error("Truncated physical input trace");
            set_battle_input(&physicalState);left=read_battle_binding_mask(0,-2);right=read_battle_binding_mask(1,-2);
        }else if(input.file) {
            char line[128],extra;
            if(!std::fgets(line,sizeof line,input.file)) {
                if(std::ferror(input.file))throw std::runtime_error("Native input read failed");break;
            }
            if(std::sscanf(line,"%d %d %d %c",&left,&right,&fps,&extra)!=3 || left<0 || right<0 || left>2047 || right>2047 || fps<0 || fps>99)
                throw std::runtime_error("Invalid native input masks");
        } else if(hardware){set_battle_input(&hardware->poll());left=read_battle_binding_mask(0,-2);right=read_battle_binding_mask(1,-2);}
        const char* packet=advance_battle(left,right,fps);
        if(!packet)throw std::runtime_error("Native battle script stopped");
        take_battle_audio(&audioEvents);audio.process(audioEvents);
        applyWindowMode();
        const char* framePacket=!std::strncmp(packet,"NEW|",4)?packet+4:packet;
        if(!std::strncmp(framePacket,"MENU|",5))++menuFrames;else tick=std::atoi(framePacket);
        if(read_battle_ended()){++updates;break;}
#ifdef TH155_INPUT_VIEWER
        // Every warm-up input still advances the production VM and audio/event path.
        if(fastForward && updates+1<fastForward){++updates;continue;}
#endif
        // Diagnostic sampling changes draw frequency only;every physical input
        // still runs the normal production update and audio/event path.
        const bool dense=renderStart && updates+1>=renderStart && updates+1<=renderEnd;
        bool snapshot=physical.file && screenshots.press((physicalState.keys[0xb7]&128)!=0);
        const bool readback=nextReadback<readbacks.size() && updates+1==readbacks[nextReadback].first;
        if(renderEvery!=1 && !readback && !dense && !snapshot && (updates+1)%renderEvery && updates+1!=frameLimit && updates+1!=physicalHeader[2]){++updates;continue;}
        renderer.update(packet);th155::NativeActorFrame actors;read_battle_actor_draws(&actors);renderer.set_actor_frame(std::move(actors));renderer.draw();renderer.present();
        if(readback){
            const char* path=readbacks[nextReadback++].second.c_str();
            renderer.capture(path);
            if(probeStatus)renderer.capture_layer("status",path);
        }
        if(!physical.file && window)snapshot=screenshots.press((GetAsyncKeyState(VK_SNAPSHOT)&0x8000)!=0);
        if(snapshot){
            std::string name;const auto result=th155::NativeScreenshot::next_path(name);
            if(result==th155::SnapshotPath::ready)renderer.capture_png(name.c_str());
            else MessageBoxA(nullptr,result==th155::SnapshotPath::no_directory?th155::NativeScreenshot::no_directory_message():th155::NativeScreenshot::full_message(),th155::NativeScreenshot::title(),MB_ICONERROR);
        }
        account();
        if(renderer.missing_visuals()){++missing;if(!firstMissing)firstMissing=tick;}++updates;++rendered;
#ifdef TH155_INPUT_VIEWER
        if(!viewerShown){ShowWindow(window,SW_SHOW);SetForegroundWindow(window);viewerShown=true;viewerPaused=true;QueryPerformanceCounter(&now);deadline=double(now.QuadPart);}
        if(window){wchar_t title[160];swprintf_s(title,L"TH155 C++ Viewer | input %u | F8 pause/resume | F9 step%s",updates,viewerPaused?L" | PAUSED":L"");SetWindowTextW(window,title);}
#else
        if(!offscreen) {
            ++fpsFrames;QueryPerformanceCounter(&now);
            if(now.QuadPart-fpsStart>=frequency.QuadPart) {
                const int measured=int(double(fpsFrames)*frequency.QuadPart/(now.QuadPart-fpsStart)+.5);
                displayFPS=measured>99?99:measured;fpsStart=now.QuadPart;fpsFrames=0;
            }
        }
#endif
    }
    for(unsigned i=0;i<settle && updates;++i){th155::NativeActorFrame actors;read_battle_actor_draws(&actors);renderer.set_actor_frame(std::move(actors));renderer.draw();renderer.present();account();++rendered;}
    if(nextReadback!=readbacks.size())throw std::runtime_error("Playback ended before requested capture step");
    if(!capture.empty() && updates)renderer.capture(capture.c_str());
    if(updates)captureLayers();
#ifdef TH155_INPUT_VIEWER
    if(holdOpen && running && window && IsWindow(window)){
        SetWindowTextW(window,L"TH155 C++ Viewer | End of playback - close window to finish");
        MSG message;while(GetMessageW(&message,nullptr,0,0)>0){TranslateMessage(&message);DispatchMessageW(&message);}
    }
#endif
    const int observedFullscreen=window && IsWindow(window)?renderer.observe_fullscreen():-1;
    if(window && IsWindow(window))DestroyWindow(window);
    const auto effects=renderer.effect_stats();const auto fonts=renderer.font_stats();const auto audioStats=audio.stats();
    std::printf("{\"audio\":{\"players\":%u,\"pcm_bytes\":%u,\"requests\":%u,\"starts\":%u,\"seeks\":%u,\"volume_updates\":%u,\"device_active\":%s},"
        "\"window_mode_requests\":%u,\"fullscreen_requested\":%d,\"vsync\":%d,\"fullscreen_observed\":%d,\"display_mode_applied\":%s,\"battle_ended\":%s,\"updates\":%u,\"rendered_frames\":%u,\"menu_frames\":%u,\"logic_tick\":%d,\"frames_with_missing_visuals\":%u,\"last_missing_visual_channels\":%u,"
        "\"first_missing_tick\":%d,\"last_effect_draw_calls\":%u,\"last_effect_vertices\":%u,\"last_point_quads\":%u,\"last_point_triangles\":%u,"
        "\"last_trail_layers\":%u,\"last_ring_meshes\":%u,\"last_spark_vertices\":%u,\"last_circle_meshes\":%u,\"last_font_draw_calls\":%u,\"last_font_vertices\":%u,\"last_ui_sprite_draw_calls\":%u,\"composite_layers\":%u,"
        "\"stage_mesh_draw_calls\":%u,\"dynamic_stage_material_draw_calls\":%u,\"animated_stage_mesh_draw_calls\":%u,\"dynamic_sprite_draw_calls\":%u,\"effect_totals\":{\"draw_calls\":%u,\"vertices\":%u,\"point_quads\":%u,\"point_triangles\":%u,\"pat_multiply_draws\":%u,\"pat_mask_draws\":%u,\"trail_layers\":%u,\"ring_meshes\":%u,\"spark_vertices\":%u,\"circle_meshes\":%u,\"spiral_meshes\":%u}}\n",
        audioStats.players,audioStats.pcm_bytes,audioStats.requests,audioStats.starts,audioStats.seeks,audioStats.volume_updates,audioStats.device?"true":"false",
        modeChanges,modeFullscreen,modeVsync,observedFullscreen,observedFullscreen>=0 && observedFullscreen==modeFullscreen?"true":"false",read_battle_ended()?"true":"false",updates,rendered,menuFrames,tick,missing,renderer.missing_visuals(),firstMissing,effects.draw_calls,effects.vertices,
        effects.point_quads,renderer.point_triangle_count(),effects.trail_layers,effects.ring_meshes,effects.spark_vertices,effects.circle_meshes,fonts.draw_calls,fonts.vertices,fonts.sprite_draw_calls,compositeLayers,stageMeshes,dynamicStageMaterials,animatedStageMeshes,dynamicSprites,totalEffects.draw_calls,totalEffects.vertices,
        totalEffects.point_quads,totalPointTriangles,totalPatMultiply,totalPatMask,totalEffects.trail_layers,totalEffects.ring_meshes,totalEffects.spark_vertices,totalEffects.circle_meshes,totalEffects.spiral_meshes);
    return updates?0:3;
}
}
int main(int argc,char** argv) {
    try{return run(argc,argv);}catch(const std::exception& error){std::fprintf(stderr,"%s\n",error.what());return 3;}
}
