#pragma once
#include <cerrno>
#include <climits>
#include <cstdio>
#include <cstdlib>
#include <cstring>

// A seed header starts a fresh world. Headerless input uses the calibrated entry.
struct ReplayInputHeader {
    std::fpos_t firstInput;
    int seed = 0;
    bool fresh = false;

    bool read(FILE* input) {
        int first = std::fgetc(input);
        if(first != EOF && std::ungetc(first,input) == EOF)return false;
        if(first == '#') {
            char line[64];
            const char prefix[] = "# replay-seed ";
            if(!std::fgets(line,sizeof line,input) || std::strncmp(line,prefix,sizeof prefix-1))return false;
            char* begin = line+sizeof prefix-1;
            char* end;
            errno = 0;
            long value = std::strtol(begin,&end,10);
            if(end==begin || std::strcmp(end,"\n") || errno==ERANGE || value<INT_MIN || value>INT_MAX)return false;
            seed = int(value);
            fresh = true;
        }
        return !std::ferror(input) && std::fgetpos(input,&firstInput)==0;
    }

    const int* seed_ptr() const {return fresh ? &seed : nullptr;}
};
