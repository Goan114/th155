// Native PAT6 roots. Emission and particle updates are separate frame phases.
#ifndef TH155_NATIVE_EMBEDDED_WORLD_H
#define TH155_NATIVE_EMBEDDED_WORLD_H
#include "native_actor_pattern.h"
#include "native_actor_timeline.h"
#include "native_embedded_effect.h"
#include "native_embedded_context.h"
#include "native_effect_geometry.h"
#include "effect_emission.h"
#include "effect_ring.h"
#include "effect_orb.h"
#include "effect_shine.h"
#include "effect_spark.h"
#include "effect_spiral.h"
#include "native_embedded_materials.h"
#include "native_embedded_ring_geometry.h"
#ifdef TH155_TEST_EFFECT_SCHEDULE
#define TH155_EMBEDDED_OPERATION(group,expression) EffectSchedule::mixed_embedded_operation(this,e->clock.index,group,[&](){return expression;})
#else
#define TH155_EMBEDDED_OPERATION(group,expression) expression
#endif
namespace th155 {
struct NativeEmbeddedResource {
    unsigned atlas;
    float scale;
    std::vector<std::string> textures;
    struct Descriptor{unsigned index;std::vector<unsigned char> bytes;};
    std::vector<Descriptor> descriptors;
    explicit NativeEmbeddedResource(const std::string& name,const NativeEmbeddedMaterials* materials=nullptr){
        static const std::pair<const char*,unsigned> banks[]={{"kanzen_hyouiB.eft",9},{"hyoui_aura.eft",10},{"round_ko.eft",22},{"round_1_long.eft",24},{"round_2_long.eft",25},{"round_3_long.eft",26},{"round_4_long.eft",27},{"round_5_long.eft",28},{"round_fight.eft",29},{"kanzen_hyoui.eft",30},{"round_timeup.eft",31},{"round_draw.eft",32}};
        const auto bank=std::find_if(std::begin(banks),std::end(banks),[&](const std::pair<const char*,unsigned>& b){return name==b.first;});
        const bool dynamic=materials && materials->banks.count(name);
        if(dynamic)atlas=materials->banks.at(name);
        else {if(bank==std::end(banks))throw std::runtime_error("PAT6 EFT material bank is not implemented: "+name);atlas=bank->second;}
        auto data=actor_file(name.c_str());if(data.size()<36 || std::memcmp(data.data(),"eft$",4))throw std::runtime_error("invalid PAT6 EFT header");
        scale=EffectPoint::real(data.data()+20);size_t offset=36;
        for(unsigned i=0;i<data[4];++i){
            if(offset+4>data.size())throw std::runtime_error("truncated PAT6 EFT descriptor");
            const auto p=data.data()+offset;const auto size=EffectPoint::word(p);if((size!=284 && size!=288 && size!=320 && size!=332 && size!=388 && size!=472) || size>data.size()-offset)throw std::runtime_error("invalid PAT6 EFT descriptor size: "+name+"/"+std::to_string(i)+"/"+std::to_string(size));offset+=size;
            if(p[4]&1)continue;
            const bool cartesian=p[2]==3 && EffectRing::cartesianMeshSupported(p);
            const bool attachedTextured=p[2]==3 && !data[5] &&
                (EffectPoint::dword(p+0xdc)==2 || EffectPoint::dword(p+0xdc)==3) && EffectRing::texturedMeshSupported(p);
            const bool spiral=p[2]==5 && EffectSpiral::supported(p) && scale==1.f &&
                !EffectPoint::dword(p+0x3c) && !EffectPoint::dword(p+0x70) &&
                (!EffectPoint::dword(p+8) || EffectSpiral::texturedSupported(p));
            const bool point=p[2]==1 && (EffectPoint::supported(p) ||
                (size==472 && materials && materials->verified_point(atlas,i,data.data(),p)));
            const bool qualifiedOrb=p[2]==4 && size==288 && materials && materials->verified_orb(atlas,i,data.data(),p);
            const bool qualifiedRing=p[2]==3 && size==388 && materials && materials->verified_ring(atlas,i,data.data(),p);
            const bool spark=p[2]==7 && EffectSpark::supported(p) &&
                !EffectPoint::dword(p+0x3c) && !EffectPoint::dword(p+0x70) &&
                (!EffectPoint::dword(p+8) || EffectSpark::texturedSupported(p));
            const bool supported=p[2]==1?point:p[2]==2?EffectShine::supported(p):p[2]==4?(!data[5] && (EffectOrb::supported(p) || qualifiedOrb)):p[2]==5?spiral:p[2]==7?spark:p[2]==3 && (cartesian || attachedTextured || EffectRing::dashMeshSupported(p) || EffectRing::ellipseMeshSupported(p) || EffectRing::worldMeshSupported(p) || EffectRing::worldVolumeMeshSupported(p) || EffectRing::untexturedMeshSupported(p) || EffectRing::chargeMeshSupported(p) || EffectRing::multiplicativeBillboardSupported(p));
            const bool shortBillboard=p[2]==3 && !data[5] && EffectRing::billboard32MeshSupported(p);
            const bool maskedWorld=p[2]==3 && !data[5] && EffectRing::maskedWorldMeshSupported(p);
            if((p[4] && !(p[2]==1 && p[4]==2) && !(cartesian && p[4]==32)) || (!supported && !shortBillboard && !maskedWorld && !qualifiedRing) || ((p[2]==2 || spiral || p[2]==7 || cartesian) && data[5]))throw std::runtime_error("PAT6 EFT emitter family is not implemented: "+name+"/"+std::to_string(i));
            if(dynamic){
                bool found=false;
                if(p[2]==1)for(const auto& material:materials->points)if(material.atlas==atlas && material.emitter==i){found=true;break;}
                if(p[2]==2 || p[2]==3 || p[2]==4 || p[2]==5 || p[2]==7)for(const auto& material:materials->meshes)if(material.atlas==atlas && material.emitter==i){found=true;break;}
                if(!found)throw std::runtime_error("PAT6 EFT material layout is not implemented: "+name+"/"+std::to_string(i));
            }
            descriptors.push_back({i,std::vector<unsigned char>(p,p+size)});
        }
        if(offset==data.size())throw std::runtime_error("missing PAT6 EFT texture table");
        const unsigned texture_count=data[offset++];std::vector<std::uint32_t> texture_keys;
        for(unsigned i=0;i<texture_count;++i){const auto start=data.data()+offset;const auto end=static_cast<const unsigned char*>(std::memchr(start,0,data.size()-offset));
            if(!end)throw std::runtime_error("unterminated PAT6 EFT texture name");textures.emplace_back(reinterpret_cast<const char*>(start),size_t(end-start));offset+=size_t(end-start)+1;
            std::uint32_t hash=0x811c9dc5;for(auto c:textures.back()){unsigned char byte=static_cast<unsigned char>(c);if(byte>='a' && byte<='z')byte-=32;hash=hash*0x1000193u^byte;}texture_keys.push_back(hash);
        }
        if(offset!=data.size())throw std::runtime_error("trailing PAT6 EFT payload");
        for(const auto& d:descriptors){const auto key=EffectPoint::dword(d.bytes.data()+8);
            const bool maskedFallback=d.bytes[2]==3 && EffectRing::maskedWorldMeshSupported(d.bytes.data());
            //509fe0 resolves all three keys through the global cache. A point
            //with an auxiliary binding may legitimately have no primary hit.
            const bool auxiliaryPoint=dynamic && d.bytes[2]==1 && std::any_of(materials->meshes.begin(),materials->meshes.end(),[&](const NativeEmbeddedMeshMaterial& m){return m.atlas==atlas && m.emitter==d.index;});
            const bool untexturedPoint=dynamic && d.bytes[2]==1 && !key && std::any_of(materials->points.begin(),materials->points.end(),[&](const NativePointMaterial& m){return m.atlas==atlas && m.emitter==d.index && m.geometry==4 && m.texture==~0u;});
            if((d.bytes[2]==1 || key) && !maskedFallback && !auxiliaryPoint && !untexturedPoint && std::find(texture_keys.begin(),texture_keys.end(),key)==texture_keys.end())throw std::runtime_error("PAT6 EFT texture key is absent from its footer");}
    }
};
// Explicitly enabled observation only;records survive root removal for lifecycle checks.
struct NativeEmbeddedObservation {
    struct Emitter {unsigned index=0,kind=0,births=0,retired=0,peak=0,live=0,active_updates=0,draws=0;bool ended=false;};
    unsigned id=0,updates=0,end_reason=0;bool stopped=false;
    std::vector<Emitter> emitters;
};
struct NativeEmbeddedRoot {
    struct Emitter {
        EffectEmission clock;
        NativeEmbeddedContext context;
        bool initialized=false,active=true;
        std::vector<EffectPoint> points;
        std::vector<EffectSpark> sparks;
        std::vector<uint32_t> sparkWords;
        std::unique_ptr<EffectRing> ring;
        std::unique_ptr<EffectOrb> orb;
        std::vector<NativeEffectVertex> orbStream;
        std::vector<unsigned short> orbIndices;
        std::unique_ptr<EffectShine> shine;
        std::unique_ptr<EffectSpiralPool> spirals;
        std::vector<RenderRow> rows;
        NativeEmbeddedObservation::Emitter* observation=nullptr;
        unsigned population()const{return unsigned(points.size()+sparks.size()+(spirals?spirals->liveSlots.size():0));}
        Emitter(const NativeEmbeddedResource::Descriptor& descriptor,float scale,EffectRandomPool& random):clock(descriptor.index,descriptor.bytes.data(),scale,random,false){
            const auto p=clock.descriptor;
            if(p[2]==2)shine.reset(new EffectShine(p,scale));
            else if(p[2]==3)ring.reset(new EffectRing(p,scale));
            else if(p[2]==4){orb.reset(new EffectOrb(p,scale));orb->indices(orbIndices);}
            else if(p[2]==5)spirals.reset(new EffectSpiralPool(p));
            else if(p[2]==7)sparks.reserve(EffectPoint::word(p+0xdc));
            else {
                const auto capacity=EffectPoint::word(p+0xdc);points.reserve(capacity);
                if(p[0x26])for(unsigned slot=0;slot<=capacity;++slot){unsigned frame=0,next=0;EffectPoint::initializeTextureFrames(p,random,frame,next);}
            }
        }
        void prepare(const float* attachment,bool stopped=false){
            if(!initialized){clock.initialize();initialized=true;}
            // The point context becomes eligible on the first active tick,
            // after its delay expires;cached random orientation starts then.
            if(clock.descriptor[2]==1 && clock.delay>1){
                if(!stopped)return;
                // A stopped point context is no longer in the waiting phase.
                clock.delay=1;
            }
            context.commit(clock.descriptor,clock.scale,attachment,clock.random);
        }
        void emit(bool stopped){
            if(ring || orb || shine || !active)return;
            const auto p=clock.descriptor;const bool spawn=clock.advance();active=clock.alive();
            // 50b960 tests first emission before rejecting stopped phases.
            if(active && spawn && (!stopped || (p[2]==1 && clock.age==1))){
                if(spirals){
                    for(unsigned i=0;i<p[0xe2] && !spirals->freeSlots.empty();++i)
                        spirals->spawn(p,*clock.random,context.matrix);
                    clock.finish();return;
                }
                const auto capacity=EffectPoint::word(p+0xdc);const auto matrix=p[2]==7?context.matrix:context.point_frame(p);
                for(unsigned i=0;i<p[0xe2] && (p[2]==7?sparks.size():points.size())<capacity;++i){
                    if(p[2]==7)sparks.emplace_back(p,*clock.random,clock.scale,matrix[12],matrix[13],matrix[0],matrix[14],matrix);
                    else {points.emplace_back(clock.index,p,*clock.random,clock.scale,matrix[12],matrix[13],matrix[0],matrix[1],matrix[4],matrix[5],clock.shapePhase,matrix);
                        clock.shapePhase=points.back().sourcePhase;}
                }
                clock.finish();
            }
        }
        bool update(bool stopped){
            if(shine){if(stopped)shine->stop();if(shine->advance())return true;shine.reset();active=false;return false;}
            if(ring){if(stopped)ring->stop();if(ring->advance())return true;ring.reset();active=false;return false;}
            if(orb){if(stopped)orb->stop();if(orb->advance())return true;orb.reset();active=false;return false;}
            if(spirals){spirals->update(clock.age);return (!stopped && active) || !spirals->liveSlots.empty();}
            if(stopped)for(auto& point:points)point.stop();
            for(size_t i=0;i<points.size();)if(points[i].advance())++i;else points.erase(points.begin()+i);
            for(size_t i=0;i<sparks.size();)if(sparks[i].advance())++i;else sparks.erase(sparks.begin()+i);
            return (!stopped && active) || !points.empty() || !sparks.empty();
        }
        const std::vector<RenderRow>& draw_points(){
            rows.resize(points.size());for(size_t i=0;i<points.size();++i){const auto& p=points[i];auto& row=rows[i];const bool axes=p.hasAxes() || p.descriptor[0x158]==3;
                const auto descriptor=p.descriptor;const bool animated=descriptor[0x26]==1 || descriptor[0x26]==2;row.resize(animated?28:axes?21:15);
                float center[3];p.drawPosition(center,context.matrix);
                const double values[]={double(clock.index),double(p.age),double(p.phase),center[0],center[1],center[2],p.dx,p.dy,p.dz,p.width,p.height,p.opacity,double(p.color),p.u,p.v};
                std::copy(values,values+15,row.begin());if(axes){float basis[6];p.axes(basis,context.matrix);std::copy(basis,basis+6,row.begin()+15);}
                if(animated){
                    const float baseU=EffectPoint::real(descriptor+0xc),baseV=EffectPoint::real(descriptor+0x10);
                    const float previousU=float(p.texturePrevious%descriptor[0x27])*EffectPoint::real(descriptor+0x14)+(descriptor[0x26]==1?baseU:0);
                    const float previousV=float(p.texturePrevious/descriptor[0x27])*EffectPoint::real(descriptor+0x18)+baseV;
                    const float nextU=float(p.textureNext%descriptor[0x27])*EffectPoint::real(descriptor+0x14)+(descriptor[0x26]==1?baseU:0);
                    const float nextV=float(p.textureNext/descriptor[0x27])*EffectPoint::real(descriptor+0x18)+baseV;
                    // NativeAnimatedPoint's input layout swaps the first two
                    // UV pairs:storage is current,previous,next.
                    const double texture[]={p.u,p.v,previousU,previousV,nextU,nextV,p.textureTime};std::copy(texture,texture+7,row.begin()+21);
                }
            }return rows;
        }
        RenderRow draw_ring()const{
            return native_embedded_ring_row(*ring,context.matrix,EffectPoint::dword(clock.descriptor+8)!=0);
        }
        void draw_shine(std::vector<NativeEffectVertex>& vertices)const{shine->vertices(context.matrix,vertices);}
        void draw_orb(std::vector<NativeEffectVertex>& vertices){
            orb->stream(context.matrix,orbStream);vertices.clear();vertices.reserve(orbIndices.size());
            for(unsigned index:orbIndices)vertices.push_back(orbStream[index]);
        }
    };
    unsigned flags=0;
    bool stopped=false,terminated=false;
    const float* attachment;
    std::shared_ptr<NativeEmbeddedResource> resource;
    std::vector<std::unique_ptr<Emitter>> emitters;
    std::shared_ptr<NativeEmbeddedObservation> observation;
    NativeEmbeddedRoot(std::shared_ptr<NativeEmbeddedResource> source,const float* matrix,EffectRandomPool& random):attachment(matrix),resource(std::move(source)){
        for(const auto& descriptor:resource->descriptors)emitters.emplace_back(new Emitter(descriptor,resource->scale,random));
    }
    void prepare(){if(!(flags&1) && !terminated)for(auto& e:emitters)TH155_EMBEDDED_OPERATION(0,e->prepare(attachment,stopped));}
    void emit(){if(!(flags&1) && !terminated)for(auto& e:emitters){
        const unsigned before=e->observation?e->population():0;
        TH155_EMBEDDED_OPERATION(1,e->emit(stopped));
        if(e->observation){auto& o=*e->observation;const unsigned after=e->population();o.births+=after-before;if(after>o.peak)o.peak=after;}
    }}
    void update(){
        if((flags&1) || terminated)return;bool alive=false;
        if(observation)++observation->updates;
        for(auto& e:emitters){
            const unsigned before=e->observation?e->population():0;
            const bool active=TH155_EMBEDDED_OPERATION(2,e->update(stopped));if(active)alive=true;
            if(e->observation){auto& o=*e->observation;o.live=e->population();o.retired+=before-o.live;o.ended=!active;
                if(o.live || (e->shine && e->shine->phase) || (e->ring && e->ring->phase) || (e->orb && e->orb->phase)){++o.active_updates;if(o.kind==2 || o.kind==3 || o.kind==4)o.births=1;}}
        }
        if(!alive){terminated=true;if(observation)observation->end_reason=1;}
    }
    void terminate(unsigned reason=2){
        if(observation && !observation->end_reason){observation->end_reason=reason;for(auto& e:emitters){auto& o=*e->observation;o.retired+=e->population();o.live=0;o.ended=true;}}
        terminated=true;emitters.clear();
    }
};
struct NativeEmbeddedWorld {
    EffectRandomPool* random=nullptr;
    unsigned serial=0;
    NativeEmbeddedMaterials materials;
    bool materials_loaded=false;
    std::map<std::string,std::shared_ptr<NativeEmbeddedResource>> resources;
    std::map<unsigned,std::shared_ptr<NativeEmbeddedRoot>> roots;
    std::string observed_resource;unsigned observation_serial=0;
    std::map<unsigned,std::shared_ptr<NativeEmbeddedObservation>> observations;
    void observe(const char* name){
        for(auto& r:roots){for(auto& e:r.second->emitters)e->observation=nullptr;r.second->observation.reset();}
        observed_resource=name;observations.clear();observation_serial=0;
    }
    void reset(){for(auto& r:roots)r.second->terminate(3);roots.clear();resources.clear();serial=0;materials=NativeEmbeddedMaterials();materials_loaded=false;}
    void load_materials(){if(!materials_loaded){materials.load("embedded-materials.bin");materials_loaded=true;}}
    unsigned effect_parameters(const std::string& name,unsigned parameters){load_materials();return materials.effect_parameters(name,parameters);}
    unsigned create(NativeEmbeddedEffect& task,const std::string& name){
        load_materials();
        auto& resource=resources[name];if(!resource)resource=std::make_shared<NativeEmbeddedResource>(name,&materials);
        auto root=std::make_shared<NativeEmbeddedRoot>(resource,task.matrix,*random);
        if(name==observed_resource){
            root->observation=std::make_shared<NativeEmbeddedObservation>();auto& o=*root->observation;o.id=++observation_serial;
            o.emitters.resize(root->emitters.size());
            for(unsigned i=0;i<root->emitters.size();++i){auto& e=*root->emitters[i];o.emitters[i].index=e.clock.index;o.emitters[i].kind=e.clock.descriptor[2];e.observation=&o.emitters[i];}
            observations.emplace(o.id,root->observation);
        }
#ifdef TH155_TEST_EFFECT_SCHEDULE
        EffectSchedule::watch_mixed_embedded(root.get(),name.c_str(),task.matrix);
#endif
        roots.emplace(++serial,std::move(root));return serial;
    }
    std::shared_ptr<NativeEmbeddedRoot> shared(unsigned id){const auto p=roots.find(id);return p==roots.end() || p->second->terminated?nullptr:p->second;}
    NativeEmbeddedRoot* find(unsigned id){return shared(id).get();}
    void stop(NativeEmbeddedRoot& root){root.stopped=true;if(root.observation)root.observation->stopped=true;}
    void terminate(NativeEmbeddedRoot& root){root.terminate();}
    // PAT6 draw-list roots have no independently enabled group. A controller
    // update clears this pause bit;other roots remain frozen and drawable.
    void refresh(){for(auto i=roots.begin();i!=roots.end();)if(i->second->terminated)i=roots.erase(i);else{i->second->flags=1;++i;}}
    void prepare(){for(auto& r:roots)r.second->prepare();}
    void emit(){for(auto& r:roots)r.second->emit();}
    void update(){for(auto& r:roots)r.second->update();}
};
inline NativeEmbeddedWorld& native_embedded_world(){static NativeEmbeddedWorld world;return world;}
struct NativeEmbeddedBinding {
    const ActorPatternLayer& layer;
    NativeEmbeddedEffect task;
    struct World {
        const std::string& resource;
        unsigned create(NativeEmbeddedEffect& task){return native_embedded_world().create(task,resource);}
        NativeEmbeddedRoot* find(unsigned id){return native_embedded_world().find(id);}
        void stop(NativeEmbeddedRoot& root){native_embedded_world().stop(root);}
        void terminate(NativeEmbeddedRoot& root){native_embedded_world().terminate(root);}
    } world;
    NativeEmbeddedBinding(const ActorPatternLayer& source,const float* parent):layer(source),task(native_embedded_world().effect_parameters(source.effect_resource,source.effect_parameters),source.effect_matrix.data(),parent),world{source.effect_resource}{task.initialize(world);}
    ~NativeEmbeddedBinding(){task.release(world);}
};
struct NativeEmbeddedTracks {
    float world[16];
    std::shared_ptr<const ActorPattern> owner;
    std::vector<std::unique_ptr<NativeEmbeddedBinding>> layers;
    NativeEmbeddedTracks(){memcpy(world,native_embedded_identity(),64);}
    void select(const NativeActorTimelineBank::Take& take){
        layers.clear();owner=take.owner;
        if(std::none_of(take.data->layers.begin(),take.data->layers.end(),[](const ActorPatternLayer& l){return l.kind==6;}))return;
        layers.resize(take.data->layers.size());
        for(size_t i=0;i<layers.size();++i)if(take.data->layers[i].kind==6)layers[i].reset(new NativeEmbeddedBinding(take.data->layers[i],world));
    }
    void commit(const float* matrix){memcpy(world,matrix,64);for(auto& layer:layers)if(layer)layer->task.commit(layer->layer.effect_matrix.data(),world);}
    void update(unsigned key){for(auto& layer:layers)if(layer)layer->task.update(key,layer->world);}
    std::vector<std::shared_ptr<NativeEmbeddedRoot>> draws()const{
        std::vector<std::shared_ptr<NativeEmbeddedRoot>> result(layers.size());for(size_t i=0;i<layers.size();++i)if(layers[i])result[i]=native_embedded_world().shared(layers[i]->task.handle);return result;
    }
};
}
#undef TH155_EMBEDDED_OPERATION
#endif
