#include "native_text_input.h"
#include <imm.h>
#include <algorithm>
#include <cstring>
#include <stdexcept>
#pragma comment(lib,"imm32.lib")
#pragma comment(lib,"user32.lib")

namespace NativeTextInputVM {
namespace {
Snapshot value;
HWND nativeWindow=nullptr;
HIMC ownedContext=nullptr,previousContext=nullptr;
unsigned char keys[256]={};
bool composing=false;
std::string allowed;
wchar_t highSurrogate=0;

// Retail 57dc10/57de00 treat 81..9f and e0..ff as lead bytes.
bool lead(unsigned char c){return (c>=0x81 && c<=0x9f) || c>=0xe0;}
unsigned next(unsigned at) {
    if(at>=value.text.size())return unsigned(value.text.size());
    return (std::min)(unsigned(value.text.size()),at+(lead(static_cast<unsigned char>(value.text[at]))?2u:1u));
}
unsigned boundary(int requested) {
    if(requested<=0)return 0;
    unsigned limit=(std::min)(unsigned(requested),unsigned(value.text.size())),at=0;
    while(at<limit){unsigned end=next(at);if(end>limit)break;at=end;}
    return at;
}
unsigned previous(unsigned at) {
    unsigned before=0,p=0;
    while(p<at){before=p;p=next(p);}
    return before;
}
std::string cp932(const std::wstring& wide) {
    if(wide.empty())return {};
    int count=WideCharToMultiByte(932,0,wide.data(),int(wide.size()),nullptr,0,nullptr,nullptr);
    if(count<=0)throw std::runtime_error("cannot convert native IME text to CP932");
    std::string bytes(size_t(count),'\0');
    WideCharToMultiByte(932,0,wide.data(),int(wide.size()),&bytes[0],count,nullptr,nullptr);
    return bytes;
}
void insert(const std::string& bytes) {
    if(bytes.empty())return;
    value.cursor=boundary(int(value.cursor));
    if(!allowed.empty()) {
        // The original BeginIME optional restriction filters WM_CHAR bytes.
        for(unsigned char c:bytes)if(allowed.find(char(c))==std::string::npos)return;
    }
    value.text.insert(value.cursor,bytes);value.cursor+=unsigned(bytes.size());
}
void clear_composition() {value.composition.clear();value.attr.clear();composing=false;}
HIMC context(HWND window) {return window?ImmGetContext(window):nullptr;}
void begin(bool enable,const char* restriction) {
    if(value.active)return; // Original BeginIME leaves an existing session intact.
    allowed=restriction?restriction:"";
    clear_composition();value.finished=false;value.active=true;highSurrogate=0;
    HIMC imc=context(nativeWindow);
    if(imc){if(!enable)ImmSetOpenStatus(imc,FALSE);ImmReleaseContext(nativeWindow,imc);}
}
void end() {
    HIMC imc=context(nativeWindow);
    if(imc) {
        ImmNotifyIME(imc,NI_COMPOSITIONSTR,CPS_CANCEL,0);
        ImmSetOpenStatus(imc,FALSE);ImmReleaseContext(nativeWindow,imc);
    }
    value.active=false;clear_composition();highSurrogate=0;
    // Retail EndIME does not clear the sticky finished flag or committed text.
}
bool wide_string(HIMC imc,DWORD kind,std::wstring& out) {
    LONG bytes=ImmGetCompositionStringW(imc,kind,nullptr,0);
    if(bytes<0 || bytes%sizeof(wchar_t))return false;
    out.resize(size_t(bytes)/sizeof(wchar_t));
    if(bytes && ImmGetCompositionStringW(imc,kind,&out[0],DWORD(bytes))!=bytes)return false;
    return true;
}
void update_composition(HIMC imc,LPARAM flags) {
    if(flags&GCS_RESULTSTR) {
        std::wstring result;
        if(wide_string(imc,GCS_RESULTSTR,result))insert(cp932(result));
        clear_composition();
        // Committing an IME candidate is not accepting the enclosing dialog.
    }
    if(flags&(GCS_COMPSTR|GCS_COMPATTR)) {
        std::wstring composition;
        if(!wide_string(imc,GCS_COMPSTR,composition))return;
        value.composition=cp932(composition);value.attr.clear();
        LONG size=ImmGetCompositionStringW(imc,GCS_COMPATTR,nullptr,0);
        std::vector<unsigned char> attributes(size>0?size_t(size):0);
        if(size>0 && ImmGetCompositionStringW(imc,GCS_COMPATTR,attributes.data(),DWORD(size))!=size)
            attributes.clear();
        // IMM Unicode attributes are per UTF-16 unit; retail script strings
        // and attribute entries are bytes. Expand each attribute to CP932.
        for(unsigned i=0;i<composition.size();++i) {
            std::wstring character(1,composition[i]);
            if(composition[i]>=0xd800 && composition[i]<=0xdbff && i+1<composition.size())
                character.push_back(composition[++i]);
            const signed char attr=i<attributes.size()?signed char(attributes[i]):0;
            const std::string encoded=cp932(character);
            value.attr.insert(value.attr.end(),encoded.size(),attr);
        }
        composing=!composition.empty();
    }
    if(flags==0)clear_composition(); // IMM cancellation, not dialog completion.
}
void field(HSQUIRRELVM vm,const char* name,const std::string& bytes) {
    sq_pushstring(vm,name,-1);sq_pushstring(vm,bytes.data(),SQInteger(bytes.size()));sq_newslot(vm,2,SQFalse);
}
SQInteger set_text(HSQUIRRELVM vm) {
    const char* text=nullptr;
    if(SQ_FAILED(sq_getstring(vm,2,&text)))return sq_throwerror(vm,"SetIMEText requires a byte string");
    value.text=text;value.cursor=boundary(int(value.cursor));return 0;
}
SQInteger set_cursor(HSQUIRRELVM vm) {
    SQInteger at=0;if(SQ_FAILED(sq_getinteger(vm,2,&at)))return sq_throwerror(vm,"SetIMECursor requires a byte offset");
    value.cursor=boundary(at);return 0;
}
SQInteger begin_ime(HSQUIRRELVM vm) {
    SQBool enable=SQTrue;const char* restriction=nullptr;
    if(sq_gettop(vm)>=2 && SQ_FAILED(sq_getbool(vm,2,&enable)))return sq_throwerror(vm,"BeginIME mode must be boolean");
    if(sq_gettop(vm)>=3 && sq_gettype(vm,3)!=OT_NULL && SQ_FAILED(sq_getstring(vm,3,&restriction)))
        return sq_throwerror(vm,"BeginIME restriction must be a byte string");
    begin(enable!=SQFalse,restriction);return 0;
}
SQInteger end_ime(HSQUIRRELVM){end();return 0;}
SQInteger get_state(HSQUIRRELVM vm) {
    if(sq_gettype(vm,2)!=OT_TABLE)return sq_throwerror(vm,"GetIMEState requires a table");
    field(vm,"text",value.text);field(vm,"composition",value.composition);
    sq_pushstring(vm,"cursor",-1);sq_pushinteger(vm,value.cursor);sq_newslot(vm,2,SQFalse);
    sq_pushstring(vm,"attr",-1);sq_newarray(vm,0);
    for(signed char attr:value.attr){sq_pushinteger(vm,attr);sq_arrayappend(vm,-2);}
    sq_newslot(vm,2,SQFalse);return 0;
}
SQInteger finished(HSQUIRRELVM vm){sq_pushbool(vm,value.finished?SQTrue:SQFalse);return 1;}
SQInteger key_down(HSQUIRRELVM vm) {
    SQInteger scan=0;if(SQ_FAILED(sq_getinteger(vm,2,&scan)))return sq_throwerror(vm,"IsKeyDown requires a DirectInput scan code");
    sq_pushbool(vm,scan>=0 && scan<256 && (keys[scan]&128)?SQTrue:SQFalse);return 1;
}
SQInteger clipboard(HSQUIRRELVM vm) {
    std::string bytes;
    // Retail 4493d0 reads CF_TEXT, not CF_UNICODETEXT. Do not rewrite or
    // proactively sample the user's clipboard as part of frame processing.
    if(OpenClipboard(nullptr)) {
        HANDLE data=GetClipboardData(CF_TEXT);
        if(data) {
            const char* text=static_cast<const char*>(GlobalLock(data));
            if(text) {
                SIZE_T limit=GlobalSize(data),length=0;
                while(length<limit && text[length])++length;
                bytes.assign(text,length);GlobalUnlock(data);
            }
        }
        CloseClipboard();
    }
    sq_pushstring(vm,bytes.data(),SQInteger(bytes.size()));return 1;
}
void method(HSQUIRRELVM vm,const char* name,SQFUNCTION callback) {
    sq_pushstring(vm,name,-1);sq_newclosure(vm,callback,0);sq_newslot(vm,-3,SQFalse);
}
}

void register_api(HSQUIRRELVM vm) {
    sq_pushroottable(vm);sq_pushstring(vm,"NativeTextInputHost",-1);sq_newtable(vm);
    method(vm,"SetIMEText",set_text);method(vm,"SetIMECursor",set_cursor);
    method(vm,"BeginIME",begin_ime);method(vm,"EndIME",end_ime);method(vm,"GetIMEState",get_state);
    method(vm,"IsFinishedIME",finished);method(vm,"IsKeyDown",key_down);method(vm,"GetClipboardString",clipboard);
    sq_newslot(vm,-3,SQFalse);sq_pop(vm,1);
}
void set_window(void* window) {
    HWND nextWindow=static_cast<HWND>(window);
    if(nextWindow==nativeWindow)return;
    end();
    if(ownedContext) {
        if(IsWindow(nativeWindow))ImmAssociateContext(nativeWindow,previousContext);
        ImmDestroyContext(ownedContext);ownedContext=previousContext=nullptr;
    }
    nativeWindow=nextWindow;
    if(nativeWindow) {
        HIMC existing=context(nativeWindow);
        if(existing)ImmReleaseContext(nativeWindow,existing);
        else {
            ownedContext=ImmCreateContext();
            if(ownedContext)previousContext=ImmAssociateContext(nativeWindow,ownedContext);
        }
    }
}
void set_keys(const unsigned char* input){if(input)std::memcpy(keys,input,sizeof keys);else std::memset(keys,0,sizeof keys);}
Snapshot snapshot(){return value;}
void reset(){end();value=Snapshot();set_keys(nullptr);}
void terminate(){set_window(nullptr);reset();}
bool handle_message(HWND window,UINT message,WPARAM wparam,LPARAM lparam,LRESULT* result) {
    if(!value.active || window!=nativeWindow)return false;
    auto consume=[&](){if(result)*result=0;return true;};
    switch(message) {
    case WM_IME_STARTCOMPOSITION:
        clear_composition();composing=true;return consume();
    case WM_IME_ENDCOMPOSITION:
        clear_composition();return consume();
    case WM_IME_COMPOSITION: {
        HIMC imc=context(window);
        if(imc) {
            try{update_composition(imc,lparam);}catch(const std::exception&){ImmReleaseContext(window,imc);return false;}
            ImmReleaseContext(window,imc);
        }
        return consume();
    }
    case WM_IME_SETCONTEXT:
        // The original scripts draw composition text; keep native candidate
        // windows while suppressing the default duplicate composition line.
        if(result)*result=DefWindowProcW(window,message,wparam,lparam&~ISC_SHOWUICOMPOSITIONWINDOW);
        return true;
    case WM_IME_CHAR:
        return consume(); // GCS_RESULTSTR already committed the actual string.
    case WM_KEYDOWN:
        // Retail 57e080 has no composition guard on delivered key messages.
        // Candidate confirmation only raises finished if Enter/Escape itself
        // reaches this window; GCS_RESULTSTR and IME_END never raise it.
        switch(wparam) {
        case VK_RETURN:case VK_SEPARATOR:value.finished=true;return consume();
        case VK_LEFT:value.cursor=previous(value.cursor);return consume();
        case VK_RIGHT:value.cursor=next(value.cursor);return consume();
        case VK_BACK:
            if(value.cursor){unsigned before=previous(value.cursor);value.text.erase(before,value.cursor-before);value.cursor=before;}
            return consume();
        case VK_DELETE:
            value.text.erase(value.cursor,next(value.cursor)-value.cursor);return consume();
        default:return false;
        }
    case WM_CHAR:
        if(wparam==VK_RETURN || wparam==VK_ESCAPE){value.finished=true;return consume();}
        if(wparam==VK_BACK || wparam==VK_TAB)return consume();
        if(composing)return consume();
        if(IsWindowUnicode(window)) {
            wchar_t unit=wchar_t(wparam);
            if(unit>=0xd800 && unit<=0xdbff){highSurrogate=unit;return consume();}
            std::wstring character;
            if(highSurrogate){if(unit>=0xdc00 && unit<=0xdfff)character.push_back(highSurrogate);highSurrogate=0;}
            character.push_back(unit);insert(cp932(character));
        }
        else {
            // An ANSI window delivers its active-codepage bytes. TH155's
            // prepared script/font boundary uses those bytes as CP932.
            const char byte=char(wparam);insert(std::string(1,byte));
        }
        return consume();
    default:return false;
    }
}
}
