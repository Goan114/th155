#ifndef TH155_NATIVE_ASSET_IO_H
#define TH155_NATIVE_ASSET_IO_H

#include <stdio.h>
FILE* native_asset_fopen(const char* path,const char* mode);
// Apply only to the upstream Squirrel I/O translation unit. Its public loading
// and environment semantics remain in sqstdio.cpp.
#define fopen native_asset_fopen

#endif
