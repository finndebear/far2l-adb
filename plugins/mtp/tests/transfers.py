from pathlib import Path
import sys
sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[3] / 'testing/perf-regressions'))
from common import ROOT, section, check
prefix = r'''
#include <unistd.h>
#include <fstream>
#include <LocalMoveSource.h>
#include "plugins/mtp/src/DownloadPlan.h"
#include "utils/src/StagedFile.cpp"
std::string tempdir;
std::string JoinPath(const std::string& path,const std::string& name){return path+"/"+name;}
std::string InMyTemp(const char* name){return JoinPath(tempdir,name);}
#include "plugins/mtp/src/ObjectReplacement.h"
#include "plugins/mtp/src/DestinationIndex.h"
#include <algorithm>
#include <map>
#include <vector>
#include <string>
#include <functional>
#include <memory>
#include <optional>
#include <cstring>
#include <strings.h>
#include <cstdio>
#include <cassert>
#include <cerrno>
#include <dirent.h>
#include <sys/stat.h>
#include "plugins/mtp/src/Types.h"
static bool fail_read=false,fail_stat=false;
dirent* TestReaddir(DIR* dir){if(fail_read){errno=EIO;return nullptr;}return ::readdir(dir);}
int TestLstat(const char* path,struct stat* info){if(fail_stat){errno=EIO;return -1;}return ::lstat(path,info);}
#define readdir TestReaddir
#define lstat TestLstat
#define DBG(...) ((void)0)
std::wstring StrMB2Wide(const std::string& s){return {s.begin(),s.end()};}
std::string AsideName(const std::string& s){return s+".aside";}
int MapErrorToErrno(const proto::Status&){return EIO;}
int MapErrorToErrno(proto::ErrorCode){return EIO;}
struct CopyProbe {
    static inline int copies=0;
    CopyProbe()=default;
    CopyProbe(const CopyProbe&){++copies;}
};
struct ProgressTracker {
 void SetDisplayOnly(bool){} void Reset(){} void TickDisplayOnly(uint64_t,uint64_t,const std::string&){}
 void MarkSkipped(){} void PinNearDone(const std::string&){} void HaltBatch(){}
 bool Aborted(){return false;} void Tick(uint64_t,uint64_t,const std::string&){} void CompleteFile(uint64_t){}
};
struct WorkUnit {
 std::wstring display_name;bool is_directory=false;uint64_t total_bytes=0,total_files=0;
 std::function<int(ProgressTracker&)> execute;
};
struct OverwriteDialog {
 using ViewFn=std::function<void()>;
 enum {D_CANCEL,D_OVERWRITE,D_RENAME};
 static inline std::wstring name;
 template<class... Args> static int AskSticky(const std::wstring& target,Args&&...){
    name=target;return D_OVERWRITE;
 }
};
void SetErrorFromStatus(proto::Status){assert(false);}
void SetLastError(int){assert(false);}
#define WINPORT(name) name
struct Backend {
 bool StorageIsCaseInsensitive(uint32_t){return true;}
 auto Stat(uint32_t h){return proto::Result<proto::ObjectEntry>::Success(objects.at(h));}
 std::function<void()> after_upload;
 std::string uploaded_name, downloaded_path;
 template<class F> proto::Status Download(uint32_t h,const std::string& path,F,proto::CancellationToken){
   assert(h==1);downloaded_path=path;
   std::ofstream(path)<<"abc";return proto::OkStatus();
 }
 bool NamesEqual(uint32_t,const std::string& a,const std::string& b){return !strcasecmp(a.c_str(),b.c_str());}
 std::map<uint32_t,proto::ObjectEntry> objects;unsigned uploads=0; bool supports_move=false; bool fail_rename=false, fail_delete=false, fail_upload=false;
 proto::Status Rename(uint32_t h,const std::string& s){if(fail_rename)return proto::Status::Failure(proto::ErrorCode::Io,"rename failed");objects[h].name=s;return proto::OkStatus();}
 proto::Status Delete(uint32_t h,bool){if(fail_delete)return proto::Status::Failure(proto::ErrorCode::Io,"delete failed");objects.erase(h);return proto::OkStatus();}
 proto::Status MoveObject(uint32_t h,uint32_t,uint32_t parent){if(supports_move){objects[h].parent=parent;return proto::OkStatus();}return proto::Status::Failure(proto::ErrorCode::Unsupported,"no MoveObject");}
 proto::Result<uint32_t> CopyObject(uint32_t,uint32_t,uint32_t){return proto::Result<uint32_t>::Failure(proto::ErrorCode::Unsupported,"no CopyObject");}
 proto::Result<std::vector<proto::ObjectEntry>> ListChildren(uint32_t,uint32_t parent){std::vector<proto::ObjectEntry> v;for(auto& p:objects)if(p.second.parent==parent)v.push_back(p.second);return proto::Result<decltype(v)>::Success(v);}
 proto::Result<uint32_t> MakeDirectory(const std::string&,uint32_t,uint32_t){return proto::Result<uint32_t>::Success(42);}
 template<class F> proto::Status Upload(const std::string& path,const std::string& name,uint32_t,uint32_t,F,proto::CancellationToken){
   uploaded_name=name;
   if(path==downloaded_path){std::string text;std::ifstream(path)>>text;assert(text=="abc");}
   ++uploads;
   if(fail_upload)return proto::Status::Failure(proto::ErrorCode::Cancelled,"cancelled");
   if(after_upload)after_upload();
   return proto::OkStatus();
 }
};
struct MTPPlugin {
 std::shared_ptr<Backend> _backend=std::make_shared<Backend>();
 struct RecursiveStats{uint64_t size=0,count=0;};
 enum {PPIF_SELECTED=2};struct PluginPanelItem{int Flags=PPIF_SELECTED;};
 struct HostFallbackItem{uint32_t src_handle;proto::ObjectEntry src_stat;uint32_t dst_storage_id,dst_parent;std::string dst_name;uint64_t total_bytes=0,total_files=0;uint32_t approved_handle=0;PluginPanelItem* source_item=nullptr;};
 struct DeviceCopyItem{uint32_t handle;proto::ObjectEntry stat;RecursiveStats rstats;std::string target_name;bool skip=false;std::optional<proto::ObjectEntry> overwrite;PluginPanelItem* source_item=nullptr;};
 struct DeviceCopyCtx{MTPPlugin* dst;std::vector<HostFallbackItem>* fallback;proto::Status* hard_err;bool move;uint32_t dst_storage,dst_parent;};
 void CheckWorkLifetime();
 bool Prepare(bool move,DeviceCopyItem& selected);
 RecursiveStats ComputeRecursiveStats(uint32_t,uint32_t){assert(false);}
 uint64_t ComputeRecursiveSize(uint32_t,uint32_t){assert(false);}
 OverwriteDialog::ViewFn ViewDeviceFileCallback(uint32_t,const std::string&){return {};}
 WorkUnit MakeDeviceCopyMoveUnit(const DeviceCopyItem&,const RecursiveStats&,const DeviceCopyCtx&);
 proto::Status DownloadRecursive(uint32_t,const std::string&,proto::CancellationToken,ProgressTracker*,const DownloadPlan&);
 proto::Status ManualCopyViaHostInline(uint32_t,const proto::ObjectEntry&,uint32_t,uint32_t,const std::string&,uint32_t,
                                        ProgressTracker&,DownloadPlan&,proto::CancellationToken,proto::CancellationSource*);
 int MoveFolder(const std::string&,ProgressTracker&);
 proto::Status UploadRecursive(const std::string&,const std::string&,uint32_t,uint32_t,proto::CancellationToken,proto::CancellationSource*,ProgressTracker*);
};
'''
prepare = r'''
bool MTPPlugin::Prepare(bool move,DeviceCopyItem& selected){
 auto* dst=this;
 std::vector<uint32_t> handles{1};
 std::string firstName=_backend->objects.at(1).name,user_path="b.txt",requested_name;
 uint32_t dst_storage=1,dst_parent=0;
 {
    struct {std::string basename;} resolved{user_path};
''' + section('plugins/mtp/src/MTPPlugin.cpp','        const bool trailing_sep = !user_path.empty()', '    // First pass: device CopyObject/MoveObject') + r'''
 assert(work.size()==1);
 selected=work.front();
 return false;
}
'''
move_folder = r'''
int MTPPlugin::MoveFolder(const std::string& localPath,ProgressTracker& progress){
 WorkUnit u;
 const auto fileName=std::string("folder");
 const bool isDir=true,move=true,needOverwriteDelete=false;
 uint32_t _current_storage_id=1,_current_parent=0;
 uint64_t fsize=0;
 int lastErr=0; auto *p_lastErr=&lastErr;
 proto::CancellationSource cancel;
 auto cancel_tok=cancel.Token(); auto *cs=&cancel;
 DestinationIndex existing({},false);auto *ebn=&existing;
''' + section('plugins/mtp/src/MTPPlugin.cpp','        u.execute = [this, fileName, localPath, isDir, fsize,',
              '        units.push_back(std::move(u));') + r'''
 return u.execute(progress);
}
'''
# Keep the real Item layout and add an observable member to count copies.
source='plugins/mtp/src/MTPPlugin.cpp'
lifetime = r'''
void MTPPlugin::CheckWorkLifetime(){
''' + section(source,'    struct Item {','    work.reserve(handles.size());').replace(
    'struct Item {', 'struct Item {CopyProbe probe;') + r'''
    std::vector<HostFallbackItem> fallback;
    auto hard_err=proto::OkStatus();
    uint32_t dst_storage=10,dst_parent=42;
    work.resize(64);
    for(size_t i=0;i<work.size();++i){
        work[i].handle=unsigned(i+1);
        work[i].new_name=std::string(512,'a')+std::to_string(i);
        work[i].rstats={100+i,i};
        work[i].skip=i%2==1;
    }
    CopyProbe::copies=0;
''' + section(source,'        struct Ctx {','        auto result = RunBatch(') + r'''
    auto queued=units;
    units.clear();
    assert(CopyProbe::copies==0 && queued.size()==work.size());
    ProgressTracker tr;
    for(size_t i=0;i<queued.size();++i){
        assert(queued[i].execute(tr)==0);
        if(work[i].skip)continue;
        const auto& item=fallback.back();
        assert(item.src_handle==i+1 && item.dst_name==work[i].new_name);
        assert(item.total_bytes==100+i && item.total_files==std::max<size_t>(1,i));
    }
    assert(hard_err.ok && fallback.size()==32 && CopyProbe::copies==0);
}
'''
main = r'''
int main(int argc,char** argv){
 tempdir=argv[1];
 MTPPlugin p;ProgressTracker tr;
 p.CheckWorkLifetime();
 proto::ObjectEntry src;src.handle=1;src.name="same.txt";src.size=3;src.parent=100;
 proto::ObjectEntry dst=src;dst.handle=2;dst.parent=0;
 p._backend->objects={{1,src},{2,dst}};
 std::map<std::string,proto::ObjectEntry> existing={{dst.name,dst}};
 std::vector<MTPPlugin::HostFallbackItem> fallback;auto err=proto::OkStatus();
 MTPPlugin::DeviceCopyCtx ctx{&p,&fallback,&err,false,1,0};
 MTPPlugin::DeviceCopyItem item{1,src,{3,1},"",false,dst};
 MTPPlugin::PluginPanelItem row;item.source_item=&row;
 auto self=item;self.overwrite=src;
 auto move=ctx;move.move=true;move.dst_parent=src.parent;
 p._backend->supports_move=true;
 assert(p.MakeDeviceCopyMoveUnit(self,{3,1},move).execute(tr)==0);
 assert(p._backend->objects.at(1).name==src.name && fallback.empty());
 assert(row.Flags==MTPPlugin::PPIF_SELECTED);
 auto direct=item;direct.overwrite.reset();
 auto directCtx=move;directCtx.dst_parent=101;
 assert(p.MakeDeviceCopyMoveUnit(direct,{3,1},directCtx).execute(tr)==0);
 assert(row.Flags==0 && p._backend->objects.at(1).parent==101);
 p._backend->objects[1]=src;row.Flags=MTPPlugin::PPIF_SELECTED;
 p._backend->supports_move=false;
 auto unit=p.MakeDeviceCopyMoveUnit(item,{3,1},ctx);int rc=unit.execute(tr);
 printf("MTP Unsupported CopyObject: rc=%d fallback=%zu original_destination_exists=%d\n",rc,fallback.size(),int(p._backend->objects.count(2)));
 assert(rc==0 && fallback.size()==1 && p._backend->objects.count(2) && p._backend->objects.at(2).name==dst.name);
 assert(fallback.front().approved_handle==2 && fallback.front().source_item==&row && row.Flags==MTPPlugin::PPIF_SELECTED);
 // Both overwrite and free-name transfers must keep the requested name on fallback.
 for(bool moving:{false,true})for(bool conflict:{false,true}){
    if(conflict)p._backend->objects.at(2).name="b.txt";
    OverwriteDialog::name.clear();
    MTPPlugin::DeviceCopyItem renamed{};
    assert(!p.Prepare(moving,renamed));
    assert(renamed.target_name=="b.txt" && bool(renamed.overwrite)==conflict);
    assert(OverwriteDialog::name==(conflict?L"b.txt":L""));
    ctx.move=moving;fallback.clear();
    auto job=p.MakeDeviceCopyMoveUnit(renamed,{3,1},ctx);
    assert(job.display_name==L"b.txt" && job.execute(tr)==0);
    assert(fallback.size()==1 && fallback.front().dst_name=="b.txt" && fallback.front().approved_handle==(conflict?2:0));
    assert(p._backend->objects.at(1).name==src.name);
    const auto& task=fallback.front();
    auto host=[&]{
       DownloadPlan plan;proto::CancellationSource cancel;
       return p.ManualCopyViaHostInline(task.src_handle,task.src_stat,task.dst_storage_id,task.dst_parent,
            task.dst_name,task.approved_handle,tr,plan,cancel.Token(),&cancel);
    };
    p._backend->fail_upload=true;
    assert(!host().ok && p._backend->objects.at(2).name==(conflict?"b.txt":dst.name));
    assert(!std::filesystem::exists(p._backend->downloaded_path));
    p._backend->fail_upload=false;
    assert(host().ok && p._backend->uploaded_name=="b.txt");
    assert(!std::filesystem::exists(p._backend->downloaded_path));
    p._backend->objects[2]=dst;
    p._backend->uploads=0;
 }
 ctx.move=false;
 auto intruder=dst;intruder.handle=3;intruder.name="SAME.TXT";
 p._backend->objects[3]=intruder;
 auto replace=[&](uint32_t approved,std::vector<proto::ObjectEntry> children){
   return ReplaceApprovedMtpObject(*p._backend,children,1,dst.name,approved,"backup",[&](){
     ++p._backend->uploads;return proto::OkStatus();
   });
 };
 assert(!replace(0,{intruder}).ok && !replace(2,{intruder}).ok);
 assert(!replace(2,{}).ok && !replace(2,{dst,intruder}).ok);
 assert(!p._backend->uploads && p._backend->objects.count(2) && p._backend->objects.count(3));
 assert(replace(0,{}).ok && replace(2,{dst}).ok);
 assert(!p._backend->objects.count(2) && p._backend->objects.count(3));
 p._backend->objects[2]=dst;
 assert(!MoveMtpObjectAs(*p._backend,src,1,0,"new").ok && p._backend->objects.at(1).name==src.name);
 auto sibling=src;sibling.handle=4;sibling.name="NEW";p._backend->objects[4]=sibling;
 p._backend->supports_move=true;
 assert(!MoveMtpObjectAs(*p._backend,src,1,0,"new").ok && p._backend->objects.at(1).name==src.name);
 p._backend->objects.erase(4);
 assert(MoveMtpObjectAs(*p._backend,src,1,0,"new").ok);
 assert(p._backend->objects.at(1).name=="new" && p._backend->objects.at(1).parent==0);
 p._backend->objects.at(1)=src;
 proto::CancellationSource cs;
 auto status=p.UploadRecursive(argv[1],"folder",1,0,cs.Token(),&cs,&tr);
 printf("MTP directory with regular file+symlink: success=%d uploaded_entries=%u (expected 2 or explicit rejection)\n",status.ok,p._backend->uploads);
 assert(!status.ok && status.code==proto::ErrorCode::Unsupported);
 assert(access((std::string(argv[1])+"/link").c_str(),F_OK)==0);
 assert(unlink((std::string(argv[1])+"/link").c_str())==0);
 p._backend->fail_upload=true;
 status=p.UploadRecursive(argv[1],"folder",1,0,cs.Token(),&cs,&tr);
 assert(!status.ok && status.code==proto::ErrorCode::Cancelled);
 p._backend->fail_upload=false;
 status=p.UploadRecursive(argv[1],"folder",1,0,cs.Token(),&cs,&tr);
 assert(status.ok);
 fail_read=true;
 status=p.UploadRecursive(argv[1],"folder",1,0,cs.Token(),&cs,&tr);
 assert(!status.ok && status.code==proto::ErrorCode::Io);fail_read=false;
 fail_stat=true;
 status=p.UploadRecursive(argv[1],"folder",1,0,cs.Token(),&cs,&tr);
 assert(!status.ok && status.code==proto::ErrorCode::Io);fail_stat=false;
 const auto late=std::string(argv[1])+"/late";
 p._backend->after_upload=[&]{std::ofstream(late)<<"new";};
 assert(p.MoveFolder(argv[1],tr)==EBUSY);
 assert(!access(late.c_str(),F_OK) && !access((std::string(argv[1])+"/file").c_str(),F_OK));
 p._backend->after_upload={};
 assert(p.MoveFolder(argv[1],tr)==0 && access(argv[1],F_OK)!=0);
 for(bool exception:{false,true}){
    auto failed=ReplaceMtpObject(*p._backend,&dst,"backup-name",[&]()->proto::Status{
        p._backend->fail_rename=true;
        if(exception)throw std::runtime_error("upload exception");
        return proto::Status::Failure(proto::ErrorCode::Io,"upload error");
    });
    assert(!failed.ok && failed.message.find(exception?"upload exception":"upload error")!=std::string::npos);
    assert(failed.message.find("rename failed")!=std::string::npos && failed.message.find("backup-name")!=std::string::npos);
    assert(p._backend->objects.at(2).name=="backup-name");
    p._backend->fail_rename=false;p._backend->objects.at(2)=dst;
 }
 // Backup failure must not execute a replacement or delete the old object.
 p._backend->fail_rename=true;bool executed=false;
 auto st=ReplaceMtpObject(*p._backend,&dst,"backup",[&](){executed=true;return proto::OkStatus();});
 assert(!st.ok && !executed && p._backend->objects.at(2).name==dst.name);
 p._backend->fail_rename=false;
 st=ReplaceMtpObject(*p._backend,&dst,"backup",[](){return proto::Status::Failure(proto::ErrorCode::Io,"upload failed");});
 assert(!st.ok && p._backend->objects.at(2).name==dst.name);
 p._backend->fail_delete=true;
 st=ReplaceMtpObject(*p._backend,&dst,"backup",[](){return proto::OkStatus();});
 assert(!st.ok && p._backend->objects.at(2).name=="backup");
 p._backend->fail_delete=false;p._backend->objects.at(2)=dst;
 st=ReplaceMtpObject(*p._backend,&dst,"backup",[](){return proto::OkStatus();});
 assert(st.ok && !p._backend->objects.count(2));
}
'''

import tempfile
with tempfile.TemporaryDirectory(prefix='mtp-regression-') as tmp:
    fixture=Path(tmp)
    (fixture/'file').write_bytes(b'data')
    (fixture/'link').symlink_to('file')
    main=main.replace('argv[1]', 'argv[2]').replace('tempdir=argv[2]', 'tempdir=argv[1]')
    unit=section('plugins/mtp/src/MTPPlugin.cpp','WorkUnit MTPPlugin::MakeDeviceCopyMoveUnit(', 'proto::Status MTPPlugin::RunHostFallbackBatch(')
    upload=section('plugins/mtp/src/MTPPlugin.cpp','proto::Status MTPPlugin::DownloadRecursive(', 'WorkUnit MTPPlugin::MakeDeviceCopyMoveUnit(')
    check('MTP self-move, fallback, upload cleanup and overwrite rollback', prefix+prepare+unit+upload+move_folder+lifetime+main, [str(fixture)])
