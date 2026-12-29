from pathlib import Path
import sys
sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[3] / 'testing/perf-regressions'))
from common import check, section, ROOT

backend = 'plugins/mtp/src/LibMtpBackend.cpp'
plugin = 'plugins/mtp/src/MTPPlugin.cpp'
check('MTP storage ownership, cleanup, dates and root paths',r'''
#include "plugins/mtp/src/Types.h"
#include <array>
#include <vector>
#include <cassert>
#include <cstring>
#include <ctime>
#include <unordered_map>
#include <optional>
using namespace proto;
#define DBG(...) ((void)0)
enum {PTP_RC_OK, PTP_OPC_ObjectFileName, PTP_OPC_ObjectFormat, PTP_OPC_ProtectionStatus,
    PTP_OPC_ObjectSize, PTP_OPC_DateModified, PTP_OPC_StorageID, PTP_OPC_ParentObject,
    PTP_OPC_DateCreated, PTP_DTC_UINT64, PTP_OFC_Association, PTP_OC_MTP_GetObjPropList,
    DEVICE_FLAG_BROKEN_MTPGETOBJPROPLIST};
const auto LIBMTP_FILES_AND_FOLDERS_ROOT=kRootParent;
struct PTPParams{unsigned device_flags=0;};
struct LIBMTP_mtpdevice_t{PTPParams* params;};
struct MTPProperties {
    uint32_t ObjectHandle,property,datatype;
    struct {uint32_t u32; uint16_t u16; uint64_t u64; char* str;} propval;
};
bool ptp_operation_issupported(PTPParams*,int){return true;}
int allocations=0,mode=0;
void ptp_destroy_object_prop_list(MTPProperties* p,int n) {
    for(int i=0;i<n;++i) free(p[i].propval.str);
    delete[] p; --allocations;
}
int ptp_mtp_getobjectproplist_generic(PTPParams*,unsigned,unsigned,unsigned prop,unsigned,unsigned,
                                      MTPProperties** p,int* n) {
    bool bulk=prop==UINT32_MAX;
    *n=bulk?9:3;
    auto data=*p=new MTPProperties[*n]{};
    ++allocations;
    for(int i=0;i<*n;++i){
        auto& e=data[i];
        e.ObjectHandle=i%3+1;
        e.property=bulk?(i<3?PTP_OPC_ObjectFileName:i<6?PTP_OPC_ParentObject:PTP_OPC_StorageID):prop;
        if(e.property==PTP_OPC_ObjectFileName)e.propval.str=strdup("same");
        if(e.property==PTP_OPC_ParentObject)e.propval.u32=i%3==2 ? 10 : 0;
        if(e.property==PTP_OPC_StorageID)e.propval.u32=mode==3 ? 0 : (i%3==1?2:1);
    }
    return (mode==1 && bulk) || (mode==2 && (bulk || prop==PTP_OPC_ObjectFormat));
}
''' + section(backend,'time_t ParsePTPTime(', 'void EnsureLibmtpInit()')
    + section(plugin,'static std::vector<std::string> SplitStoragePath(', 'MTPPlugin::DirResolution MTPPlugin::ResolveDestinationFolder') + r'''
int main(){
    setenv("TZ","UTC",1);tzset();
    assert(ParsePTPTime("20240229T151617")>0);
    for(auto invalid:{"20240230T151617","20220229T151617","20241228T250000","19691130T000000","2024011 T011101"})
        assert(!ParsePTPTime(invalid));
    PTPParams params; LIBMTP_mtpdevice_t device{&params};
    for(mode=0;mode<4;++mode){
        for(unsigned storage:{1,2}) {
            auto out=ListChildrenFast(&device,storage,kRootParent,{});
            assert(!allocations);
            if(mode>=2){assert(!out);continue;}
            assert(out && out->size()==1 && out->capacity()==1 && out->front().handle==storage);
            assert(out->front().name=="same");
        }
    }
    uint32_t parent=18;bool rooted;
    auto parts=SplitStoragePath("/Internal\\a//b/","Internal",parent,rooted);
    assert(rooted && parent==kRootParent && parts.size()==2 && parts[1]=="b");
    parent=18;
    assert(SplitStoragePath("b","Internal",parent,rooted).size()==1 && !rooted && parent==18);
    assert(SplitStoragePath("Internal","Internal",parent,rooted).empty() && rooted && parent==kRootParent);
}
''')

