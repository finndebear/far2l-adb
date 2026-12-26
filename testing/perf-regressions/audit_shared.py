from common import check, section, ROOT
import re

adb = 'plugins/adb/src/ADBPlugin.cpp'
mtp = 'plugins/mtp/src/MTPPlugin.cpp'
check('Local overwrite choices and sticky size checks', r'''
#include <cassert>
#include <memory>
#include <string>
#include <set>
#include <unordered_set>
#include <StagedFile.h>
enum {CA_SKIP,CA_RENAME,CA_ABORT,CA_NEWER,CA_PROCEED};
struct ADBDevice{};
struct ProgressState{};
int choice, last_error, walks;
#define WINPORT(name) name
void SetLastError(int err){last_error=err;}
std::wstring StrMB2Wide(const std::string& p){return {p.begin(),p.end()};}
void FillFileMeta(std::shared_ptr<ADBDevice>,std::string,bool,uint64_t&,int64_t&){}
int MakeOverwriteViewer(std::shared_ptr<ADBDevice>,std::string,bool){return 0;}
int CheckOverwrite(std::wstring,bool,bool,int&,ProgressState&,uint64_t,int64_t,uint64_t,int64_t,int,int){return choice;}
std::string FindFreeLocalName(std::string path,std::unordered_set<std::string>* reserved){
    return reserved->insert(path+".new").second ? path+".new" : "";
}
''' + section(adb,'static bool PlanLocalConflict(', '// The batch runs serially.') + r'''
uint64_t LocalRecursiveSize(std::string){++walks;return 42;}
uint64_t size(bool overwrite_all, bool skip_all, bool newer_all, bool rename_all) {
    std::string localPath="path";struct stat fs{};fs.st_mode=S_IFDIR;
''' + section(mtp,'uint64_t dst_show = S_ISDIR(fs.st_mode)', 'auto view_new =') + r'''
    return dst_show;
}
int main(){
    struct stat st{};st.st_ino=12;
    int mode=0,act=-1;
    std::set<std::pair<dev_t,ino_t>> original;
    std::unordered_set<std::string> planned;
    std::string name;
    auto run=[&](int decision){
        choice=decision; ApprovedDestination replace;
        return PlanLocalConflict({},"src","dst",false,true,st,mode,act,replace,name,planned,original);
    };
    assert(!run(CA_ABORT) && run(CA_SKIP) && original.empty());
    assert(run(CA_RENAME) && name=="dst.new" && run(CA_RENAME) && act==CA_SKIP);
    assert(run(CA_NEWER) && !run(CA_PROCEED) && last_error==EEXIST);
    assert(size(false,false,false,false)==42);
    for(int mask=1;mask<16;++mask)size(mask&1,mask&2,mask&4,mask&8);
    assert(walks==1);
}
''')

options='far2l/src/options.cpp'
menu = (section(options,'MenuDataEx LeftMenu[] =', 'MenuDataEx FilesMenu[] =') +
        section(options,'MenuDataEx RightMenu[', 'HMenuData MainMenu[] ='))
keys=sorted(set(re.findall(r'\bKEY_\w+',menu)))
messages=sorted(set(re.findall(r'Msg::(\w+)',menu)))
check('One shared menu template with independent right-panel shortcuts',r'''
#include <algorithm>
#include <cassert>
#define ARRAYSIZE(a) (sizeof(a)/sizeof((a)[0]))
struct MenuDataEx {const wchar_t* name; int flags,key;};
enum {LIF_SELECTED=1,LIF_SEPARATOR,''' + ','.join(keys) + '};\nnamespace Msg {\n' +
''.join(f'const wchar_t* {msg}=L"{msg}";\n' for msg in messages) + '}\n' +
section(options,'enum enumLeftMenu','enum enumFilesMenu') + 'int main(){\n'+menu+r'''
    for(size_t i=0;i<ARRAYSIZE(LeftMenu);++i){
        if(i==MENU_LEFT_TOGGLEPANEL)assert(LeftMenu[i].key==KEY_CTRLF1 && RightMenu[i].key==KEY_CTRLF2);
        else if(i==MENU_LEFT_CHANGEDRIVE)assert(LeftMenu[i].key==KEY_ALTF1 && RightMenu[i].key==KEY_ALTF2);
        else assert(LeftMenu[i].name==RightMenu[i].name && LeftMenu[i].key==RightMenu[i].key);
    }
    RightMenu[0].flags=0;assert(LeftMenu[0].flags==LIF_SELECTED);
}
''')

