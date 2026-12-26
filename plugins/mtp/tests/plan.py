from pathlib import Path
import sys
sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[3] / 'testing/perf-regressions'))
from common import ROOT, section, check

index = (ROOT / 'plugins/mtp/src/DestinationIndex.h').read_text()
index = index.replace('#pragma once', 'static int probes;').replace('"Types.h"', '"plugins/mtp/src/Types.h"')
index = index.replace('for (auto i : it->second) {', 'for (auto i : it->second) { ++probes;')
download = section('plugins/mtp/src/MTPPlugin.cpp', 'proto::Status MTPPlugin::DownloadRecursive(',
                   'proto::Status MTPPlugin::UploadRecursive(')
check('MTP name reservations, snapshot ownership, traversal and move verification', index + r'''
#include "plugins/mtp/src/DownloadPlan.h"
#include "utils/src/StagedFile.cpp"
#include <cassert>
#include <cstdio>
#include <sys/stat.h>
using namespace proto;
using Listing = std::vector<ObjectEntry>;
struct Backend {
    int reads=0, downloads=0;
    ObjectEntry root{1,1,0,"root",true};
    std::map<uint32_t, Listing> dirs;
    CancellationSource* interrupt=nullptr;
    auto ListChildren(uint32_t, uint32_t h) {
        ++reads;
        if (interrupt) interrupt->Cancel();
        return Result<Listing>::Success(dirs.at(h));
    }
    auto Stat(uint32_t h) { assert(h==1); return Result<ObjectEntry>::Success(root); }
    template<class Callback>
    Status Download(uint32_t h,const std::string&,Callback,CancellationToken) {
        ++downloads; assert(h==200); return OkStatus();
    }
};
struct ProgressTracker {
    void Tick(uint64_t,uint64_t,const std::string&) {}
    void CompleteFile(uint64_t n) { assert(n==44); }
};
std::string JoinPath(const std::string& p, const std::string& name) { return p+"/"+name; }
struct MTPPlugin {
    Backend* _backend;
    Status DownloadRecursive(uint32_t,const std::string&,CancellationToken,ProgressTracker*,const DownloadPlan&);
};
''' + download + r'''
int main(int, char** argv) {
    Listing src(10000);
    for (size_t i=0;i<src.size();++i) src[i].name="filename-"+std::to_string(i);
    src[0].name="Ab"; src[1].name="ab"; src[2].name="a(2).txt";
    src[1].summary.assign(4096, 'z');
    auto* data=src.data(); auto* text=src[1].summary.data();
    DestinationIndex idx(std::move(src),true);
    assert(data==idx.Entries().data() && idx.Find("ab")==data+1 && idx.Find("AB")==data);
    assert(idx.Find("ab")->summary.data()==text && probes>0);
    probes=0;
    for (int i=0;i<100;++i) assert(!idx.Find("missing"+std::to_string(i)));
    assert(probes==0);
    printf("Single snapshot: %zu bytes of entries, %d candidate visits on 100 misses\n",
           idx.Entries().size()*sizeof(ObjectEntry),probes);
    idx.Invalidate("aB"); assert(!idx.Find("ab") && !idx.Find("Ab"));
    assert(idx.Reserve("a.txt") && !idx.Reserve("A.TXT") && idx.Reserve("A(3).txt"));
    assert(idx.FindFreeName("a.txt")=="a(4).txt" && idx.FindFreeName("A.txt")=="A(5).txt");
    assert(idx.Reserve("ФАЙЛ") && !idx.Reserve("файл"));
    DestinationIndex repeated({},true);
    for(int n=2; n<1000; ++n)
        assert(repeated.FindFreeName("File.txt")=="File("+std::to_string(n)+").txt");
    assert(repeated.FindFreeName("file.txt").empty());
    DestinationIndex exact({},false);
    assert(exact.Reserve("ФАЙЛ") && exact.Reserve("файл"));
    assert(exact.Reserve("A.txt") && exact.Reserve("a.txt"));
    for (int n=2;n<1000;++n) assert(exact.Reserve("a("+std::to_string(n)+").txt"));
    assert(exact.FindFreeName("a.txt").empty() && exact.FindFreeName("A.txt")=="A(2).txt");

    Backend b; MTPPlugin plugin{&b}; CancellationSource cancel;
    for (unsigned i=2;i<=101;++i) {
        b.dirs[1].push_back({i,1,1,"child"+std::to_string(i),true});
        b.dirs[i]={};
    }
    b.dirs[2].push_back({200,1,2,"file"});
    b.dirs[2].back().size=44;
    DownloadPlan plan;
    assert(plan.Scan(b,1,1,cancel.Token()).ok && plan.bytes==44 && plan.files==1);
    ProgressTracker tracker;
    assert(plugin.DownloadRecursive(1,JoinPath(argv[1],"copy"),cancel.Token(),&tracker,plan).ok);
    assert(b.reads==101 && b.downloads==1);
    assert(plan.Unchanged(b,b.root,cancel.Token()) && b.reads==202);
    std::reverse(b.dirs[1].begin(),b.dirs[1].end());
    assert(plan.Unchanged(b,b.root,cancel.Token()));
    const auto saved=b.dirs[1][1];
    b.dirs[1][1]=b.dirs[1][0];
    assert(!plan.Unchanged(b,b.root,cancel.Token()));
    b.dirs[1][1]=saved;
    b.dirs[2][0].mtime_epoch++;
    assert(!plan.Unchanged(b,b.root,cancel.Token()));
    b.dirs[2][0].mtime_epoch--;
    b.dirs[101].push_back({201,1,101,"new"});
    assert(!plan.Unchanged(b,b.root,cancel.Token()));
    b.interrupt=&cancel;
    assert(DownloadPlan{}.Scan(b,1,1,cancel.Token()).code==ErrorCode::Cancelled);
    assert(!plugin.DownloadRecursive(1,JoinPath(argv[1],"cancel"),cancel.Token(),nullptr,plan).ok);
    assert(!plan.Unchanged(b,b.root,cancel.Token()));
    CancellationSource next;
    b.interrupt=nullptr; b.dirs[1]={b.root};
    assert(!DownloadPlan{}.Scan(b,1,1,next.Token()).ok);
    b.dirs[1]={{2,1,1,".."}};
    assert(!DownloadPlan{}.Scan(b,1,1,next.Token()).ok);
    for(unsigned i=1;i<=130;++i) b.dirs[i]={{i+1,1,i,"sub",true}};
    assert(!DownloadPlan{}.Scan(b,1,1,next.Token()).ok);
}
''')

