// Retail552a30/552d40 text tables: CP932 bytes, quote toggles and # comments.
// This is deliberately not RFC CSV. LF ends a row even inside quotes.
#ifndef TH155_NATIVE_TEXT_CSV_H
#define TH155_NATIVE_TEXT_CSV_H
#include <stdexcept>
#include <string>
#include <utility>
#include <vector>

namespace NativeCSV {
using Rows=std::vector<std::vector<std::string>>;
inline Rows parse_text(const std::string& text) {
    Rows rows;std::vector<std::string> row;std::string cell;bool quoted=false;
    auto finish=[&]() {
        if(!row.empty() || !cell.empty()) {
            row.push_back(std::move(cell));rows.push_back(std::move(row));
        }
        row.clear();cell.clear();quoted=false;
    };
    size_t at=0;
    while(true) {
        unsigned char c=at<text.size()?static_cast<unsigned char>(text[at]):0;
        if(c=='#') {
            // The original comment scanner also treats # inside quotes as a
            // comment; it ignores LF until the next quote closes that state.
            while(at<text.size() && text[at]) {
                c=static_cast<unsigned char>(text[at]);
                if(quoted) {if(c=='"')quoted=false;}
                else if(c=='\n')break;
                ++at;
            }
            if(at==text.size() || !text[at]) {
                if(quoted)throw std::runtime_error("unterminated quoted CSV comment");
                break; // EOF in a comment drops the pending row, as in retail.
            }
            ++at;finish();continue;
        }
        if(c==0 || c=='\n') {finish();if(!c)break;++at;continue;}
        if(c=='\r') {++at;continue;}
        if(c=='"') {quoted=!quoted;++at;continue;}
        if(c==',' && !quoted) {row.push_back(std::move(cell));cell.clear();++at;continue;}
        const size_t width=(c>=0x81 && c<=0x9f) || c>=0xe0?2:1;
        // Retail reads beyond its C string for a dangling lead byte. Reject
        // that malformed domain instead of reproducing an out-of-bounds read.
        if(width==2 && (at+1>=text.size() || text[at+1]==0))
            throw std::runtime_error("truncated CSV multibyte character");
        cell.append(text,at,width);at+=width;
    }
    for(auto& values:rows)for(auto& value:values) {
        size_t end=value.size();while(end && (value[end-1]==' ' || value[end-1]=='\t'))--end;
        value.resize(end);
    }
    return rows;
}
}
#endif
