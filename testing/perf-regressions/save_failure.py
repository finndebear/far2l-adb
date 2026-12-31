from common import ROOT, check, section

modified = section('far2l/src/fileedit.cpp', '\tif (RetCode == SAVEFILE_SUCCESS) {\n\t\tm_editor->TextChanged(0);', '\tif (GetDynamicallyBorn())')

editor = section('far2l/src/fileedit.cpp', '\t\t\tContentMeasurer cm;', '\t\t} catch (DWORD ErrorCode)')
descriptions = section('far2l/src/dizlist.cpp', '\tSaveDestination destination;\n\tbool AnyError', 'bool DizList::AddDizText(')
check('Editor Save As and descriptions keep originals on open, write and close failures', r'''
#include "far2l/src/CopyDestination.hpp"
#include <cassert>
#include <fstream>
#include <memory>
#include <vector>
#include <filesystem>
#include <iterator>
#include <cstring>

void RandomStringAppend(std::string &name,size_t,size_t,unsigned){static int n=0;name+=std::to_string(++n);}
std::string InMyTemp(const char*){return ".";}
void FDScope::CheckedClose(){if(Valid())close(Detach());}
int RenameNoReplaceAt(int,const char*,int,const char*){errno=ENOSYS;return -1;}
int sdc_stat(const char *p,struct stat *s){return stat(p,s);}
int sdc_open(const char* p,int flags,...){return open(p,flags);}
int sdc_chown(const char* p,uid_t u,gid_t g){return chown(p,u,g);}
int sdc_fchmod(int fd,mode_t mode){return fchmod(fd,mode);}
int sdc_futimens(int fd,const timespec times[2]){return futimens(fd,times);}
FDScope::~FDScope(){if(Valid()) close(Detach());}
int sdc_lstat(const char* p,struct stat* s){return lstat(p,s);}
int sdc_unlink(const char* p){return unlink(p);}
int sdc_rmdir(const char* p){return rmdir(p);}
int sdc_mkdir(const char* p,mode_t mode){return mkdir(p,mode);}
int sdc_chmod(const char* p,mode_t mode){return chmod(p,mode);}
int sdc_rename(const char* a,const char* b){return rename(a,b);}
int sdc_link(const char* a,const char* b){return link(a,b);}
char* sdc_realpath(const char* p,char* out){return realpath(p,out);}
ssize_t sdc_readlink(const char *p,char *out,size_t size){return readlink(p,out,size);}
int RenameNoReplace(const char*,const char*){errno=ENOSYS;return -1;}

enum {OK,OPEN_FAIL,WRITE_FAIL,CLOSE_FAIL,TRUNCATE_FAIL,ENCODING_FAIL,FFILEEDIT_NEW,MSG_WARNING,MSG_ERRORTYPE,SIGN_UTF8};
int fault=OK;
struct FARString:std::wstring {
    using std::wstring::wstring;
    operator const wchar_t*() const{return c_str();}
    std::string GetMB() const{return {begin(),end()};}
};
std::wstring StrMB2Wide(const std::string& p){return {p.begin(),p.end()};}
#define WINPORT(name) name
DWORD GetLastError(){return EIO;}
struct File {
    int fd=-1;
    ~File(){if(fd>=0)close(fd);}
    bool AdoptLocalDescriptor(int f){fd=f;return fd>=0 && fault!=OPEN_FAIL;}
    bool Open(const FARString& path,DWORD,DWORD,void*,DWORD mode,DWORD=0){
        assert(mode==CREATE_NEW || mode==OPEN_ALWAYS);
        if(fault==OPEN_FAIL)return false;
        fd=open(path.GetMB().c_str(),O_WRONLY|O_CREAT|(mode==CREATE_NEW?O_EXCL:0),0644);
        return fd>=0;
    }
    bool SetEnd(){return fault!=TRUNCATE_FAIL && !ftruncate(fd,lseek(fd,0,SEEK_CUR));}
    bool Close(){int rc=close(fd);fd=-1;return rc==0 && fault!=CLOSE_FAIL;}
    bool AllocationRequire(int size){assert(size==3);return true;}
};
struct CachedWrite {
    File& f;
    CachedWrite(File& file):f(file){}
    bool Write(const void* buf,size_t n){return write(f.fd,buf,n)==(ssize_t)n;}
    bool Flush(){return fault!=WRITE_FAIL;}
};
struct ContentSaver:CachedWrite {
    using CachedWrite::CachedWrite;
    void Flush(){if(!CachedWrite::Flush()) throw DWORD(ENOSPC);}
};
struct ContentMeasurer {int MeasuredSize=0;};
int phases=0;
void SaveContent(const wchar_t*,ContentMeasurer* cm,int,int,int,int,int phase){assert(!phase);++phases;cm->MeasuredSize=3;}
void SaveContent(const wchar_t*,ContentSaver* cs,int,int,int,int,int phase){
    assert(phase==1);++phases;assert(cs->Write("new",3));
}
struct EcoString {static void sDebugPrintStats(const char*){}};
bool dirty=true;
bool save(bool NewFile,bool newDocument=true){
    enum {SAVEFILE_SUCCESS,SAVEFILE_ERROR};
    int RetCode=SAVEFILE_SUCCESS;
    struct State {void TextChanged(int n){dirty=n;}} state, *m_editor=&state;
    const wchar_t* Name=L"editor";
    int bSaveAs=1,TextFormat=0,codepage=0,AddSignature=0;
    struct {bool staged;bool Check(int){return staged;}} Flags{newDocument};
    try {
''' + editor + r'''
    } catch (DWORD) {RetCode=SAVEFILE_ERROR;}
''' + modified + r'''
    return RetCode==SAVEFILE_SUCCESS;
}
namespace Msg {enum{Error,CannotUpdateDiz,Ok};}
void Message(int,int,int,int,int){}
void apiSetFileAttributes(const FARString&,DWORD){}
bool apiDeleteFile(const FARString& path){return !unlink(path.GetMB().c_str());}
int WideCharToMultiByte(UINT,int,const wchar_t*,int,char* buf,int,void*,void*){
    if(fault==ENCODING_FAIL)return 0;
    if(buf)memcpy(buf,"new",4);
    return 4;
}
void DizRecordFailure(const struct stat&){}
bool DizWriteError(const FARString&,const std::string& = {}){return false;}
bool write_diz(bool deleted=false){
    FARString strDizFileName=L"desc";
    DWORD FileAttr=0;
    bool Modified=true,PartialWrite=false,RewriteVisible=false;struct stat PartialVersion{};
    std::vector<std::wstring> Changes;
    struct{struct{bool SaveInUTF=false,AnsiByDefault=false,SetHidden=false;} Diz;} Opt;
    struct{bool Deleted;int DizLength;const wchar_t* DizText;} DizData[]={{deleted,3,L"new"}};
    int DizCount=1;bool repair=false;
''' + descriptions + r'''
std::string read_file(const char* name){
    std::ifstream in(name);return {std::istreambuf_iterator<char>(in),{}};
}
int main(int argc,char** argv){
    assert(!chdir(argv[1]));
    std::ofstream("editor")<<"old editor";
    std::ofstream("desc")<<"old desc";
    assert(!chmod("editor",0600));
    for(int f:{OPEN_FAIL,WRITE_FAIL,CLOSE_FAIL,ENCODING_FAIL}){
        fault=f;
        if(f!=ENCODING_FAIL)assert(!save(false) && dirty);
        assert(!write_diz());
        assert(read_file("editor")=="old editor" && read_file("desc")=="old desc");
    }
    fault=TRUNCATE_FAIL;
    assert(!save(false) && dirty && read_file("editor")=="old editor");
    fault=OK;
    assert(!save(true) && read_file("editor")=="old editor");
    assert(save(false) && !dirty && read_file("editor")=="new");
    struct stat s{};
    assert(!stat("editor",&s) && (s.st_mode&0777)==0600);
    phases=0;
    assert(!unlink("editor") && save(true) && read_file("editor")=="new" && phases==1);
    assert(write_diz() && read_file("desc")=="new\r\n");
    assert(write_diz(true) && access("desc",F_OK)!=0);
    for (int failure:{TRUNCATE_FAIL,CLOSE_FAIL}){
        std::ofstream("editor")<<"longer original";
        dirty=true;fault=failure;phases=0;
        assert(!save(false,false) && dirty && phases==2);
        fault=OK;phases=0;
        assert(save(false,false) && !dirty && phases==2 && read_file("editor")=="new");
    }
    for(auto& child:std::filesystem::directory_iterator("."))
        assert(child.path().filename().string().find(".far2l-copy-")!=0);
}
''')