# Count outstanding C++ allocation bytes at the peak, excluding allocator
# overhead. Use the same listing for the previous copy and the positional index.
check('MTP index peak allocation', r'''
#include "plugins/mtp/src/DestinationIndex.h"
#include <cassert>
#include <cstdio>
#include <cstdlib>
#include <cstddef>
#include <new>
struct alignas(std::max_align_t) Header {size_t size;};
static size_t live,peak;
void* operator new(size_t n) {
    auto* p=static_cast<Header*>(std::malloc(sizeof(Header)+n));
    if(!p) throw std::bad_alloc();
    p->size=n;live+=n;peak=std::max(live,peak);
    return p+1;
}
void operator delete(void* data) noexcept {
    if(data){auto* p=static_cast<Header*>(data)-1; live-=p->size;std::free(p);}
}
void operator delete(void* data,size_t) noexcept {::operator delete(data);}
int main(){
    std::vector<proto::ObjectEntry> children(10000);
    for (int i=0;i<10000;++i) children[i].name="name-"+std::to_string(i);
    const size_t base=live;
    peak=live;
    {
        std::unordered_map<std::string,proto::ObjectEntry> previous;
        for (const auto& entry:children) previous[entry.name]=entry;
        assert(previous.size()==10000);
    }
    size_t before=peak-base;
    assert(live==base);
    peak=base;
    DestinationIndex index(std::move(children),true);
    size_t after=peak-base;
    printf("Peak additional index bytes: %zu -> %zu\n",before,after);
    assert(after<before && index.Find("NAME-123"));
}
''')
