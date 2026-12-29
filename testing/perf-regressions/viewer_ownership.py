"""Inject a size query failure and interrupt a live Quick View worker."""
from common import check, section

check('Hexitor mode changes release only successfully opened replacement handles', r'''
#include <cassert>
#include <cerrno>
#include <cstdint>
using DWORD = unsigned;
using HANDLE = int;
using UINT64 = uint64_t;
enum {INVALID_HANDLE_VALUE = -1, ERROR_SUCCESS = 0};
int opened = 0, closed = 0, error = 0;
void CloseHandle(HANDLE h) { assert(h == 2 || h == 1); ++closed; }
struct file {
    struct Name { const wchar_t* c_str(){return L"sample";} } _name;
    int _handle = 1;
    bool _rw_mode = false;
    UINT64 _size = 5;
    bool is_read_only(const wchar_t*) {return false;}
    void clear_read_only(const wchar_t*) {}
    DWORD open_file(bool write, HANDLE& h) {
        assert(write);
        if (error == ENOENT) return error;
        ++opened; h = 2; return 0;
    }
    DWORD get_file_size(HANDLE h, UINT64& n) {
        assert(h == 2);
        if (error) return error;
        n = 8; return 0;
    }
    void close() {CloseHandle(_handle);}
    DWORD switch_mode();
};
''' + section('plugins/hexitor/src/file.cpp', 'DWORD file::switch_mode()', 'DWORD file::read(') + r'''
int main(){
    file f;
    error = EIO;
    for (int retry = 0; retry < 3; ++retry) {
        assert(f.switch_mode()==EIO && f._handle==1 && !f._rw_mode && f._size==5);
        assert(opened==closed);
    }
    error = ENOENT;
    assert(f.switch_mode()==ENOENT && opened==closed && f._handle==1);
    error = 0;
    assert(f.switch_mode()==0 && f._handle==2 && f._rw_mode && f._size==8 && opened==closed);
}
''')

check('ImageViewer changes and dismissal interrupt ongoing Quick View work', r'''
#include <mutex>
#include <atomic>
#include <condition_variable>
#include <thread>
#include <optional>
#include <string>
#include <vector>
#include <chrono>
#include <cstring>
#include <cassert>
#include <type_traits>
using DWORD=unsigned;
struct FS {int DispatchInterThreadCalls(){return 0;}}g_fsf;
struct SMALL_RECT{int Left,Top,Right,Bottom;};
void RectReduce(SMALL_RECT&){}
struct Threaded {
    std::thread t;
    void StartThread(){t=std::thread([this]{ThreadProc();});}
    virtual void* ThreadProc()=0;
    bool WaitThread(DWORD tmo){if(!tmo)return false;t.join();return true;}
};
enum class ImageOpResult{OK};
std::atomic<int> calls{0}, cancelled{0};
struct ImageView {
    template<class Files> ImageView(int,Files&){}
    template<class Flag> ImageOpResult Setup(SMALL_RECT&,Flag* flag) {
        static_assert(std::is_same_v<std::remove_const_t<Flag>, std::atomic<bool>>);
        ++calls;
        while (!flag->load()) std::this_thread::yield();
        ++cancelled;
        return ImageOpResult::OK;
    }
};
''' + section('plugins/ImageViewer/src/ImageAtQV.cpp','class ImageAtQV :','///////////') + r'''
int main(){
    SMALL_RECT rc{0,0,1,1};
    {
        ImageAtQV qv("a",rc);
        while (!calls.load()) std::this_thread::yield();
        qv.Update("b",rc);
        while (calls.load()<2) std::this_thread::yield();
        assert(cancelled==1);
    }
    assert(calls==2 && cancelled==2);
}
''')

check('ImageViewer isolates quick-view errors and never polls an unstarted process', r'''
#include <atomic>
#include <cassert>
#include <cerrno>
#include <cstdarg>
#include <cstdio>
#include <string>
#define FN_PRINTF_ARGS(n)
enum {COMMAND_TIMEOUT_BEFORE_MESSAGE=300, COMMAND_TIMEOUT_CHECK_CANCEL=100};
std::string StrPrintfV(const char*,va_list){return {};}
void PurgeAccumulatedInputEvents(){}
struct ToolExec {
    bool start=true;
    int delay=0, error=0, polls=0, dialogs=0, killed=0;
    std::atomic<bool> changed{false};
    const std::atomic<bool>* _cancel=&changed;
    bool Start(){return start;}
    bool Wait(int=-1){++polls;return delay--<=0;}
    void KillAndWait(){++killed;}
    int ExecError(){++polls;return error;}
    void ErrorDialog(const char*,int){++dialogs;}
    bool ProgressDialog(const std::string&,const std::string&,const char*,const std::string&){++dialogs;return false;}
    bool Run(const std::string&,const std::string&,const char*,const char*,...);
    bool run(){return Run("sample","64","missing","test");}
};
''' + section('plugins/ImageViewer/src/ToolExec.cpp','bool FN_PRINTF_ARGS(5) ToolExec::Run(', 'void *ToolExec::ThreadProc(') + r'''
int main(){
    ToolExec missing; missing.error=ENOENT;
    assert(!missing.run());
    ToolExec rejected; rejected.start=false;
    const bool success=rejected.run();
    assert(!missing.dialogs && !rejected.polls && !success);
    ToolExec delayed; delayed.delay=1; delayed.error=ENOENT;
    assert(!delayed.run() && delayed.dialogs==0);
    ToolExec cancelled; cancelled.delay=1; cancelled.changed=true;
    assert(!cancelled.run() && cancelled.killed==1);
    ToolExec full; full.error=ENOENT; full._cancel=nullptr;
    assert(!full.run() && full.dialogs==1);
    ToolExec ok; assert(ok.run() && !ok.dialogs);
}
''')
