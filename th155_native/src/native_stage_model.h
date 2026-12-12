// Original ModelController nodes and55f1f0/55f020 skin-palette binding.
#ifndef TH155_NATIVE_STAGE_MODEL_H
#define TH155_NATIVE_STAGE_MODEL_H
#include "native_stage_take.h"
#include "native_font_transform.h"
#include <map>
namespace th155 {
struct NativeStageModel {
    struct Node{int parent;std::string name;std::array<float,16> local;};
    struct Bone{std::string name;std::array<float,16> inverse;};
    struct Mesh{unsigned node;std::vector<unsigned char> weights;std::vector<Bone> bones;};
    std::vector<Node> nodes;std::vector<Mesh> meshes;
};
inline std::map<unsigned,NativeStageModel> native_stage_model_load(const char* path){
    std::ifstream input(path,std::ios::binary);if(!input)throw std::runtime_error("Missing stage model bindings");
    auto read=[&](void* out,size_t bytes){if(!input.read(static_cast<char*>(out),bytes))throw std::runtime_error("Truncated stage model bindings");};
    auto word=[&](){unsigned value;read(&value,4);return value;};
    auto text=[&](){auto size=word();std::string value(size,'\0');if(size)read(&value[0],size);return value;};
    char magic[8];read(magic,8);if(std::memcmp(magic,"TH155K01",8))throw std::runtime_error("Invalid stage model bindings");
    std::map<unsigned,NativeStageModel> models;auto count=word();
    for(unsigned i=0;i<count;++i){auto id=word(),nodes=word(),meshes=word();NativeStageModel model;
        model.nodes.resize(nodes);model.meshes.resize(meshes);
        for(auto& node:model.nodes){node.parent=int(word());node.name=text();read(node.local.data(),64);}
        for(auto& mesh:model.meshes){mesh.node=word();if(word()){
            auto vertices=word();mesh.weights.resize(size_t(vertices)*16);read(mesh.weights.data(),mesh.weights.size());mesh.bones.resize(word());
            for(auto& bone:mesh.bones){bone.name=text();read(bone.inverse.data(),64);}
        }}models.emplace(id,std::move(model));
    }
    if(input.peek()!=std::char_traits<char>::eof())throw std::runtime_error("Trailing stage model bindings");return models;
}
struct NativeStageTakeBinding {
    const NativeStageModel* model;const NativeTakeResource* take;
    std::vector<std::vector<int>> bones;
    NativeStageTakeBinding(const NativeStageModel& m,const NativeTakeResource& t):model(&m),take(&t){
        std::map<std::string,int> names;for(size_t n=0;n<t.nodes.size();++n)names[t.nodes[n].name]=int(n);
        for(const auto& mesh:m.meshes){std::vector<int> indices;for(const auto& bone:mesh.bones){auto found=names.find(bone.name);indices.push_back(found==names.end()?-1:found->second);}bones.push_back(std::move(indices));}
    }
    void palette(unsigned mesh,const std::vector<NativeTakePose>& pose,const float* world,std::vector<std::array<float,16>>& output)const{
        const auto& source=model->meshes.at(mesh).bones;output.resize(source.size());
        for(size_t i=0;i<source.size();++i){const auto& inverse=source[i].inverse;auto index=bones[mesh][i];
            if(index<0)native_font_multiply(inverse.data(),inverse.data(),output[i].data());
            else{float global[16];native_font_multiply(pose[index].matrix,world,global);native_font_multiply(inverse.data(),global,output[i].data());}
        }
    }
};
// Retail composes from the live root toward the leaves. Flattening the
// hierarchy first changes the translation bits on nested background meshes.
inline std::vector<std::array<float,16>> native_stage_node_transforms(const NativeStageModel& model,const float* world){
    std::vector<std::array<float,16>> nodes(model.nodes.size());std::copy_n(world,16,nodes[0].data());
    for(size_t n=1;n<nodes.size();++n)native_font_multiply(model.nodes[n].local.data(),nodes[model.nodes[n].parent].data(),nodes[n].data());
    return nodes;
}
//560270 first orders the original mesh list by depth using the special000
// prefix comparator,then name-sorts the suffix beginning at its first other
// name. Keep the original16-byte records and pinned v140 sort implementation:
// the original comparator deliberately tests only the left name's000 prefix.
// Replacing its large-range partition with insertion changes the48-mesh order.
inline std::vector<unsigned> native_stage_matrix_name_order(const NativeStageModel& model,const std::vector<std::array<float,3>>& centers,const float* world,const float* sort,bool named=true){
    auto nodes=native_stage_node_transforms(model,world);
    struct Row{float x,y,z;unsigned mesh;};std::vector<Row> rows;
    for(unsigned mesh=0;mesh<model.meshes.size();++mesh){float matrix[16];native_font_multiply(nodes[model.meshes[mesh].node].data(),sort,matrix);const auto& p=centers[mesh];
        __m128 point=_mm_add_ps(_mm_mul_ps(_mm_set1_ps(p[2]),_mm_loadu_ps(matrix+8)),_mm_loadu_ps(matrix+12));
        point=_mm_add_ps(point,_mm_mul_ps(_mm_set1_ps(p[1]),_mm_loadu_ps(matrix+4)));point=_mm_add_ps(point,_mm_mul_ps(_mm_set1_ps(p[0]),_mm_loadu_ps(matrix)));
        float lanes[4];_mm_storeu_ps(lanes,_mm_div_ps(point,_mm_shuffle_ps(point,point,0xff)));rows.push_back({lanes[0],lanes[1],lanes[2],mesh});
    }
    auto name=[&](unsigned mesh)->const std::string&{return model.nodes[model.meshes[mesh].node].name;};
    std::sort(rows.begin(),rows.end(),[&](const Row& a,const Row& b){return model.meshes[a.mesh].node<model.meshes[b.mesh].node;});
    if(!named)std::sort(rows.begin(),rows.end(),[](const Row& a,const Row& b){return a.z>b.z;});
    else {
        // This is a retail compatibility predicate,not a portable ordering API.
        // VS2015's same partition/insertion paths are required for fidelity.
        std::sort(rows.begin(),rows.end(),[&](const Row& a,const Row& b){return name(a.mesh).compare(0,3,"000")==0 && a.z>b.z;});
        auto suffix=std::find_if(rows.begin(),rows.end(),[&](const Row& r){return name(r.mesh).compare(0,3,"000")!=0;});
        std::sort(suffix,rows.end(),[&](const Row& a,const Row& b){return name(a.mesh)<name(b.mesh);});
    }
    std::vector<unsigned> result;for(auto row:rows)result.push_back(row.mesh);return result;
}
}
#endif
