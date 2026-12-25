from pathlib import Path
import sys
sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[3] / 'testing/perf-regressions'))
from common import ROOT,check,section

d='plugins/adb/src/ADBDevice.cpp'
p='plugins/adb/src/ProgressBatch.cpp'
h=(ROOT / 'plugins/adb/src/ProgressBatch.h').read_text()
check('ADB path index, scan roots, metadata packets and accepted totals',r'''
#include <cassert>
#include <charconv>
#include <map>
#include <memory>
#include <string>
#include <string_view>
#include <unordered_map>
#include <vector>
#include <cstdint>
#include <cerrno>
namespace ADBUtils {
''' + section(d,'std::string ShellQuote(', 'std::string JoinPath(') + r'''
}
int parent_probes=0;
struct ADBDevice{
    int calls=0,probes=0;
    bool _connected=true;
    std::string listing;
    int LastShellExitCode(){return 0;}
    void EnsureConnection(){}
    std::string RunShellCommand(const std::string& cmd){
        ++calls;
        if(cmd.find("find")==0){
            assert(cmd.find("%p\\0")!=cmd.npos);return listing;
        }
        assert(cmd.find("stat -c")!=cmd.npos);
        std::string result;
        for(auto pos=cmd.find(" '/");pos!=cmd.npos;pos=cmd.find(" '/",pos+2)){
            ++probes;
            result+=probes<=300 ? "F4:5:123:77:100" : probes==1002 ? "E" : "M";
            result+='\0';
        }
        return result;
    }
    void BatchDirectoryFileSizes(const std::vector<std::string>&,std::map<std::string,std::unordered_map<std::string,uint64_t>>&);
''' + section('plugins/adb/src/ADBDevice.h','    struct Destination {','    bool FileExists(')+r'''
};
''' + section(d,'bool ADBDevice::QueryDestinations(', 'bool ADBDevice::FileExists(') +
section(d,'void ADBDevice::BatchDirectoryFileSizes(', 'int ADBDevice::Str2Errno(').replace(
    'auto it = roots.find(', '++parent_probes; auto it = roots.find(') +
h[h.index('using SubitemSizes'):]+section(p,'uint64_t LookupSubitemSize(', 'ProgressTracker::ProgressTracker(')+r'''
struct Unit{uint64_t total_bytes,total_files;bool is_directory;};
void totals(const std::vector<Unit>& units,int expected,int count,bool multi){
''' + section(p,'	uint64_t totalBytes = 0, totalFiles = 0;', '	DBG("RunBatch START')+r'''
    assert(totalBytes==expected && totalFiles==count && multi==is_multi);
}
int main(){
    totals({{0,0,true}},0,0,true);totals({{100,1,false}},100,1,false);
    totals({{100,1,false},{42,3,true}},142,4,true);
    auto sizes=std::make_shared<SubitemSizes>();
    for(int i=1;i<=10000;i++)(*sizes)["subfolder-long-name-"+std::to_string(i)+"/common.jpg"]=i;
    (*sizes)["root/nested/image"]=37;
    auto index=BuildSubitemIndex(sizes);
    std::weak_ptr<SubitemSizes> watch=sizes;sizes.reset();
    for(const auto& item:*index->owner){
        assert(index->paths.find(item.first)->first.data()==item.first.data());
        assert(LookupSubitemSize(index,item.first)==item.second);
        assert(LookupSubitemSize(index,"/sdcard/"+item.first)==item.second);
    }
    assert(LookupSubitemSize(index,"nested/image")==37 && !LookupSubitemSize(index,"common.jpg"));
    index.reset();assert(watch.expired());
    ADBDevice device;
    std::vector<std::string> paths;
    for(int i=0;i<1000;i++)paths.push_back("/root/"+std::to_string(i));
    std::vector<ADBDevice::Destination> result;
    assert(device.QueryDestinations(paths,result) && result.size()==1000 && device.calls==16);
    assert(result[299].size==123 && result[299].mtime==77 && result[300].version.empty());
    assert(device.CheckDestination(paths.front(),result.front())==EBUSY);
    assert(!device.QueryDestinations({"/error"},result));
    paths.push_back("/root");paths.push_back("/root/200/child");
    std::map<std::string,SubitemSizes> out;
    device.listing="17\t/root/200/child/name\nwith\ttab\r";device.listing+='\0';
    device.listing+="8\t/root/999/a/b";device.listing+='\0';
    device.BatchDirectoryFileSizes(paths,out);
    assert(out["/root/200/child"].at("name\nwith\ttab\r")==17);
    assert(out["/root/200"].empty() && out["/root/999"].at("a/b")==8);
    paths.resize(100);out.clear();device.listing.clear();parent_probes=0;
    for(const auto& path:paths)for(int i=0;i<100;++i){
        device.listing+="5\t"+path+"/"+std::to_string(i);
        device.listing+='\0';
    }
    device.BatchDirectoryFileSizes(paths,out);
    assert(parent_probes==10000 && out.size()==100);
    for(const auto& path:paths)assert(out.at(path).size()==100);
}
''')