check('Image Capture opt-in and automatic preference restoration with fake CFPreferences', r'''
#include <cassert>
#include <cstring>
#include <string>
using CFStringRef=const char*;
using CFDictionaryRef=const char*;
using CFPropertyListRef=const char*;
#define CFSTR(x) x
#define CFStringCreateWithCString(...) "key"
#define CFPreferencesCopyValue(...) current
#define CFGetTypeID(...) 1
#define CFDictionaryGetTypeID() 1
#define CFDictionaryCreateMutableCopy(...) "modified"
#define CFDictionaryCreateMutable(...) "modified"
#define CFDictionarySetValue(...) ((void)0)
#define CFPreferencesSetValue(key,value,...) current=value
#define CFRelease(...) ((void)0)
#define CFPreferencesSynchronize(...) success
const char* current=nullptr;
bool success=true;
''' + section(backend,'struct ImageCapturePreference {','struct ClaimerPids')
    + section(backend,'bool AllowIcddBypass()', 'void DislodgeIcdd(') + r'''
int main(){
    unsetenv("MTP_ALLOW_ICDD_BYPASS"); unsetenv("MTP_NO_ICDD_BYPASS");
    assert(!AllowIcddBypass());
    setenv("MTP_ALLOW_ICDD_BYPASS","1",1);assert(AllowIcddBypass());
    setenv("MTP_NO_ICDD_BYPASS","1",1);assert(!AllowIcddBypass());
    for(const char* old:{(const char*)nullptr,"original"})for(bool ok:{false,true}){
        current=old;success=ok;
        { ImageCapturePreference pref; assert(pref.Apply("device")==ok);
          assert(!strcmp(current,"modified")); }
        assert(current==old);
    }
}
''')

progress = (ROOT / 'plugins/mtp/src/ProgressBatch.cpp').read_text()
check('MTP batch exceptions, selection and panel ownership',r'''
#include <cassert>
#include <climits>
#include <functional>
#include <mutex>
#include <string>
#include <vector>
#define DBG(...) ((void)0)
#define TRUE 1
#define FALSE 0
struct ProgressState {
    bool is_directory=false,abort=false;
    uint64_t all_total,count_total,file_complete,file_total,all_complete,count_complete;
    std::wstring source_path,dest_path,current_file;
    std::mutex mtx_strings;
    std::function<void()> on_abort;
    bool ShouldAbort(){return abort;}
    void SetAborting(){abort=true;}
    void Reset(){}
};
struct ProgressOperation {
    ProgressState state;
    ProgressOperation(bool,bool,bool){}
    ProgressState& GetState(){return state;}
    void Run(std::function<void(ProgressState&)> f){f(state);}
};
struct ProgressTracker {
    ProgressTracker(ProgressState&,uint64_t,uint64_t,uint64_t,uint64_t){}
    bool Skipped(){return false;} bool HaltRequested(){return false;}
};
struct WorkUnit {
    uint64_t total_bytes=0,total_files=1;bool is_directory=false;
    std::wstring display_name;
    std::function<int(ProgressTracker&)> execute;
};
struct BatchResult{int success_count=0,last_error=0;bool aborted=false;};
struct PluginPanelItem {
    struct {wchar_t* lpwszFileName;} FindData;
    wchar_t* Description;int CustomColumnNumber;wchar_t** CustomColumnData;
};
struct MTPPlugin {void FreeFindData(PluginPanelItem*,int);};
''' + progress[progress.index('BatchResult RunBatch('):]
    + section(plugin,'void MTPPlugin::FreeFindData(', 'void MTPPlugin::GetOpenPluginInfo(')
    + section(plugin,'struct PanelRows {','\n}\n\nint MTPPlugin::ListDevices')
    + r'''
int clears=0;
enum {PANEL_ACTIVE,FCTL_CLEARSELECTION};
struct {void Control(int,int,int,int){++clears;}} g_Info;
int complete(size_t first_pass_ok,size_t fallback_ok){
    std::vector<int> work(3);
''' + section(plugin,'    if (first_pass_ok + fallback_ok != work.size())','    g_Info.Control(PANEL_ACTIVE, FCTL_UPDATEPANEL') + r'''
    return TRUE;
}
int main(){
    std::vector<WorkUnit> units(3);
    units[1].execute=[](auto&)->int{throw std::bad_alloc();};
    for(auto result:{RunBatch(false,false,L"",L"",units,{}),RunBatchSilent(units)})
        assert(result.aborted && result.last_error==EIO && result.success_count==1);
    assert(!complete(0,0) && !complete(1,1) && !clears);
    assert(complete(1,2) && clears==1);
    MTPPlugin owner;PluginPanelItem *p=nullptr; int count=0;
    for(bool valid:{false,true}){
        PanelRows rows(owner,2);
        auto data=rows.data;
        rows.Append({{wcsdup(L"first")}});rows.Append({{valid?wcsdup(L"second"):nullptr}});
        assert(rows.Release(&p,&count)==valid);
        if(valid){assert(p==data && count==2);owner.FreeFindData(p,count);}
    }
}
''')

