#ifndef TH155_NATIVE_RENDERER_H
#define TH155_NATIVE_RENDERER_H
#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <memory>
#include <string>
#include "native_actor_draw.h"

namespace th155 {
class NativeActorImages;
struct ActorPatternTake;
struct NativeEffectStats {
    unsigned draw_calls=0,vertices=0,point_quads=0,trail_layers=0,ring_meshes=0,spark_vertices=0,circle_meshes=0,shine_meshes=0,cartesian_ring_meshes=0,embedded_spark_meshes=0,world_ring_meshes=0,spiral_meshes=0;
};
struct NativeFontStats {unsigned draw_calls=0,vertices=0,sprite_draw_calls=0,dynamic_sprite_draw_calls=0;};
struct NativeActorRenderStats {unsigned connections=0,actors=0,layers=0,composite_layers=0;};
struct NativeStageStats {unsigned mesh_draw_calls=0,dynamic_material_draw_calls=0,animated_mesh_draw_calls=0;};
// Offscreen rendering and the interactive window use the same device path.
class NativeRenderer {
public:
    NativeRenderer(HWND window,bool warp,const char* assets);
    ~NativeRenderer();
    void update(const char* packet);
    void draw();
    void set_actor_frame(NativeActorFrame frame);
    unsigned draw_actor(NativeActorImages& images,const ActorPatternTake& take,unsigned key,
                        const float* world,const float* projection,const float* color);
    void reset();
    void capture(const char* path);
    void capture_png(const char* path);
    void capture_layer(const char* layer,const char* path);
    void present();
    void set_window_mode(bool fullscreen,bool vsync);
    bool is_fullscreen() const;
    int observe_fullscreen() const; // -1 unavailable, 0 windowed, 1 fullscreen
    unsigned missing_visuals() const;
    NativeEffectStats effect_stats() const;
    unsigned point_triangle_count() const;
    unsigned pat_multiply_count() const;
    unsigned pat_mask_count() const;
    NativeFontStats font_stats() const;
    NativeActorRenderStats actor_stats() const;
    NativeStageStats stage_stats() const;
private:
    struct Impl;
    std::unique_ptr<Impl> impl;
};
}
#endif
