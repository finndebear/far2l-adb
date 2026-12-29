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
#include "utils/src/StagedFile.cpp"
#include <fstream>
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
''' + section(adb,'static ApprovedDestination ApprovePullTarget(', '// The batch runs serially.') + r'''
uint64_t LocalRecursiveSize(std::string){++walks;return 42;}
uint64_t size(bool overwrite_all, bool skip_all, bool newer_all, bool rename_all) {
    std::string localPath="path";struct stat fs{};fs.st_mode=S_IFDIR;
''' + section(mtp,'uint64_t dst_show = S_ISDIR(fs.st_mode)', 'auto view_new =') + r'''
    return dst_show;
}
ApprovedDestination mtp_approval(const struct stat &fs) {
    enum {DL_OVERWRITE};
    struct {int decision=DL_OVERWRITE;ApprovedDestination approved;} pi;
''' + section(mtp,'if (pi.decision == DL_OVERWRITE) pi.approved =', 'if (pi.decision == DL_OVERWRITE &&') + r'''
    return pi.approved;
}
int main(int argc, char **argv){
    assert(argc==2 && !chdir(argv[1]));
    for (auto approve : {ApprovePullTarget, mtp_approval}) {
        std::ofstream("dest") << "old";
        struct stat st{};
        assert(!lstat("dest",&st));
        StagedFile transfer("dest",approve(st));
        assert(transfer);
        std::ofstream(transfer.Path()) << "download";
        std::ofstream("dest") << "newer";
        assert(!transfer.Publish() && errno==ESTALE);
        std::string value;
        assert(std::ifstream("dest") >> value && value=="newer");
    }
    assert(!mkdir("container",0700));
    struct stat dir{};
    assert(!lstat("container",&dir));
    auto approved=ApprovePullTarget(dir);
    std::ofstream("container/child") << "sibling";
    assert(approved.Matches("container"));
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
print('Shared source checks: PASS')

check('ADB debug log reads the original response bytes',r'''
#include <cassert>
#include <string>
#include <string_view>
#include <vector>
std::vector<std::string_view> logged;
std::string EscapeForLog(std::string_view s,size_t){logged.push_back(s);return {};}
void DBG(const char*,...){}
int main(){
    for(size_t length:{0,25,400,401,1000000}){
        std::string raw="start"+std::string(length,'x')+"end";
        size_t sp=0,content_start=5,end_pos=5+length;
        logged.clear();
''' + section('plugins/adb/src/ADBShell.cpp','    // Raw bytes between START/END', '#endif') + r'''
        assert(logged.size()==(length>400?2:1));
        if(!length){assert(logged.front().empty());continue;}
        assert(logged.front().data()==raw.data()+5);
        assert(logged.front().size()==(length>400?200:length));
        if(length>400)assert(logged.back().data()==raw.data()+end_pos-200 && logged.back().size()==200);
    }
}
''')

check('ADB deferred copies and moves share the destination directory',r'''
#include <cassert>
#include <functional>
#include <memory>
#include <string>
#include <vector>
struct ProgressTracker {
    int skips=0;
    void PinNearDone(){}
    void MarkSkipped(){++skips;}
    bool Aborted(){return false;}
};
struct WorkUnit {
    std::wstring display_name;
    bool is_directory;
    uint64_t total_bytes,total_files;
    std::function<int(ProgressTracker&)> execute;
};
struct Device {
    const std::string* directory;
    bool moving;
    int calls=0;
    int invoke(bool move,const std::string& path,const std::string& target){
        assert(move==moving && &target==directory);
        assert(path=="src/"+std::to_string(calls++));
        return calls==8 ? EIO : 0;
    }
    template<class F> int CopyRemote(const std::string& path,const std::string& dst,F){return invoke(false,path,dst);}
    template<class F> int MoveRemote(const std::string& path,const std::string& dst,F){return invoke(true,path,dst);}
    template<class... T> int CopyRemoteAs(T&&...){assert(false);}
    template<class... T> int MoveRemoteAs(T&&...){assert(false);}
};
struct Pairs{int Add(std::string,std::string){return 0;}int Check(size_t){return -1;}};
template<class F> int ReplaceAdbObject(Device&,std::string,std::string,bool,F fn,bool* retry,bool){
    *retry=true;return fn();
}
std::string AsideName(std::string name){return name+".old";}
std::wstring StrMB2Wide(const std::string& s){return {s.begin(),s.end()};}
namespace ADBUtils {
''' + section('plugins/adb/src/ADBDevice.cpp','std::string JoinPath(', 'void TrimTrailingNewlines(') + r'''
}
struct Item{std::string name;bool is_dir=false;uint64_t size=10;};
struct Totals{uint64_t total_bytes,total_files;};
Totals ComputeUnitTotals(std::string,bool,uint64_t size,int){return {size,1};}
int main(){
    for(bool move_cap:{false,true}){
        const std::string srcDir="src",dstDir(1024,'x');
        auto srcAdb=std::make_shared<Device>(Device{&dstDir,move_cap}),dstAdb=srcAdb;
        std::vector<Item> items;
        for(int i=0;i<64;++i)items.push_back({std::to_string(i)});
        std::vector<bool> skip(64),overwrite(64),only_newer(64);
        std::vector<std::string> rename_override(64);
        std::vector<size_t> fallback;
        auto* fallback_ptr=&fallback;
        int dirInfo=0,lastErr=0;auto* lastErr_ptr=&lastErr;
        const bool rename_mode_cap=false;
        Pairs newer;
        auto resolveDst=[&](size_t,const Item& it){return dstDir+"/"+it.name;};
        std::vector<WorkUnit> units;
''' + section(adb,'\t\tunits.reserve(items.size());','\t\tif (!units.empty()) {') + r'''
        auto queued=units;
        units.clear();
        ProgressTracker tr;
        for(auto& u:queued)assert(u.execute(tr)==0);
        assert(srcAdb->calls==64 && lastErr==EIO && tr.skips==1 && fallback==std::vector<size_t>{7});
    }
}
''')

check('Preview F3/F4 reads selection only for a changed panel directory',r'''
#include <cassert>
#include <string>
#include <vector>
enum {KEY_F3,KEY_F4,EXITED_DUE_ESCAPE,RESUME};
using Selection=std::vector<int>;
struct Viewer{
    int operation_key,reads=0,resets=0;
    bool _is_configured=true,resume_view=false;
    int CurFile(){return 7;}
    Selection GetSelection(){++reads;return {7,42};}
    int GetCurrentFileIndex(){return 3;}
    void ResetCurrentFile(int i){assert(i==3);++resets;}
};
bool changed,edited,editor;
int opens;
bool OpenStandardViewer(int file,bool edit){assert(file==7);++opens;editor=edit;return edited;}
std::string GetPreviewPanelDirectory(){return changed?"new":"same";}
int run(Viewer& iv,Selection* selection){
    const std::string panel_directory="same";
''' + section('plugins/preview/src/ImageAtFull.cpp','iv.resume_view = true;\n\t\t\tif (iv.operation_key',
              '} else {\n\t\t\t\tiv.Pause();') + r'''
    }
    return RESUME;
}
int main(){
    for(int key:{KEY_F3,KEY_F4})for(bool output:{true,false})
    for(bool change:{true,false})for(bool edit:{true,false}){
        changed=change;edited=edit;opens=0;
        Viewer iv{key};Selection out{99};
        const bool leave=change && output;
        assert(run(iv,output?&out:nullptr)==(leave?EXITED_DUE_ESCAPE:RESUME));
        assert(opens==1 && editor==(key==KEY_F4) && iv.reads==int(leave));
        assert(out==(leave?Selection{7,42}:Selection{99}));
        assert(iv.resets==int(!leave && edit));
        assert(iv.resume_view==(!edit || leave) && iv._is_configured==iv.resume_view);
    }
}
''')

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
