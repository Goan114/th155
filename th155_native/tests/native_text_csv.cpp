// Production parser driver; compare its entire binary row stream to retail.
#include "../src/native_text_csv.h"
#include <cstdio>
#include <cstring>
static unsigned word(FILE* f){unsigned n;if(std::fread(&n,4,1,f)!=1)throw std::runtime_error("short fixture");return n;}
static void write(FILE* f,unsigned n){if(std::fwrite(&n,4,1,f)!=1)throw std::runtime_error("short output");}
int main(int argc,char**argv){
    static_assert(_MSC_FULL_VER==190024210,"Original compiler required");
    if(argc!=3)return 2;FILE* input=std::fopen(argv[1],"rb"),*out=std::fopen(argv[2],"wb");if(!input||!out)return 2;
    try {
        char magic[8];if(std::fread(magic,1,8,input)!=8 || std::memcmp(magic,"TH155CSV",8))return 2;
        const unsigned count=word(input);std::fwrite("TH155ROW",1,8,out);write(out,count);
        for(unsigned i=0;i<count;++i){const unsigned n=word(input);std::string text(n,'\0');if(std::fread(&text[0],1,n,input)!=n)return 2;
            const auto rows=NativeCSV::parse_text(text);write(out,unsigned(rows.size()));
            for(const auto& row:rows){write(out,unsigned(row.size()));for(const auto& cell:row){write(out,unsigned(cell.size()));std::fwrite(cell.data(),1,cell.size(),out);}}}
        std::fclose(input);std::fclose(out);std::printf("{\"executed\":true,\"cases\":%u}\n",count);return 0;
    }catch(const std::exception& e){std::fprintf(stderr,"%s\n",e.what());return 3;}
}
