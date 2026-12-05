// InputCommand4740e0/474390/474520/474540/474570.
#ifndef TH155_NATIVE_INPUT_COMMAND_H
#define TH155_NATIVE_INPUT_COMMAND_H
#include "native_player_input.h"
#include <array>
#include <cstdint>
#include <string>
#include <vector>
namespace th155 {
struct NativeCommandPattern {
    std::array<std::uint16_t,8> forward={},backward={};
    std::uint8_t length=0,timeout=0,result=0;
    static unsigned code(char ch,bool forward){
        unsigned value=0;
        switch(ch){
        case 'N':break;case '0':value=11;break;
        case '1':value=9;break;case '2':value=8;break;case '3':value=10;break;
        case '4':value=1;break;case '6':value=2;break;
        case '7':value=5;break;case '8':value=4;break;case '9':value=6;break;
        case 'A':return 16;case 'B':return 32;case 'C':return 64;
        case 'D':return 128;case 'E':return 256;case 'F':return 512;
        case 'L':return 1;case 'R':return 2;case 'X':return 0x3f0;
        default:throw std::runtime_error("unsupported InputCommand pattern character");
        }
        if(!forward)value=(value&~3u)|((value&1u)<<1)|((value&2u)>>1);return value;
    }
    NativeCommandPattern(const std::string& text,int frames):length(std::uint8_t(std::min<unsigned>(8,unsigned(text.size())))),timeout(std::uint8_t(frames)){
        if(timeout>120)throw std::runtime_error("InputCommand timeout exceeds history capacity");
        for(unsigned i=0;i<length;++i){forward[i]=std::uint16_t(code(text[i],true));backward[i]=std::uint16_t(code(text[i],false));}
    }
    static unsigned button(unsigned sample){for(unsigned i=0;i<6;++i)if(sample&(16u<<i))return i+1;return 0;}
    unsigned match(bool facing_forward,const std::uint16_t* history)const{
        const auto& sequence=facing_forward?forward:backward;unsigned part=0,want=sequence[0];
        for(unsigned i=120-timeout;i<120;++i){const unsigned word=history[i],edges=word&0x3f0;
            if(want==11){if(!(word&8))continue;}
            else if(want<16){
                if((word&15)!=want){if(edges){part=0;want=sequence[0];}continue;}
                if(++part==length)return 1;want=sequence[part];
                if(want>=16 && part+1==length){if(want==0x3f0){if(edges)return button(word);}else if(edges==want)return 1;}
                continue;
            }else if(want==0x3f0){
                if(!edges)continue;if(++part==length)return button(word);want=sequence[part];continue;
            }else if(edges!=want)continue;
            if(++part==length)return 1;want=sequence[part];
        }
        return 0;
    }
};
struct NativeInputCommand {
    std::shared_ptr<NativePlayerInput> device;
    unsigned pulse_length=3;
    std::array<int,6> pulses={};
    std::array<std::uint16_t,240> history={};
    unsigned cursor=0;
    std::vector<std::uint8_t> results;
    explicit NativeInputCommand(size_t patterns):results(patterns,0){}
    void clear(){pulses.fill(0);history.fill(0);} // Retail Clear retains cursor and cached Check values.
    void update(int direction,const std::vector<NativeCommandPattern>& patterns){
        if(!device)throw std::runtime_error("InputCommand requires a bound device");
        if(results.size()<patterns.size())throw std::runtime_error("InputCommand patterns registered after instance construction");
        const auto& data=device->data;
        unsigned word=(data.held[0]<0?1:data.held[0]>0?2:0)|(data.held[1]<0?4:data.held[1]>0?8:0);
        for(unsigned i=0;i<6;++i){if(data.held[2+i]==1){word|=16u<<i;pulses[i]=int(pulse_length);}if(pulses[i])pulses[i]=int(unsigned(pulses[i])-1);}
        history[cursor]=history[cursor+120]=std::uint16_t(word);cursor=(cursor+1)%120;
        for(size_t i=0;i<patterns.size();++i)results[i]=std::uint8_t(patterns[i].match(direction>0,history.data()+cursor));
    }
    unsigned check(int id)const{return id>=0 && unsigned(id)<results.size()?results[id]:0;}
};
}
#endif
