"""Follow-up checks use the same sources as the release build."""
from common import check, section

check('File limits, close failure, numbers, strings, traversal and viewer positions', r'''
#include <cassert>
#include <climits>
#include <fstream>
#include <stdexcept>
#include <unistd.h>
#include "utils/src/ScopeHelpers.cpp"
#include "utils/src/StrPrintf.cpp"
#include "utils/src/WideMB.cpp"
#include "utils/src/IntStrConv.cpp"
#include "utils/src/FcntlHelpers.cpp"
#include "utils/src/utils.cpp"
#include "utils/src/PathParts.cpp"
#include "utils/src/StringConfig.cpp"
#include "utils/src/StackSerializer.cpp"
#include "utils/src/base64.cpp"
void Panic(const char*, ...) noexcept { std::abort(); }
int reads;
ssize_t test_read(int fd, void* data, size_t count) {
    ++reads;
    if (reads==1) {errno=EINTR; return -1;}
    if (reads==3) {errno=EIO; return -1;}
    return read(fd,data,count);
}
int test_close(int fd) {close(fd); errno=ENOSPC; return -1;}
#define read test_read
#include "utils/src/ReadWholeFile.cpp"
#undef read
#define close test_close
#include "utils/src/WriteWholeFile.cpp"
#undef close
''' + section('far2l/src/viewer.cpp','static int64_t ViewerPosition(', 'void Viewer::GoTo(') + r'''
std::wstring macro(int radix) {
    struct Num { int toInteger() {return n;} int n; } R{radix};
''' + section('far2l/src/macro/macro.cpp','wchar_t value[66];\n\t\tint Radix', 'Ret = true;') + r'''
    return _i64tow(INT64_MIN,value,Radix);
}
int main(int, char** argv) {
    assert(!chdir(argv[1]));
    std::ofstream("data") << std::string(8192,'x');
    std::string s="a";
    assert(!ReadWholeFile("data",s,8192) && reads==3 && s.size()==4097);
    s="prefix";
    assert(ReadWholeFile("data",s,7) && s=="prefixx");
    assert(ReadWholeFile("data",s,2) && s=="prefixx");
    assert(!WriteWholeFile("write","123",3,0600) && errno==ENOSPC);
    assert(ViewerPosition(0,0,85,false,true)==0);
    for(auto size : {100,200,400}) {
        assert(ViewerPosition(size,18,-5,true,false)==13);
        assert(ViewerPosition(size,18,5,true,false)==23);
        assert(ViewerPosition(size,0,25,false,true)==size/4);
        assert(ViewerPosition(size,size,-25,true,true)==size*3/4);
    }
    assert(ViewerPosition(INT64_MAX,0,100,false,true)==INT64_MAX);
    assert(ViewerPosition(103,0,50,false,true)==52);
    wchar_t result[66];
    assert(std::wstring(_itow(INT_MIN,result,10))==std::to_wstring(INT_MIN));
    for (int base : {-1,0,1,10,37}) assert(macro(base)==std::to_wstring(INT64_MIN));
    assert(macro(2)==L"-1"+std::wstring(63,L'0'));
    size_t pos=2;
    assert(DecToLongLong("x:-42!",6,&pos)==-42 && pos==5);
    assert(ThousandSeparatedString(1234567890)==L"1" L"\x60" L"234\x60" L"567\x60" L"890");
    assert(!IsPathIn(L"ab",L"a") && IsPathIn(L"a/b",L"a") && IsPathIn(L"/ab",L"/"));
    std::string name=u8"Привет"; AbbreviateString(name,6); assert(name==u8"Привет");
    StringConfig config;
    config.SetString("s",std::string("A\0B",3));
    assert(StringConfig(config.Serialize()).GetString("s")==std::string("A\0B",3));
    StackSerializer stack;
    stack.PushNum(uint32_t(0xffffffff));
    auto previous=s;
    try {stack.PopStr(s); assert(false);} catch(const std::range_error&) {}
    assert(s==previous);
    std::string path="a/";
    for(int i=0;i<50000;++i)path+="b/.././";
    PathParts parts; parts.Traverse(path+"c"); parts.Traverse("../d");
    assert(parts.Join()=="a/d");
}
''')

check('Ordered queue with blocked head, throw, bounded results and synchronous flush', r'''
#include <cassert>
#include <atomic>
#include <thread>
#include "utils/src/Threaded.cpp"
#include "utils/src/ThreadedWorkQueue.cpp"
void Panic(const char*, ...) noexcept {std::abort();}
std::atomic<int> ran{0};
std::atomic<bool> release{false};
int destroyed=0;
struct Job : IThreadedWorkItem {
    int index;
    Job(int i):index(i){}
    void WorkProc() override {
        ++ran;
        if(!index)while(!release) std::this_thread::yield();
        if(index==7)throw std::bad_alloc();
    }
    ~Job(){assert(index==destroyed++);}
};
int main(){
    ThreadedWorkQueue queue(3);
    std::thread gate([]{
        while(ran<3)std::this_thread::yield();
        std::this_thread::sleep_for(std::chrono::milliseconds(60));
        assert(ran<=5);
        release=true;
    });
    for(int i=0;i<2000;++i) queue.Queue(new Job(i),4);
    gate.join();
    queue.Finalize();
    assert(destroyed==2000 && ran==2000);
    queue.Queue(new Job(2000),0);
    assert(destroyed==2001);
}
''')
