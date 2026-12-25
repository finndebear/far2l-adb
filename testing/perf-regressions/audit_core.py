from common import ROOT, section, check

def tail(path, start):
    text = (ROOT / path).read_text()
    return text[text.index(start):]

check('Short writes and flush retries preserve byte order', r'''
#include <cassert>
#include <string>
#include <cstdlib>
#include <cstring>
#include <deque>
using DWORD=unsigned;using LPBYTE=unsigned char*;using LPCVOID=const void*;
struct File {
    std::string output;
    std::deque<int> counts;
    bool Write(LPCVOID data,DWORD n,DWORD *actual){
        int count=n;
        if(!counts.empty()){count=counts.front();counts.pop_front();}
        if(count<0)return false;
        output.append((const char*)data,*actual=count);return true;
    }
};
''' + tail('far2l/src/cache.hpp','class CachedWrite') + tail('far2l/src/cache.cpp','CachedWrite::CachedWrite') + r'''
int main(){
    for (int second:{3,-1,0}){
        File f;f.counts={3,second};
        {CachedWrite w(f);assert(w.Write("abcdef",6));assert(w.Flush()==(second==3));
         assert(f.output==(second==3?"abcdef":"abc"));assert(w.Flush());}
        assert(f.output=="abcdef");
    }
    File f;f.counts={3,3};
    std::string big(70000,'z');
    CachedWrite w(f);assert(w.Write(big.data(),big.size()) && f.output==big);
}
''')

check('No-replace rename rejects dangling links and late arrivals', r'''
#include <cassert>
#include <cstdio>
#include <cerrno>
#include <unistd.h>
#include <fcntl.h>
#include <string>
#ifdef __APPLE__
#define WINPORT_HAVE_RENAMEATX_NP
#elif defined(__linux__)
#define WINPORT_HAVE_RENAMEAT2
#endif
int RenameNoReplaceAt(int,const char*,int,const char*);
''' + section('WinPort/src/NativeFileOperations.cpp','int RenameNoReplace(', '\n#if defined(__APPLE__) || defined(__linux__)') + r'''
using BOOL=bool;using DWORD=unsigned;using LPCWSTR=const char*;
#define WINPORT(n) n
#define sdc_rename rename
#define TRUE true
#define FALSE false
int error=0;void SetLastError(int n){error=n;}
enum {ERROR_ALREADY_EXISTS=1,MOVEFILE_REPLACE_EXISTING};
std::string ConsumeWinPath(const char* x){return x;}
bool late=false;
int os_call_int(int (*fn)(const char*,const char*),const char* from,const char* to){
    if(late)assert(!symlink("missing",to));
    return fn(from,to);
}
''' + section('WinPort/src/APIFiles.cpp','BOOL WINPORT(MoveFile)(', 'DWORD WINPORT(GetCurrentDirectory)') + r'''
int main(int argc,char**argv){
    assert(!chdir(argv[1]));close(creat("src",0600));assert(!symlink("missing","dst"));
    for(bool race:{false,true}){
        late=race;if(late)assert(!unlink("dst"));
        assert(!MoveFileEx("src","dst",0) && !access("src",F_OK));
        char buf[12];assert(readlink("dst",buf,sizeof(buf))==7);
#if defined(__APPLE__) || defined(__linux__)
        assert(error==ERROR_ALREADY_EXISTS);
#endif
    }
    late=false;assert(MoveFileEx("src","dst",MOVEFILE_REPLACE_EXISTING));
}
''')

check('Lazy aligned copy storage including allocation failure', r'''
#include <cassert>
#include <cstdint>
#include <memory>
#include <algorithm>
using DWORD=uint32_t;
int allocations=0;
constexpr unsigned COPY_BUFFER_SIZE=0x1000000, COPY_PIECE_MINIMAL=4096;
''' + section('far2l/src/copy.hpp','struct ShellCopyBuffer\n','struct VerifiedMove') +
section('far2l/src/copy.cpp','#define USE_PAGE_SIZE','static const wchar_t *LastParentComponent').replace(
'new (std::nothrow) char[Capacity + USE_PAGE_SIZE]', '++allocations==1 ? nullptr : new char[Capacity + USE_PAGE_SIZE]') + r'''
int main(){
    {ShellCopyBuffer cancelled,rename;assert(!allocations);}
    ShellCopyBuffer b;assert(!b.EnsureAllocated() && !b.Ptr);
    assert(b.EnsureAllocated() && (uintptr_t)b.Ptr%4096==0);
    b.Ptr[b.Capacity-1]=1;assert(b.EnsureAllocated() && allocations==2);
}
''')

check('100k stable panel rows and bounded plugin cursor history', r'''
#include <algorithm>
#include <cassert>
#include <cstdio>
#include <memory>
#include <vector>
#include <list>
#include <optional>
#include <string>
#include <limits>
using FARString=std::wstring;using FILETIME=long;
int created=0,destroyed=0,blocks=0;
struct FileListItem {
    unsigned Position=0;
    FileListItem(){++created;}~FileListItem(){++destroyed;}
};
''' + section('far2l/src/panels/filelist.hpp','template <class T>\nstruct StdVecWrap','struct PluginPanelItemVec') +
section('far2l/src/panels/filelist.hpp','class PluginCursorHistory','struct PluginsListItem') +
section('far2l/src/panels/fldata.cpp','ListDataVec::ListDataVec()', 'FileListItem *ListDataVec::AddParentPoint').replace(
'std::make_unique<Slot[]>(BlockSize)','(++blocks, std::make_unique<Slot[]>(BlockSize))') + r'''
int main(){
    ListDataVec a,b;
    auto first=a.Add();
    for(int i=1;i<100000;i++)assert(a.Add());
    assert(blocks==391 && first==a[0]);
    std::sort(a.begin(),a.end(),[](auto* l,auto* r){return l->Position>r->Position;});
    b.Swap(a);a.Clear();assert(!destroyed && b[99999]==first);
    assert(b.Add()->Position==100000);b.Clear();assert(destroyed==created && created==100001);
    PluginCursorHistory history;
    for(int i=0;i<10000;i++)history.Remember(std::to_wstring(i),L"last");
    assert(!history.Recall(L"9743") && *history.Recall(L"9744")==L"last");
    history.Remember(L"x",L"y");assert(!history.Recall(L"9745") && history.Recall(L"9744"));
    history.Remember(L"x",L"z");assert(*history.Recall(L"x")==L"z");
}
''')
