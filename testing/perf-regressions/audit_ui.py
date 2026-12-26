from common import check, section, ROOT

tty='WinPort/src/Backend/TTY/TTYInput.cpp'
check('TTY consumes long runs once and carries split UTF-8 to the next read',r'''
#include <cassert>
#include <string>
#include <vector>
#include "WinPort/WinCompat.h"
#define TTY_PARSED_PLAINCHARS size_t(-2)
#define TTY_PARSED_BADSEQUENCE size_t(-1)
#define TTY_PARSED_WANTMORE size_t(0)
#define CONV_NEED_MORE_SRC 1
struct Handler {void OnInspectKeyEvent(KEY_EVENT_RECORD& e){e.wVirtualKeyCode=27;}};
struct Console {int events=0;void Enqueue(INPUT_RECORD*,int){++events;}} console;
auto g_winport_con_in=&console;
int MB2Wide_Unescaped(const char* data,size_t& n,wchar_t& wc,bool){
    if(*data=='x'){wc=L'x';n=1;return 0;}
    if(n<2)return 1;
    n=2;wc=L'я';return 0;
}
struct TTYInput {
    std::vector<char> _buf;
    Handler* _handler=nullptr;
    struct Parser {
        size_t Parse(const char* p,size_t,bool){
            if(*p=='!')return TTY_PARSED_BADSEQUENCE;
            return *p==27?0:TTY_PARSED_PLAINCHARS;
        }
        void ParseWinDoubleBuffer(bool){}
    } _parser;
    std::wstring out;
    void PostCharEvent(wchar_t wc){out+=wc;}
    void OnBufUpdated(bool);
    size_t BufTryDecodeUTF8(size_t);
};
''' + section(tty,'size_t TTYInput::BufTryDecodeUTF8(', 'void TTYInput::OnInput(') + r'''
int main(){
    TTYInput input;Handler handler;input._handler=&handler;
    input._buf.assign(200000,'x');
    input._buf.insert(input._buf.end(),{'!',27,char(0xd1)});
    input.OnBufUpdated(false);
    assert(input.out.size()==200000 && input._buf.size()==1 && console.events==2);
    input._buf.push_back(char(0x8f));input.OnBufUpdated(true);
    assert(input.out.back()==L'я' && input._buf.empty());
}
''')

check('Tree positions, asterisk packing, Linux UID and menu key order',r'''
#include <algorithm>
#include <cassert>
#include <memory>
#include <string>
#include <set>
#include <vector>
struct TreeItem{int strName;};
int apiGetFileAttributes(int i){return i%2 ? 0:-1;}
#define INVALID_FILE_ATTRIBUTES -1
void tree(int TreeCount){
    std::vector<std::unique_ptr<TreeItem>> ListData;
    for(int i=0;i<TreeCount;++i)ListData.emplace_back(new TreeItem{i});
    int CurFile=TreeCount-1,CurTopFile=0,WorkDir=TreeCount/2;
    int original=TreeCount;
''' + section('far2l/src/panels/treelist.cpp','\t\tint kept = 0;\n\t\tfor (int i = 0; i < TreeCount;', '\t\t\tVisibleDirty = true;') + r'''
    }
    assert(TreeCount==original/2 && CurFile==(TreeCount?TreeCount-1:0) && CurTopFile==0 && WorkDir==original/4);
    for(int i=0;i<TreeCount;++i)assert(ListData[i]->strName==2*i+1);
}
std::wstring pack(std::wstring text,bool PackAsterisks=true){
    struct {wchar_t* Str;} item{text.data()};
    int Length=text.size();
''' + section('far2l/src/mix/udlist.cpp','if (PackAsterisks) {','if (AddAsterisk &&') + r'''
    return text.substr(0,Length);
}
const char* OwnerNameByID(unsigned long n){return n==1234?"valid":"wrong";}
std::string user(const std::string& proc_status){
    std::string uid_name;
''' + section('far2l/src/plist.cpp','const size_t uid = proc_status.compare(', '\n\t\t/*') + r'''
    return uid_name;
}
struct Name {const wchar_t* name; const wchar_t* CPtr(){return name;}};
struct MenuItemEx{ Name strName;int PrefixLen=0,ShowPos=0,AmpPos=0;};
struct UsedChars {std::set<wchar_t> used;bool Set(wchar_t c){return used.insert(c).second;}};
struct Flags {bool Check(int){return false;}} VMFlags;
int HiFindRealPos(Name,int,bool){return 0;}
bool CheckFlags(int){return false;}
#define VMENU_SHOWAMPERSAND 1
int main(){
    tree(10000);tree(1);
    assert(pack(L"**ab***c**")==L"*ab*c*" && pack(std::wstring(50000,L'*'))==L"*");
    assert(pack(L"***",false)==L"***");
    assert(user("Uid:\t1234 1 1")=="valid" && user("FooUid: 2\nUid: 1234\n")=="valid" && user("Uid: ?").empty());
    MenuItemEx a{{L"&a"}},b{{L"&a again"}},c{{L"&c"}},d{{L"none"}};
    std::vector<MenuItemEx*> ShuffledItem{&a,&b,&c,&d};UsedChars Used;
''' + section('far2l/src/vmenu.cpp','size_t pending = 0;', '// Two attempts:') + r'''
    assert(ShuffledItem.size()==2 && ShuffledItem[0]==&b && ShuffledItem[1]==&d && a.AmpPos==0 && c.AmpPos==0);
}
''')

