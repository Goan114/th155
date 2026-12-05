// TFCS rows exported losslessly by the resource preparer. Cell strings stay
// in their original byte encoding; result commands must retain CP932 bytes.
#ifndef TH155_NATIVE_CSV_H
#define TH155_NATIVE_CSV_H
#include <stdexcept>
#include <vector>
#include <string>
#include <cstdio>
#include "native_text_csv.h"

namespace NativeCSV {
inline Rows read(const char* path) {
    FILE* file=fopen(path,"rb");
    if(!file)throw std::runtime_error("missing prepared CSV");
    fseek(file,0,SEEK_END);long size=ftell(file);rewind(file);
    std::vector<unsigned char> data(size>0?size:0);
    bool ok=size>0 && fread(data.data(),1,data.size(),file)==data.size();fclose(file);
    if(!ok)throw std::runtime_error("incomplete prepared CSV");
    size_t at=0;
    auto word=[&]()->unsigned {
        if(data.size()-at<4)throw std::runtime_error("truncated CSV word");
        unsigned value=data[at]|(unsigned(data[at+1])<<8)|(unsigned(data[at+2])<<16)|(unsigned(data[at+3])<<24);
        at+=4;return value;
    };
    Rows rows;unsigned count=word();
    if(count>(data.size()-at)/4)throw std::runtime_error("invalid CSV row count");
    rows.reserve(count);
    for(unsigned i=0;i<count;++i) {
        unsigned cells=word();
        if(cells>(data.size()-at)/4)throw std::runtime_error("invalid CSV cell count");
        rows.emplace_back();auto& row=rows.back();row.reserve(cells);
        for(unsigned j=0;j<cells;++j) {
            unsigned length=word();if(length>data.size()-at)throw std::runtime_error("truncated CSV string");
            row.emplace_back(reinterpret_cast<const char*>(data.data()+at),length);at+=length;
        }
    }
    if(at!=data.size())throw std::runtime_error("trailing prepared CSV bytes");
    return rows;
}
inline SQInteger push_rows(HSQUIRRELVM vm,const Rows& rows) {
    sq_newarray(vm,0);
    for(const auto& row:rows) {
        sq_newarray(vm,0);
        for(const auto& cell:row){sq_pushstring(vm,cell.data(),SQInteger(cell.size()));sq_arrayappend(vm,-2);}
        sq_arrayappend(vm,-2);
    }
    return 1;
}
inline SQInteger load_text(HSQUIRRELVM vm) {
    const SQChar* path;if(SQ_FAILED(sq_getstring(vm,2,&path)))return SQ_ERROR;
    try {
        FILE* file=fopen(path,"rb");if(!file)throw std::runtime_error("missing prepared text CSV");
        fseek(file,0,SEEK_END);long size=ftell(file);rewind(file);
        std::string text(size>0?size:0,'\0');
        bool ok=size>=0 && fread(&text[0],1,text.size(),file)==text.size();fclose(file);
        if(!ok)throw std::runtime_error("incomplete prepared text CSV");
        return push_rows(vm,parse_text(text));
    }catch(const std::exception& error){return sq_throwerror(vm,error.what());}
}
inline SQInteger load(HSQUIRRELVM vm) {
    const SQChar* path;if(SQ_FAILED(sq_getstring(vm,2,&path)))return SQ_ERROR;
    try {
        return push_rows(vm,read(path));
    }catch(const std::exception& error){return sq_throwerror(vm,error.what());}
}
inline SQInteger load_table(HSQUIRRELVM vm) {
    const SQChar* path;if(SQ_FAILED(sq_getstring(vm,2,&path)))return SQ_ERROR;
    try {
        Rows rows=read(path);
        // Original54a7d0 scans past empty rows and stops the key/type
        // lists at the first empty cell. Ichirin has a leading empty row;
        // Jyoon and Mamizou have an unnamed trailing column.
        size_t header=0;
        while(header<rows.size() && (rows[header].empty() || rows[header][0].empty()))++header;
        if(header+1>=rows.size() || rows[header][0]!="key" || rows[header+1].empty() || rows[header+1][0]!="type")
            throw std::runtime_error("unsupported CSV table schema");
        size_t columns=1;
        while(columns<rows[header].size() && !rows[header][columns].empty())++columns;
        if(rows[header+1].size()<columns)throw std::runtime_error("unsupported CSV table schema");
        for(size_t column=1;column<columns;++column)
            if(rows[header+1][column]!="string")throw std::runtime_error("unsupported CSV table cell type");
        for(size_t i=header+2;i<rows.size();++i) {
            const auto& row=rows[i];if(row.empty() || row[0].empty())continue;
            if(row.size()<columns)throw std::runtime_error("CSV table row width differs");
            sq_pushstring(vm,row[0].data(),SQInteger(row[0].size()));sq_newtable(vm);
            for(size_t column=1;column<columns;++column) {
                sq_pushstring(vm,rows[header][column].data(),SQInteger(rows[header][column].size()));
                sq_pushstring(vm,row[column].data(),SQInteger(row[column].size()));sq_newslot(vm,-3,SQFalse);
            }
            sq_newslot(vm,3,SQFalse);
        }
        sq_pushbool(vm,SQTrue);return 1;
    }catch(const std::exception& error){return sq_throwerror(vm,error.what());}
}
}
#endif
