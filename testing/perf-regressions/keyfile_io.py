"""INI publication failure paths and position cache lifetime on disposable files."""
from common import ROOT, check

cache = (ROOT / 'far2l/src/hist/poscache.cpp').read_text()
# Use literal keys for the profile-independent tests instead of canonicalizing viewer paths.
cache = (cache[cache.index('FilePositionCache::FilePositionCache'):cache.index('static void MakeSectionName')]
         + 'static void MakeSectionName(const wchar_t* name,std::string& section){section=Wide2MB(name);}\n'
         + cache[cache.index('static size_t ParamCountToSave'):])
check('INI read, publish, and viewer/editor position storage', r'''
#include <algorithm>
#include <cassert>
#include <climits>
#include <iostream>
#include <fstream>
#include <filesystem>
#include <unistd.h>
#include <fcntl.h>
#include "KeyFileHelper.h"
#include "ScopeHelpers.h"
#include "utils.h"
#include "os_call.hpp"

static int sleeps, reads, closeFailures, errors;
static bool failClose, failRead, retry, rewrite;
// Model a filesystem reporting subsecond changes even on coarse test volumes.
static int metadataMode;
static void stamp(struct stat *st){
    if (!metadataMode) return;
    st->st_mtim = {1700000000, reads && metadataMode==1 ? 800000000L : 100000000L};
    st->st_ctim = {1700000000, reads && metadataMode==2 ? 800000000L : 100000000L};
    st->st_atim = {1700000000, reads ? 800000000L : 100000000L};
}
int test_fstat(int fd,struct stat *st){
    int rc=::fstat(fd,st);
    if(!rc)stamp(st);
    return rc;
}
int test_stat(const char *path,struct stat *st){
    int rc=::stat(path,st);
    if(!rc)stamp(st);
    return rc;
}
int test_close(int fd){
    int r=::close(fd);
    if(!r && failClose){++closeFailures;errno=EIO;return -1;}
    return r;
}
int test_sleep(unsigned){++sleeps;return 0;}
ssize_t test_read(int f,void *b,size_t n){
    ++reads;
    if(failRead){errno=EIO;return -1;}
    if(rewrite && reads==1){
        const auto count=::read(f,b,n-3);
        assert(count>0);
        std::ofstream("settings.ini")<<"[Display]\nTitle=other\n";
        return count;
    }
    if(retry && reads==1){errno=EINTR;return -1;}
    if(retry && reads==2){
        std::ofstream("next.ini")<<"[Display]\nTitle=fresh\n";
        assert(!rename("next.ini","settings.ini"));
    }
    return ::read(f,b,n);
}
#define usleep test_sleep
#define close test_close
#define read test_read
#define fstat(fd,st) test_fstat(fd,st)
#define stat(path,st) test_stat(path,st)
static int syncError;
static bool failPublish;
static int syncFile(int fd) {
    if (syncError) {
        errno = syncError;
        syncError = 0;
        return -1;
    }
    return fsync(fd);
}
static int test_rename(const char *from, const char *to) {
    if (failPublish) {
        failPublish = false;
        errno = EACCES;
        return -1;
    }
    return ::rename(from, to);
}
#define rename test_rename
#define fsync syncFile
#include "utils/src/KeyFileHelper.cpp"
#undef fsync
#undef rename
#undef stat
#undef fstat
#include "utils/src/ScopeHelpers.cpp"
#include "utils/src/StrPrintf.cpp"
#include "utils/src/WideMB.cpp"
#include "utils/src/IntStrConv.cpp"
#include "utils/src/FcntlHelpers.cpp"
#include "utils/src/utils.cpp"
#undef usleep
#undef read
#undef close
void Panic(const char*, ...) noexcept {std::abort();}
#include "far2l/src/hist/poscache.hpp"
struct Settings {int MaxPositionCache=2048; struct {bool SavePos=true;} EdOpt,ViOpt;} Opt;
void ConfigOptAssertLoaded(){}
std::string InMyConfig(const char*,bool){return "pos.ini";}
''' + cache + r'''
static void expect(bool ok,const char* condition) {
    if(!ok){++errors;std::cerr<<"FAILED "<<condition<<std::endl;}
}
std::string contents(const std::string& path){
    std::ifstream f(path);return {std::istreambuf_iterator<char>(f),{}};
}
void checkINI(){
    assert(!mkdir(".editorconfig",0700));
    KeyFileReadHelper dir(".editorconfig");
    expect(!dir.IsLoaded() && !reads && !sleeps,"directory is not a settings file");
    std::ofstream("settings.ini")<<"[Display]\nTitle=value\n";
    failRead=true;reads=sleeps=0;
    KeyFileReadHelper bad("settings.ini");
    expect(!bad.IsLoaded() && reads==1 && sleeps==0,"persistent read error is not retried");
    failRead=false;retry=true;reads=sleeps=0;
    KeyFileHelper w("settings.ini");w.DisableAutoSave();
    retry=false;
    assert(w.GetString("Display","Title")=="fresh" && reads==3);
    // Change the title in place between short reads, keeping size and mtime seconds.
    for (metadataMode=1;metadataMode<=3;++metadataMode){
        std::ofstream("settings.ini")<<"[Display]\nTitle=fresh\n";
        reads=sleeps=0;
        rewrite=metadataMode!=3;
        KeyFileReadHelper snapshot("settings.ini");
        expect(snapshot.GetString("Display","Title")== (rewrite ? "other" : "fresh"),"mixed INI generation");
        expect(sleeps==(rewrite ? 1 : 0),"retry only writes, not access time changes");
    }
    metadataMode=0;
    const auto temp="settings.ini."+std::to_string(getpid())+"-";
    std::ofstream(temp+"1")<<"unrelated";
    assert(!mkdir((temp+"2").c_str(),0700));
    w.SetString("Display","Title","changed");
    assert(w.Save());
    expect(contents(temp+"1")=="unrelated","preserve occupied file");
    w.SetString("Display","Title","second");
    assert(w.Save());
    expect(std::filesystem::is_directory(temp+"2"),"preserve occupied directory on open failure");
    assert(w.Save());
    w.SetString("Display","Title","final");
    const auto previous=contents("settings.ini");
    syncError=ENOSPC;
    expect(!w.Save() && !syncError && contents("settings.ini")==previous,
           "retain previous settings after sync failure");
    failPublish=true;
    expect(!w.Save() && !failPublish && contents("settings.ini")==previous,
           "retain previous settings after rename failure");
    failClose=true;
    const bool saved=w.Save();
    failClose=false;
    expect(!saved && closeFailures==1 && contents("settings.ini")==previous,"respect close errors");
    assert(w.Save() && KeyFileReadHelper("settings.ini").GetString("Display","Title")=="final");
    for(auto& child:std::filesystem::directory_iterator(".")){
        auto n=child.path().filename().string();
        if(n.find(temp)==0)assert(n==temp+"1" || n==temp+"2");
    }
    // Exhaust the collision budget without giving the save ownership of any name.
    const auto first = s_tmp_uniq.load() + 1;
    for (unsigned i=0; i<32; ++i)
        std::ofstream(temp + std::to_string(first+i)) << "occupied";
    w.SetString("Display", "Title", "after collisions");
    assert(!w.Save());
    assert(KeyFileReadHelper("settings.ini").GetString("Display","Title")=="final");
    for (unsigned i=0; i<32; ++i)
        assert(contents(temp + std::to_string(first+i)) == "occupied");
    assert(w.Save(true));
    assert(KeyFileReadHelper("settings.ini").GetString("Display","Title")=="after collisions");
}
void checkPositions(FilePositionCacheKind kind){
    auto &enabled=kind==FPCK_VIEWER?Opt.ViOpt.SavePos:Opt.EdOpt.SavePos;
    std::ofstream("pos.ini")<<"[old]\nPar=00\n";
    enabled=false;
    {
        FilePositionCache a(kind);
        a.ResetPosition(L"old");
        PosCache p{};
        assert(!a.GetPosition(L"old",p));
        p.Param[0] = 123;
        a.AddPosition(L"session", p);
        PosCache restored{};
        assert(a.GetPosition(L"session", restored) && restored.Param[0] == 123);
        assert(!KeyFileReadHelper("pos.ini").HasSection("session"));
        KeyFileHelper b("pos.ini");
        b.SetString("other","Par","ABCDEF");assert(b.Save());
        assert(KeyFileReadHelper("pos.ini").GetString("other","Par")=="ABCDEF");
    }
    expect(KeyFileReadHelper("pos.ini").GetString("other","Par")=="ABCDEF","disabled cache must not overwrite newer file on exit");
    assert(!KeyFileReadHelper("pos.ini").HasSection("session"));
    enabled=true;
    {
        FilePositionCache retry(kind);
        retry.ResetPosition(L"other");
        syncError=EIO;
    }
    expect(!syncError && !KeyFileReadHelper("pos.ini").HasSection("other"),
           "enabled cache retries one failed save at shutdown");
    for(int count:{0,1,3,-20,INT_MAX}){
        Opt.MaxPositionCache=count;
        {
            KeyFileHelper ini("pos.ini",false);
            for(int i=1;i<=21;++i)ini.SetULL(std::to_string(i),"TS",i);
            assert(ini.Save());
        }
        PosCache p{};p.Param[0]=10;
        FilePositionCache c(kind);
        c.AddPosition(L"new",p);
        KeyFileReadHelper result("pos.ini");
        // The limit is applied before the current position is appended.
        const size_t retained = count >= 0 && count <= 3 ? size_t(count) : 21u;
        expect(result.SectionsCount() == retained + 1, "bounded eviction and invalid limits");
        assert(result.HasSection("new"));
        for (size_t i=1; i<=21; ++i)
            assert(result.HasSection(std::to_string(i)) == (i > 21 - retained));
    }
    Opt.MaxPositionCache=2048;
}
int main(int argc,char**argv){
    assert(!chdir(argv[1]));
    checkINI();
    checkPositions(FPCK_VIEWER);checkPositions(FPCK_EDITOR);
    assert(!errors);
}
''')