check('Shared plugin calls, clipboard data, history parsing and transfer labels',r'''
#include <cassert>
#include <cstring>
#include <cstdlib>
#include <vector>
#include <string>
#include <FormatFileInfo.h>
using BOOL=int;using INT_PTR=long;using HANDLE=void*;using UINT=unsigned;
#include "far2l/src/plug/ExecuteStruct.hpp"
#define CF_UNICODETEXT 1
#define WINPORT(name) name
void* ClipboardAlloc(size_t n){return malloc(n);}
void MB2Wide(const char* p,size_t n,std::wstring& result){result.assign(p,p+n);}
#include "WinPort/src/Backend/ClipboardPayload.hpp"
struct FARString:std::wstring{
    using std::wstring::wstring;
    using std::wstring::operator=;
    template<class T>bool Pos(size_t& pos,T pattern,size_t start=0){
        auto result=find(pattern,start);if(result==npos)return false;pos=result;return true;
    }
    FARString SubStr(size_t p,size_t n){FARString r;r=substr(p,n);return r;}
    bool operator==(wchar_t c)const{return size()==1 && at(0)==c;}
};
void UnEscapeSpace(FARString& s){auto p=s.find(L"\\ ");if(p!=s.npos)s.erase(p,1);}
''' + section('far2l/src/hist/history.cpp','static void MakeCommandLocation(', 'int History::ProcessMenu(') + r'''
int main(){
    FARString out,cmd=L"./some\\ file arg";MakeCommandLocation(out,L"dir",cmd);
    assert(!out.compare(L"dir\nsome file"));
    cmd=L"plain";MakeCommandLocation(out,L"/",cmd);assert(!out.compare(L"/\nplain"));
    ExecuteStruct state{};state.bUnloaded=true;EXECUTE_FUNCTION_EX(42,state);
    assert(state.nResult==42 && !state.bUnloaded);
    EXECUTE_FUNCTION((void)0,state);assert(!state.nResult && !state.nDefaultResult);
    auto p=ClipboardPayload(1,{'A','B',0,0});assert(!wcscmp((wchar_t*)p,L"AB"));free(p);
    p=ClipboardPayload(0,{'A',0,'B'});assert(!memcmp(p,"A\0B",3));free(p);
    p=ClipboardPayload(0,{});assert(p);free(p);
    auto text=FormatFileInfo(L"Label",UINT64_MAX,0);
    assert(text.size()==42 && text.find(L"18446744073709551615")==22);
    assert(FormatFileInfo(L"Test",1,1000000000).size()==62);
}
''')

check('Editor block shift and Esc routing',r'''
#include <cassert>
#include <string>
#include <cwctype>
struct Sel{int Start=0,End=-1;};
struct Edit {
    Edit* m_next=nullptr;Sel sel;std::wstring text;int cursor=0;
    Sel GetSelection(){return sel;}
    void GetString(std::wstring& s){s=text;}
    const wchar_t* GetEOL(){return L"";}
    int GetCurPos(){return cursor;}void SetCurPos(int pos){cursor=pos;}
    void SetBinaryString(const wchar_t* p,size_t n){text.assign(p,n);}
    void Select(int s,int e){sel={s,e};}
};
enum {UNDO_BEGIN,UNDO_END,UNDO_EDIT,KEY_ESC,FALSE=0,TRUE=1};
struct Editor {
    Edit line;Edit *BlockStart=nullptr,*CurLine=&line;
    bool VBlockStart=false,vertical=false;
    int BlockStartLine=0,NumLine=0;
    std::wstring strTmp;
    struct {int TabSize=4;}EdOpt;
    void VBlockShift(bool left){vertical=left;}
    bool IsSpace(wchar_t ch){return iswspace(ch);}
    void AddUndoData(int,int=0,int=0,Edit* =nullptr){}
    void TextChanged(int){}
    void ShiftBlock(bool);void BlockLeft();void BlockRight();
};
''' + section('far2l/src/editor.cpp','void Editor::BlockLeft()', 'void Editor::DeleteVBlock(') + r'''
struct Cmd {
    std::wstring m_multilineLines;
    struct {void SetString(const wchar_t*,bool){}} CmdStr;
    struct {bool CmdHistoryRule=true;} Opt;
    struct History{int resets=0;void ResetPosition(){++resets;}} hist;
    struct Controller{History* CmdHistory;} ctrl{&hist},*CtrlObject=&ctrl;
    void SetString(const wchar_t*){} void Show(){} void ClearMultilineState(){m_multilineLines.clear();}
    bool escape(){switch(KEY_ESC){
''' + section('far2l/src/cmdline.cpp','case KEY_ESC:', 'case KEY_CTRLU:') + r'''
    }return false;}
};
int main(){
    Editor e;e.line.text=L"x";e.BlockRight();assert(e.line.text==L" x");
    e.BlockLeft();assert(e.line.text==L"x");
    e.BlockStart=&e.line;e.line.text=L"\tx";e.line.sel={1,3};e.BlockLeft();
    assert(e.line.text==L"   x" && e.line.sel.Start==0 && e.line.sel.End==2);
    e.VBlockStart=true;e.BlockLeft();assert(e.vertical);e.BlockRight();assert(!e.vertical);
    Cmd cmd;cmd.m_multilineLines=L"a";assert(cmd.escape() && !cmd.hist.resets);
    assert(cmd.escape() && cmd.hist.resets==1);
}
''')
