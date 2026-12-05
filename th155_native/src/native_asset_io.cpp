#include <cstdio>

FILE* native_asset_fopen(const char* path,const char* mode) {
    // The process selects the private resource directory before starting its VM.
    return std::fopen(path[0]=='/'?path+1:path,mode);
}
