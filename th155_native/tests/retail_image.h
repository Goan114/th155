// Map only the pinned retail sections and PE relocations in a private test process.
#ifndef TH155_RETAIL_TEST_IMAGE_H
#define TH155_RETAIL_TEST_IMAGE_H
#include <windows.h>
#include <stdio.h>
#include <vector>

static unsigned char* retail=0;

static bool map_retail(const char* path) {
    FILE* file=0;
    if (fopen_s(&file,path,"rb")) return false;
    fseek(file,0,SEEK_END);
    long bytes=ftell(file);
    rewind(file);
    std::vector<unsigned char> data(bytes);
    bool ok=fread(&data[0],1,bytes,file)==size_t(bytes);
    fclose(file);
    if (!ok || bytes<long(sizeof(IMAGE_DOS_HEADER))) return false;
    IMAGE_DOS_HEADER* dos=(IMAGE_DOS_HEADER*)&data[0];
    if (dos->e_magic!=IMAGE_DOS_SIGNATURE || dos->e_lfanew<0 ||
        size_t(dos->e_lfanew)+sizeof(IMAGE_NT_HEADERS32)>data.size()) return false;
    IMAGE_NT_HEADERS32* pe=(IMAGE_NT_HEADERS32*)(&data[0]+dos->e_lfanew);
    if (pe->Signature!=IMAGE_NT_SIGNATURE || pe->FileHeader.Machine!=IMAGE_FILE_MACHINE_I386 ||
        pe->OptionalHeader.Magic!=IMAGE_NT_OPTIONAL_HDR32_MAGIC ||
        pe->OptionalHeader.ImageBase!=0x400000) return false;
    unsigned char* image=(unsigned char*)VirtualAlloc(0,
        pe->OptionalHeader.SizeOfImage,MEM_RESERVE|MEM_COMMIT,PAGE_EXECUTE_READWRITE);
    if (!image) return false;
    IMAGE_SECTION_HEADER* sections=IMAGE_FIRST_SECTION(pe);
    if ((unsigned char*)(sections+pe->FileHeader.NumberOfSections)>&data[0]+data.size()) return false;
    for (unsigned n=0;n<pe->FileHeader.NumberOfSections;++n) {
        IMAGE_SECTION_HEADER& s=sections[n];
        if (size_t(s.PointerToRawData)+s.SizeOfRawData>data.size() ||
            size_t(s.VirtualAddress)+s.SizeOfRawData>pe->OptionalHeader.SizeOfImage) return false;
        memcpy(image+s.VirtualAddress,&data[0]+s.PointerToRawData,s.SizeOfRawData);
    }
    IMAGE_DATA_DIRECTORY relocation=pe->OptionalHeader.DataDirectory[IMAGE_DIRECTORY_ENTRY_BASERELOC];
    if (size_t(relocation.VirtualAddress)+relocation.Size>pe->OptionalHeader.SizeOfImage) return false;
    DWORD delta=(DWORD)image-pe->OptionalHeader.ImageBase;
    for (DWORD offset=0;offset<relocation.Size;) {
        IMAGE_BASE_RELOCATION* block=(IMAGE_BASE_RELOCATION*)(image+relocation.VirtualAddress+offset);
        if (block->SizeOfBlock<8 || block->SizeOfBlock>relocation.Size-offset || block->SizeOfBlock%2) return false;
        WORD* entries=(WORD*)(block+1);
        for (DWORD n=0;n<(block->SizeOfBlock-8)/2;++n) {
            unsigned type=entries[n]>>12;
            DWORD target=block->VirtualAddress+(entries[n]&0xfff);
            if (!type) continue;
            if (type!=IMAGE_REL_BASED_HIGHLOW || size_t(target)+4>pe->OptionalHeader.SizeOfImage) return false;
            *(DWORD*)(image+target)+=delta;
        }
        offset+=block->SizeOfBlock;
    }
    retail=image;
    return FlushInstructionCache(GetCurrentProcess(),image,pe->OptionalHeader.SizeOfImage)!=0;
}

#endif