check('Pipe EOF cannot bypass the child deadline',r'''
#include <cassert>
#include <chrono>
#include <cerrno>
#include <unistd.h>
#include <sys/wait.h>
#include <signal.h>
#include <poll.h>
#include <string>
#include <vector>
#define DBG(...) ((void)0)
struct ADBShell {static std::string runAdbProcess(const std::vector<std::string>&,int);};
std::string findAdbExecutable(){return "/bin/sh";}
std::vector<char*> PrepareArgv(std::string,std::string,const std::vector<std::string>& args,std::vector<std::string>& storage){
    storage={"sh","-c",args[0]};return {storage[0].data(),storage[1].data(),storage[2].data(),nullptr};
}
std::vector<char*> PrepareEnv(std::vector<std::string>&){return {nullptr};}
namespace ADBUtils {void TrimTrailingNewlines(std::string&){}}
int interrupted=0;
int test_wait(pid_t p,int *s,int opts){if(!interrupted++){errno=EINTR;return -1;}return waitpid(p,s,opts);}
#define waitpid test_wait
''' + section('plugins/adb/src/ADBShell.cpp','std::string ADBShell::runAdbProcess(', 'std::string ADBShell::runAdbProcessWithPty(')+r'''
#undef waitpid
int main(){
    auto start=std::chrono::steady_clock::now();
    auto out=ADBShell::runAdbProcess({"printf ok; trap '' TERM; exec 1>&- 2>&-; exec /bin/sleep 5"},150);
    auto ms=std::chrono::duration_cast<std::chrono::milliseconds>(std::chrono::steady_clock::now()-start).count();
    printf("EOF to child cleanup: %lld ms\n",(long long)ms);
    assert(out=="ok" && ms<600 && interrupted>1);
    int status;assert(waitpid(-1,&status,WNOHANG)==-1 && errno==ECHILD);
    assert(ADBShell::runAdbProcess({"printf complete"},1000)=="complete");
}
''')

transfer=section('plugins/adb/src/ADBPlugin.cpp','int ADBPlugin::RunTransfer(', 'int ADBPlugin::ProcessHostFile(')
silent=transfer[:transfer.index(' else {\n\t\tstd::wstring title = move')] + '\n' + transfer[transfer.index('\tif (successCount == 0)'):]
check('Silent file and empty-directory transfers require every item',r'''
#include <cassert>
#include <map>
#include <unordered_set>
#include <vector>
#include <string>
#include <cerrno>
#include "utils/src/StagedFile.cpp"
#include "utils/include/LocalMoveSource.h"
#define WINPORT(name) name
#define DBG(...) ((void)0)
enum {FALSE,TRUE,OPM_SILENT=2,FILE_ATTRIBUTE_DIRECTORY=16};
void SetLastError(int){}
namespace ADBUtils {
std::string JoinPath(const std::string& p,const std::string& n){return p+"/"+n;}
}
std::string StrWide2MB(const std::string& n){return n;}
std::string AsideName(const std::string& n){return n+".aside";}
struct PluginPanelItem {struct {std::string lpwszFileName;int dwFileAttributes;} FindData;};
struct ADBDevice {
    struct Destination {std::string version;};
    int files=0,dirs=0,err=0;
    bool QueryDestinations(const std::vector<std::string>& p,std::vector<Destination>& out){
        out.resize(p.size());return true;
    }
    int CheckDestination(const std::string&,const Destination&){return 0;}
    int PushFile(std::string,std::string){++files;return err;}
    int PushDirectory(std::string,std::string){++dirs;return 0;}
    int PullFile(std::string,std::string){++files;return err;}
    int PullDirectory(std::string,std::string){++dirs;return 0;}
    int DeleteDirectory(std::string){assert(false);}
    int DeleteFile(std::string){assert(false);}
};
template<class Action>
int ReplaceAdbObject(ADBDevice&,std::string,std::string,bool,Action action){return action();}
struct DirMeta {};
struct ADBPlugin {
    ADBDevice* _adbDevice;
    int RunTransfer(PluginPanelItem*,int,bool,bool,const std::string&,const std::string&,
                    const std::map<std::string, DirMeta>&,int);
};
''' + silent + r'''
int main(){
    PluginPanelItem items[]={{{"empty",FILE_ATTRIBUTE_DIRECTORY}},{{"file",0}}};
    for (bool upload:{true,false}) {
        ADBDevice d; ADBPlugin plugin{&d};
        assert(plugin.RunTransfer(items,2,upload,false,"local","device",{},OPM_SILENT));
        assert(d.dirs==1 && d.files==1);
        d.err=EIO;
        assert(!plugin.RunTransfer(items,2,upload,false,"local","device",{},OPM_SILENT));
        assert(d.dirs==2 && d.files==2);
    }
}
''')
