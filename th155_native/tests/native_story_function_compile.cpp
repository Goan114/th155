// Compile Function cells from the production parser's binary row stream.
// Do not invoke the resulting closures or create a game scene.
#include <squirrel.h>
#include <cstdio>
#include <string>
#include <vector>
#include <stdexcept>
#include <cstring>
static unsigned word(FILE* file){unsigned n;if(std::fread(&n,4,1,file)!=1)throw std::runtime_error("short row stream");return n;}
static std::string cell(FILE* file){const unsigned n=word(file);std::string value(n,'\0');if(n && std::fread(&value[0],1,n,file)!=n)throw std::runtime_error("short cell");return value;}
int main(int argc,char** argv)try{
    static_assert(_MSC_FULL_VER==190024210 && sizeof(void*)==4,"Original compiler required");
    if(argc!=2)return 2;FILE* file=std::fopen(argv[1],"rb");if(!file)return 2;
    char magic[8];if(std::fread(magic,1,8,file)!=8 || std::memcmp(magic,"TH155ROW",8))return 2;
    auto vm=sq_open(64);const unsigned files=word(file);unsigned commands=0;
    for(unsigned i=0;i<files;++i){const unsigned rows=word(file);for(unsigned row=0;row<rows;++row){
        std::vector<std::string> cells;const unsigned count=word(file);for(unsigned c=0;c<count;++c)cells.push_back(cell(file));
        if(count<3 || !cells[0].empty() || cells[1]!="Function")continue;
        const auto& source=cells[2];
        if(SQ_FAILED(sq_compilebuffer(vm,source.data(),SQInteger(source.size()),"story-Function",SQFalse))){
            std::fprintf(stderr,"Function compile failed file%u parsed-row%u\n",i,row);return 3;
        }
        sq_pop(vm,1);++commands;
    }}
    if(std::fgetc(file)!=EOF)return 4;std::fclose(file);sq_close(vm);
    std::printf("{\"passed\":true,\"files\":%u,\"compiled_Function_cells\":%u,\"closures_invoked\":0,\"game_startup\":false}\n",files,commands);
}catch(const std::exception& e){std::fprintf(stderr,"%s\n",e.what());return 5;}