save_content = section('far2l/src/fileedit.cpp', 'void FileEditor::SaveContent(', 'struct ContentMeasurer')
writer = section('far2l/src/fileedit.hpp', '\tstruct BaseContentWriter', '\tFileEditor(FileHolderPtr')
signature = section('far2l/src/headers.hpp','#define SIGN_UTF16LE','#if (__WCHAR_MAX__')
conversion = (ROOT/'far2l/src/mix/WideCharToMultiByteBuffer.cpp').read_text()
check('Single-pass editor bytes, signatures, line endings and conversion failure', r'''
#include <cassert>
#include "WinPort/WinCompat.h"
#include "utils/src/WideMB.cpp"
#include "far2l/src/mix/WideCharToMultiByteBuffer.hpp"
#undef WINPORT
#define WINPORT(name) name
enum { FB_NO,FB_YES,RedrawTimeout=1000 };
namespace Msg {enum{EditTitle,EditSaving};}
DWORD GetTickCount(){return 0;}
#define StrLength wcslen
char MakeHexDigit(unsigned char n){return "0123456789abcdef"[n];}
void Panic(const char*,...) noexcept {std::abort();}
#define DOS_EOL_fmt L"\r\n"
bool fail=false;
int WideCharToMultiByte(UINT cp,int,const wchar_t* p,size_t n,char* out,size_t,void*,void*){
    assert(cp==CP_UTF16LE);
    if (out && fail) return 0;
    if(out) for (size_t i=0;i<n;++i){out[2*i]=p[i]&255;out[2*i+1]=p[i]>>8;}
    return int(2*n);
}
struct Edit {
    const wchar_t* text;const wchar_t* eol; Edit* m_next;
    void GetString(std::wstring& s,const wchar_t** end){s=text;*end=eol;}
    void SetEOL(const wchar_t* seq){eol=seq;}
    void Compact(){}
};
struct Editor {
    Edit* TopList;int NumLastLine=2;const wchar_t* GlobalEOL=L"\n";
    static void EditorShowMsg(int,int,const wchar_t*,int){}
};
struct FileEditor {
    Editor* m_editor;
    int m_AddSignature=FB_YES;
''' + writer + r'''
    void SaveContent(const wchar_t*,BaseContentWriter*,bool,int,UINT,bool,int);
};
struct Output:FileEditor::BaseContentWriter {
    std::string bytes;
    void Write(const void* data,size_t n) override {bytes.append(static_cast<const char*>(data),n);}
};
''' + signature + conversion[conversion.index('void WideCharToMultiByteBuffer::assign'):] + save_content + r'''
std::string encode(UINT cp,bool bom,int format,bool measure){
    Edit last{L"Z",L"",nullptr},first{L"Я",L"\r\n",&last};
    Editor doc{&first};FileEditor editor{&doc};Output out,pre;
    if(measure) editor.SaveContent(L"name",&pre,true,format,cp,bom,0);
    editor.SaveContent(L"name",&out,true,format,cp,bom,1);
    if(measure)assert(pre.bytes==out.bytes);
    return out.bytes;
}
int main(){
    for (UINT cp:{CP_UTF8,CP_UTF16LE,CP_UTF32LE})for(bool bom:{false,true})for(int format:{0,1}){
        auto result=encode(cp,bom,format,false);
        assert(result==encode(cp,bom,format,true));
        if(cp==CP_UTF8)
            assert(result==std::string(bom?"\xef\xbb\xbf":"")+"Я"+(format?"\n":"\r\n")+"Z");
        if(cp==CP_UTF16LE){
            std::u16string expected=bom?u"\ufeffЯ":u"Я"; expected+=format?u"\nZ":u"\r\nZ";
            assert(result==std::string(reinterpret_cast<const char*>(expected.data()),expected.size()*2));
        }
    }
    fail=true;
    try{encode(CP_UTF16LE,false,0,false);assert(false);}catch(DWORD e){assert(e==EILSEQ);}
}
''')
