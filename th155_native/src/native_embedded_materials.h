#ifndef TH155_NATIVE_EMBEDDED_MATERIALS_H
#define TH155_NATIVE_EMBEDDED_MATERIALS_H
#include "native_effect_geometry.h"
#include <cstdio>
#include <map>
#include <memory>
#include <set>
#include <stdexcept>
#include <string>
namespace th155 {
struct NativeEmbeddedMeshMaterial {unsigned atlas,emitter,texture,blend,secondary,tertiary;};
struct NativeEmbeddedMaterials {
    std::map<std::string,unsigned> banks;
    std::set<std::string> unavailable;
    // Retail4cd530 writes both gates to0xffff when effect loading fails.
    // Absence is supplied by the original-package inventory,not inferred from
    // an unimplemented material or an incomplete reconstructed asset bank.
    unsigned effect_parameters(const std::string& name,unsigned parameters)const{
        return unavailable.count(name)?0xffffffffu:parameters;
    }
    std::vector<std::string> textures;
    std::vector<NativePointMaterial> points;
    std::vector<NativeEmbeddedMeshMaterial> meshes;
    struct VerifiedPoint {unsigned atlas,emitter;unsigned char root[36],descriptor[472];};
    std::map<std::pair<unsigned,unsigned>,VerifiedPoint> verifiedPoints;
    struct VerifiedRing {unsigned atlas,emitter;unsigned char root[36],descriptor[388];};
    std::map<std::pair<unsigned,unsigned>,VerifiedRing> verifiedRings;
    bool verified_ring(unsigned atlas,unsigned emitter,const unsigned char* root,const unsigned char* descriptor)const{
        const auto found=verifiedRings.find({atlas,emitter});
        return found!=verifiedRings.end() && !std::memcmp(found->second.root,root,36) &&
            !std::memcmp(found->second.descriptor,descriptor,388);
    }
    template<class Record> static void load_verified_records(const std::string& path,const char* expected,
        std::map<std::pair<unsigned,unsigned>,Record>& records){
        std::unique_ptr<FILE,int(*)(FILE*)> file(::fopen(path.c_str(),"rb"),std::fclose);if(!file)return;
        auto read=[&](void* output,size_t bytes){if(std::fread(output,1,bytes,file.get())!=bytes)throw std::runtime_error("truncated qualified emitter metadata");};
        char magic[8];read(magic,8);if(std::memcmp(magic,expected,8))throw std::runtime_error("unsupported qualified emitter metadata");
        unsigned count;read(&count,4);
        for(unsigned i=0;i<count;++i){Record record;read(&record,sizeof record);
            if(!records.emplace(std::make_pair(record.atlas,record.emitter),record).second)throw std::runtime_error("duplicate qualified emitter descriptor");}
        if(std::fgetc(file.get())!=EOF)throw std::runtime_error("trailing qualified emitter metadata");
    }
    void load_verified_rings(const std::string& path){
        static_assert(sizeof(VerifiedRing)==432,"ring support record layout");
        load_verified_records(path,"TH155R01",verifiedRings);
    }
    struct VerifiedOrb {unsigned atlas,emitter;unsigned char root[36],descriptor[288];};
    std::map<std::pair<unsigned,unsigned>,VerifiedOrb> verifiedOrbs;
    bool verified_orb(unsigned atlas,unsigned emitter,const unsigned char* root,const unsigned char* descriptor)const{
        const auto found=verifiedOrbs.find({atlas,emitter});
        return found!=verifiedOrbs.end() && !std::memcmp(found->second.root,root,36) &&
            !std::memcmp(found->second.descriptor,descriptor,288);
    }
    void load_verified_orbs(const std::string& path){
        static_assert(sizeof(VerifiedOrb)==332,"orb support record layout");
        load_verified_records(path,"TH155O01",verifiedOrbs);
    }
    bool verified_point(unsigned atlas,unsigned emitter,const unsigned char* root,const unsigned char* descriptor)const{
        const auto found=verifiedPoints.find({atlas,emitter});
        return found!=verifiedPoints.end() && !std::memcmp(found->second.root,root,36) &&
            !std::memcmp(found->second.descriptor,descriptor,472);
    }
    void load_verified_points(const std::string& path){
        static_assert(sizeof(VerifiedPoint)==516,"point support record layout");
        load_verified_records(path,"TH155P01",verifiedPoints);
    }
    void load(const std::string& path){
        std::unique_ptr<FILE,int(*)(FILE*)> file(::fopen(path.c_str(),"rb"),std::fclose);if(!file)return;
        auto read=[&](void* output,size_t bytes){if(std::fread(output,1,bytes,file.get())!=bytes)throw std::runtime_error("truncated PAT6 material metadata");};
        auto number=[&](){unsigned value;read(&value,4);return value;};
        auto text=[&](){std::string value(number(),'\0');read(&value[0],value.size());return value;};
        char magic[8];read(magic,8);const bool availability=!std::memcmp(magic,"TH155B03",8);
        const bool auxiliary=availability || !std::memcmp(magic,"TH155B02",8);
        if(!auxiliary && std::memcmp(magic,"TH155B01",8))throw std::runtime_error("unsupported PAT6 material metadata");
        for(unsigned count=number();count;--count){auto name=text();banks.emplace(std::move(name),number());}
        textures.resize(number());for(auto& name:textures)name=text();
        points.resize(number());for(auto& point:points)read(&point,sizeof point);
        meshes.resize(number());for(auto& mesh:meshes){mesh.secondary=mesh.tertiary=~0u;read(&mesh,auxiliary?sizeof mesh:4*sizeof(unsigned));}
        if(availability)for(unsigned count=number();count;--count)unavailable.insert(text());
        if(std::fgetc(file.get())!=EOF)throw std::runtime_error("trailing PAT6 material metadata");
        const auto separator=path.find_last_of("/\\");
        load_verified_points((separator==std::string::npos?std::string():path.substr(0,separator+1))+"embedded-point-kernels.bin");
        load_verified_orbs((separator==std::string::npos?std::string():path.substr(0,separator+1))+"embedded-orb-kernels.bin");
        load_verified_rings((separator==std::string::npos?std::string():path.substr(0,separator+1))+"embedded-ring-kernels.bin");
    }
};
}
#endif
