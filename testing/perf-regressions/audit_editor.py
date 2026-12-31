from common import check, section, ROOT

align = 'plugins/align/src/Align.cpp'
check('Align prepares complete replacement, keeps source on failure and rolls back edits',r'''
#include <cassert>
#include <climits>
#include <cstring>
#include <string>
#include <vector>
#include <stdexcept>
#define _T(x) L##x
using TCHAR=wchar_t;
enum {ECTL_GETINFO, ECTL_GETSTRING, ECTL_SETSTRING, ECTL_SETPOSITION, ECTL_UNDOREDO,
      ECTL_INSERTSTRING, ECTL_DELETESTRING, BTYPE_STREAM, EUR_BEGIN, EUR_END, EUR_UNDO};
struct EditorSetString {const wchar_t* StringText;int StringNumber,StringLength;};
struct EditorGetString : EditorSetString {int SelStart,SelEnd;};
struct EditorInfo {int BlockType=BTYPE_STREAM,TotalLines,BlockStartLine=0,CurPos=0,CurLine=0,TabSize=4;};
struct EditorSetPosition {int CurLine,CurPos;};
struct EditorUndoRedo {int Command;};
struct Editor {
    int pos=0,fail=0,begins=0;
    std::vector<std::wstring> lines,backup;
    bool EditorControl(int cmd,void* data){
        if(cmd==ECTL_GETINFO){static_cast<EditorInfo*>(data)->TotalLines=lines.size();return true;}
        if(cmd==ECTL_GETSTRING){
            auto& g=*static_cast<EditorGetString*>(data);
            if(fail==1 && g.StringNumber==1)throw std::bad_alloc();
            auto& s=lines.at(g.StringNumber);
            g.StringText=s.data();g.StringLength=s.size();g.SelStart=0;g.SelEnd=-1;return true;
        }
        if(cmd==ECTL_UNDOREDO){
            auto op=static_cast<EditorUndoRedo*>(data)->Command;
            if(op==EUR_BEGIN){++begins;backup=lines;}
            if(op==EUR_UNDO)lines=backup;
        }
        if(cmd==ECTL_SETPOSITION)pos=static_cast<EditorSetPosition*>(data)->CurLine;
        if(cmd==ECTL_INSERTSTRING)lines.insert(lines.begin()+pos,L"");
        if(cmd==ECTL_DELETESTRING)lines.erase(lines.begin()+pos);
        if(cmd==ECTL_SETSTRING){
            auto& s=*static_cast<EditorSetString*>(data);
            if(fail==2 && s.StringNumber==1)return false;
            lines.at(s.StringNumber).assign(s.StringText,s.StringLength);
        }
        return true;
    }
} Info;
''' + section(align,'using Line =', 'SHAREDSYMBOL int WINAPI EXP_NAME(GetMinFarVersion)')
    + section(align,'static void ReplaceBlock(', 'void JustifyBlock(int RightMargin)\n{') + r'''
int main(){
    Info.lines={L"\tone two", L"    three four"};
    const auto old=Info.lines;
    Info.fail=1;ReformatBlock(10,0,1);assert(!Info.begins && old==Info.lines);
    Info.fail=2;ReformatBlock(10,0,1);assert(Info.begins==1 && old==Info.lines);
    Info.fail=0;ReformatBlock(10,0,1);assert(Info.lines.size()==4 && Info.lines[2]==L"    three");
    ReformatBlock(80,0,0); assert(Info.lines==std::vector<Line>{L"    one two three four"});
    Line line=L"a b c";JustifyLine(line,10); assert(line==L"a    b   c");
}
''')

syntax=(ROOT / 'far2l/src/macro/syntax.cpp').read_text()
growth=[part.split('CurMacro_Buffer = grown;',1)[0] for part in syntax.split('auto *grown = (DWORD *)realloc(CurMacro_Buffer,')[1:]]
assert len(growth)==2
check('Macro allocation failure releases both buffers at both growth sites',r'''
#include <cassert>
#include <cstdlib>
#include <initializer_list>
using DWORD=unsigned;
#define FALSE 0
int freed=0;
void release(void* ptr){assert(ptr);free(ptr);++freed;}
#define free release
#define realloc(...) nullptr
''' + ''.join('''
bool test%d(DWORD*& CurMacroBuffer, int& CurMacroBufferSize) {
    auto CurMacro_Buffer=CurMacroBuffer;
    auto dwExprBuff=malloc(16);
    int Size=1,SizeVarName=0;
    auto *grown = (DWORD *)realloc(CurMacro_Buffer,''' % i + body + 'return true;\n}\n' for i, body in enumerate(growth)) + r'''
int main(){
    for(auto fn:{test0,test1}){
        auto ptr=(DWORD*)malloc(16);int len=1;freed=0;
        assert(!fn(ptr,len) && !ptr && !len && freed==2);
    }
}
''')