check('Preview and ImageViewer selection, title and status text',r'''
#include <algorithm>
#include <cassert>
#include <string>
#include "far2l/far2sdk/farplug-wide.h"
#define ConsoleRepaintsDeferScope TestConsoleRepaintsDeferScope
struct ConsoleRepaintsDeferScope{ConsoleRepaintsDeferScope(void*){}};
std::wstring StrMB2Wide(const std::string& s){return {s.begin(),s.end()};}
void StrMB2Wide(const std::string& s,std::wstring& result,bool){result+=StrMB2Wide(s);}
struct Dialog {
    std::wstring text[6];bool visible[6]={};
    int SendDlgMessage(HANDLE,int msg,int id,LONG_PTR data){
        if(msg==DM_SHOWITEM)visible[id]=data;
        if(msg==DM_SETTEXT)text[id]=reinterpret_cast<FarDialogItemData*>(data)->PtrData;
        return 0;
    }
} g_far;
#include "plugins/common/ImageTitle.hpp"
int main(){
    for(bool mark:{true,false}){
        UpdateImageTitle(nullptr,mark,"file","info","pan");
        assert(g_far.text[0]==g_far.text[1] && g_far.text[0]==(mark?L"* file":L"  file"));
        assert(g_far.visible[1]==mark && g_far.visible[0]!=mark && g_far.text[4]==L"pan" && g_far.text[5]==L"info");
    }
}
''')

def read(path):
    return (ROOT / path).read_text()

for plugin in ('edsort', 'hexitor'):
    assert '../common/dialogs/fardialog.cpp' in read(f'plugins/{plugin}/CMakeLists.txt')
    for file in ('farapi.h','farapi.cpp','fardialog.cpp','fardialog.h'):
        assert (ROOT/'plugins/common/dialogs'/file).is_file()
        assert not (ROOT/'plugins'/plugin/'src'/file).exists()
for backend in ('WX','SDL'):
    assert '../../MacPrinting.hpp' in read(f'WinPort/src/Backend/{backend}/Mac/printing.mm')
for mode in ('A','W'):
    assert '#include "ExecuteStruct.hpp"' in read(f'far2l/src/plug/Plugin{mode}.cpp')
for file in ('open.cpp','extract.cpp'):
    body = read('plugins/arclite/src/'+file).rsplit('STDMETHODIMP SetOperationResult(Int32 resultEOperationResult)',1)[1]
    assert 'return S_OK;' in body.split('\n\t}',1)[0] and '/**' not in body.split('\n\t}',1)[0]
assert '[this, &it, stats, ctx]' in read(mtp) and '&dstDir, ow, &newer' in read(adb)
assert 'std::string_view between' in read('plugins/adb/src/ADBShell.cpp')
preview=section('plugins/preview/src/ImageAtFull.cpp','iv.resume_view = true;\n\t\t\tif (iv.operation_key', 'if (modified)')
assert preview.index('GetPreviewPanelDirectory()') < preview.index('iv.GetSelection()')
print('Shared source and capture checks: PASS')

colors = section('far2l/src/console/farcolors.cpp', '"%s: Color[%lu]:', ', ColorsInit[i]')
size = section('plugins/arclite/src/open.cpp', '"Regular file: Size=%"', ', device_size')
check('64-bit color and file size diagnostics', r'''
#include <cassert>
#include <cstdio>
#include <cinttypes>
#include <cstring>
int main(){
    char buf[256];
    const uint64_t value=UINT64_MAX;
    snprintf(buf,sizeof(buf),''' + colors + r''',"test",0UL,"color",value,"a",value,"b");
    assert(strstr(buf,"ffffffffffffffff"));
    snprintf(buf,sizeof(buf),''' + size + r''',value);
    assert(strstr(buf,"18446744073709551615"));
}
''')