check('MTP only-newer decisions for batch and in-folder rename', r'''
#include "plugins/mtp/src/Types.h"
#include <cassert>
#include <functional>
#include <cstring>
#include <ctime>
using namespace proto;
struct LIBMTP_file_t {
    unsigned item_id{},storage_id{},parent_id{},filetype{},filesize{};
    const char* filename{};
    time_t modificationdate{};
};
bool IsFolder(unsigned){return false;}
''' + section(backend, 'ObjectEntry FromMtpFile(', 'struct ProgressCtx') + r'''
class OverwriteDialog {
public:
'''
    + section('plugins/mtp/src/MTPDialogs.h', '    enum Result { OVERWRITE', 'protected:') + r'''
};
using D=OverwriteDialog;
D::Result answer;
int asks;
D::OverwriteDialog(const std::wstring&,uint64_t,int64_t,uint64_t,int64_t,ViewFn,ViewFn){}
D::Result D::Ask(){++asks;return answer;}
''' + section('plugins/mtp/src/MTPDialogs.cpp','OverwriteDialog::Decision OverwriteDialog::AskSticky(', 'ProgressDialog::ProgressDialog(')
    + section(backend,'time_t ParsePTPTime(', '// Samsung quirk:') + r'''
struct DestinationIndex{
    DestinationIndex(int,bool){}
    std::string FindFreeName(std::string name){return name+".1";}
};
struct {bool StorageIsCaseInsensitive(int){return false;}} backend, *_backend=&backend;
std::wstring StrMB2Wide(std::string){return L"x";}
#define WINPORT(name) [](int){assert(false);}
bool renameDecision(int64_t src_mt,int64_t dst,bool& replace,std::string& new_name){
    int src_show=1,dst_show=1,dst_storage=1;
    struct {int value;} kids{};
    struct {int64_t mtime_epoch;} k{dst};
    do {
''' + section(plugin,'                bool overwrite_all = false, skip_all = false, newer_all = false, rename_all = false;\n                const auto choice = OverwriteDialog::AskSticky(StrMB2Wide(new_name)', '                // Aside-rename overwrite:') + r'''
        replace=true;
    } while(false);
    return true;
}
int main(){
    LIBMTP_file_t f{};
    for(int t : {-1,0,1}){
        f.modificationdate=t;
        assert(FromMtpFile(&f).mtime_epoch==(t>0?1:0));
    }
    const int64_t invalid=ParsePTPTime("20250229T120000");
    assert(invalid==0);
    for(auto option:{D::ONLY_NEWER,D::ONLY_NEWER_ALL,D::OVERWRITE,D::SKIP,D::CANCEL,D::RENAME}){
        answer=option;
        for(int64_t src=-1;src<=2;++src)for(int64_t dst=-1;dst<=2;++dst){
            bool ow=false,skip=false,newer=false,rename=false;
            const bool replace=option==D::OVERWRITE ||
                ((option==D::ONLY_NEWER || option==D::ONLY_NEWER_ALL) && src>0 && dst>0 && src>dst);
            const auto result=D::AskSticky(L"x",1,src,1,dst,ow,skip,newer,rename);
            assert((result==D::D_OVERWRITE)==replace);
            assert(newer==(option==D::ONLY_NEWER_ALL));
            if(newer){
                const int calls=asks;
                assert(D::AskSticky(L"x",1,3,1,invalid,ow,skip,newer,rename)==D::D_SKIP);
                assert(D::AskSticky(L"x",1,3,1,2,ow,skip,newer,rename)==D::D_OVERWRITE);
                assert(asks==calls);
            }
            bool applied=false;std::string name="x";
            assert(renameDecision(src,dst,applied,name) && applied==replace);
            assert(name==(option==D::RENAME?"x.1":"x"));
        }
    }
}
''')

# Hold the worker until the dialog ticker signals it. Count unconditional sleeps
# instead of imposing a scheduling-dependent deadline on the test machine.
modal = section('plugins/mtp/src/MTPDialogs.cpp', 'static void RunModalProgress(',
                'ProgressOperation::ProgressOperation(')
check('MTP progress wakes on completion and keeps a live dialog responsive', r'''
#include <atomic>
#include <cassert>
#include <chrono>
#include <condition_variable>
#include <functional>
#include <memory>
#include <mutex>
#include <thread>
struct ProgressState {
    std::atomic<bool> finished{false};
    bool IsFinished() const { return finished.load(); }
    void SetFinished() { finished=true; }
};
std::atomic<int> fixed_delays{0};
void FixedDelay(std::chrono::milliseconds d){ ++fixed_delays; std::this_thread::sleep_for(d); }
std::mutex events;
std::condition_variable posted;
int ticks=0;
void PostNoopEvent(){
    std::lock_guard<std::mutex> lock(events);
    ++ticks;
    posted.notify_all();
}
''' + modal.replace('std::this_thread::sleep_for(', 'FixedDelay(') + r'''
int main(){
    auto fast=std::make_shared<ProgressState>();
    RunModalProgress(fast, [](auto&){}, []{});
    assert(fast->IsFinished() && ticks==0);
    ticks=0;
    bool shown=false;
    auto slow=std::make_shared<ProgressState>();
    RunModalProgress(slow, [](auto&){
        std::unique_lock<std::mutex> lock(events);
        posted.wait(lock, []{return ticks>0;});
    }, [&]{
        shown=true;
        std::unique_lock<std::mutex> lock(events);
        posted.wait(lock,[&]{return slow->IsFinished();});
    });
    assert(shown && slow->IsFinished() && ticks>=2 && fixed_delays==0);
}
''')