check('Hexitor partial writes, failed writes, target and retry dialog',r'''
#include <cassert>
#include <cstdint>
#include <map>
#include <vector>
#include <string>
using namespace std;
using UINT64=uint64_t;using DWORD=unsigned;using BYTE=unsigned char;
enum {INVALID_HANDLE_VALUE=-1,ERROR_SUCCESS=0,NO_ERROR=0,ERROR_WRITE_FAULT=5,ERROR_CANCELLED=6,
      FMSG_WARNING=8,FMSG_MB_YESNO=16,FMSG_ERRORTYPE=32,FMSG_MB_RETRYCANCEL=64};
int attempts=0, failure=0, seeks=0, calls=0, last=0;
struct ApprovedDestination {int version=0;};
static int version = 0, approvals = 0;
static int sudoAttempts = 0;
static bool sudoActive = false;
struct SudoClientRegion {
    SudoClientRegion(){assert(!sudoActive);sudoActive=true;++sudoAttempts;}
    ~SudoClientRegion(){sudoActive=false;}
};
static bool denyRetryReplacement = false;
vector<BYTE> bytes;
int GetLastError(){return 42;}
void SetLastError(int err){last=err;}
bool WriteFile(int,const BYTE* data,DWORD n,DWORD* done,void*){
    ++calls;
    if(failure && calls==2)return failure==1;
    *done=min(n,3u);bytes.insert(bytes.end(),data,data+*done);
    return true;
}
struct file{
    int _handle=0;bool _rw_mode=true;
    DWORD set_position(UINT64){++seeks;return 0;}
    DWORD save(const map<UINT64,BYTE>&);
    static bool file_exist(const wchar_t*, ApprovedDestination& observed){
        assert(sudoActive && sudoAttempts==version+1);
        observed.version=++version;
        return true;
    }
    const wchar_t* name(){return L"old";}
    int size(){return 2;}
    int save_as(const wchar_t*,int,void(*)(),void*,const ApprovedDestination *approved){
        assert(sudoActive && sudoAttempts==version);
        assert(approved && approved->version==version && approvals==attempts+1);
        return ++attempts==1 ? failure:0;
    }
};
#define I18N(x) L"x"
int dialogs=0;
int msg_box(int flags,const wchar_t** msg){
    assert(wstring(msg[2])==L"new");++dialogs;
    if(flags&FMSG_ERRORTYPE)assert(last==failure);
    else if (++approvals==2 && denyRetryReplacement) return 1;
    return 0;
}
struct progress{progress(const wchar_t*,int,int){}};
struct editor{static void copy_progress_routine(){}};
''' + section('plugins/hexitor/src/file.cpp','DWORD file::save(', 'DWORD file::save_as(') + r'''
void dialog(){
    const wchar_t* new_file_name=L"new";file _file;int _upd_data=0;
''' + section('plugins/hexitor/src/editor.cpp','void editor::save_as()', '_upd_data.clear();').split('return;',1)[1] + r'''
}
int main(){
    map<UINT64,BYTE> changes={{0,1},{1,2},{2,3},{3,4},{4,5},{5,6},{11,7}};
    file f;assert(!f.save(changes) && calls==3 && seeks==2 && bytes==vector<BYTE>({1,2,3,4,5,6,7}));
    failure=1;calls=0;assert(f.save(changes)==ERROR_WRITE_FAULT);
    failure=2;calls=0;assert(f.save(changes)==42);
    failure=42;dialog();assert(dialogs==3 && approvals==2 && attempts==2);
    denyRetryReplacement=true;attempts=dialogs=approvals=0;
    dialog();assert(dialogs==3 && approvals==2 && attempts==1);
    failure=ERROR_CANCELLED;attempts=dialogs=approvals=0;
    dialog();assert(dialogs==1 && approvals==1 && attempts==1);
    assert(!sudoActive && sudoAttempts==version);
}
''')
