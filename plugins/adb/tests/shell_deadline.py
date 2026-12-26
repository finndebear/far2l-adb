from pathlib import Path
import sys
sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[3] / 'testing/perf-regressions'))
from common import check, section

shell = 'plugins/adb/src/ADBShell.cpp'
check('ADB version, split markers, bounded writes and active reads', r'''
#include <atomic>
#include <algorithm>
#include <chrono>
#include <cassert>
#include <fstream>
#include <string_view>
#include <thread>
#include <vector>
#include <unistd.h>
#include <fcntl.h>
#include <signal.h>
#include <poll.h>
#include <cstring>
#include <sys/ioctl.h>
#include <sys/stat.h>
#include <sys/wait.h>
extern char **environ;
#define DBG(...) ((void)0)
#define DEBUG 1
namespace ADBUtils {void TrimTrailingNewlines(std::string&) {}}
using Clock = std::chrono::steady_clock;
using namespace std::chrono_literals;
struct ADBShell {
    std::atomic<int> _last_exit_code{-1};
    int _shell_stdin=-1;
    FILE* _shell_pipe=nullptr;
    bool _is_running=true;
    void setError(const std::string&) {}
    bool writeCommand(const std::string&,const std::string&, Clock::time_point);
    std::string readResponse(const std::string&, Clock::time_point);
};
const char *kMarkerStartSuffix="_S__", *kMarkerEndPrefix="_E_";
''' + section(shell,'static bool tryAdbPath(', 'std::string ADBShell::findAdbExecutable(')
    + section(shell,'static std::vector<char*> PrepareArgv(', 'bool ADBShell::start(')
    + section(shell,'// Escape CR/LF', 'std::string ADBShell::shellCommand(') + r'''
int main(int, char** argv) {
    assert(!chdir(argv[1]));
    for(auto code : {0,17,255}) {
        std::string prefix="__MARK_42___E_";
        auto text=prefix+"999__"+prefix+"X__"+prefix+std::to_string(code)+"__";
        for(size_t split=0;split<=text.size();++split) {
            size_t from=0; int status=-1;
            size_t pos=FindCommandEnd(text.substr(0,split),prefix,from,status);
            if(split<text.size())assert(pos==text.npos);
            assert(FindCommandEnd(text,prefix,from,status)==text.rfind(prefix) && status==code);
        }
        size_t from=0; int status=-1;
        for(size_t i=0;i<text.size();++i)
            assert(FindCommandEnd(text.substr(0,i),prefix,from,status)==text.npos);
        assert(FindCommandEnd(text,prefix,from,status)==text.rfind(prefix));
    }
    std::vector<std::string> storage;
    auto args=PrepareArgv("adb","S",{"shell","-T"},storage);
    assert(args.size()==6 && !args.back() && storage[2]=="S");
    auto env=PrepareEnv(storage);
    assert(!env.back() && std::count(storage.begin(),storage.end(),"LC_ALL=en_US.UTF-8")==1);
    auto probe=[](const char* command) {
        std::ofstream("adb")<<"#!/bin/sh\n"<<command<<"\n";
        assert(!chmod("adb",0700));
        return tryAdbPath("./adb",250);
    };
    assert(probe("echo 'Android Debug Bridge version 1.0.41'"));
    assert(!probe("echo version"));
    assert(!probe("echo 'Android Debug Bridge version 1.0.41'; exit 2"));
    auto start=Clock::now();
    assert(!probe("exec 1>&- 2>&-; exec sleep 4"));
    assert(Clock::now()-start<1s);
    int fds[2]; assert(!pipe(fds)); ADBShell sh;
    sh._shell_stdin=fds[1];
    start=Clock::now();
    assert(!sh.writeCommand(std::string(2000000,'x'),"MARK",start+100ms));
    assert(Clock::now()-start<1s);
    close(fds[0]); close(fds[1]);
    assert(!pipe(fds)); sh._shell_pipe=fdopen(fds[0],"r");
    std::atomic<bool> stop{false};
    signal(SIGPIPE,SIG_IGN);
    std::thread stream([&]{
        while(!stop && write(fds[1],"noise",5)>0) usleep(1000);
    });
    start=Clock::now();
    assert(sh.readResponse("MARK",start+100ms).empty() && sh._last_exit_code==-1);
    assert(Clock::now()-start<1s);
    stop=true; fclose(sh._shell_pipe); stream.join(); close(fds[1]);
    assert(!pipe(fds)); sh._shell_pipe=fdopen(fds[0],"r");
    std::string reply="MARK_S__\n"+std::string(800,'x')+"MARK_E_17__";
    assert(write(fds[1],reply.data(),reply.size())==(ssize_t)reply.size());
    assert(sh.readResponse("MARK",Clock::now()+1s)==std::string(800,'x') && sh._last_exit_code==17);
    fclose(sh._shell_pipe); close(fds[1]);
}
''')

check('Only newer batches skip older files and revalidate changed targets',r'''
#include <cassert>
#include <vector>
#include <string>
struct ADBDevice {
    struct Destination {int mtime;};
    int calls=0, checks=0, stamp=1;
    bool QueryDestinations(const std::vector<std::string>& p,std::vector<Destination>& out) {
        ++calls; out.assign(p.size(),{stamp}); return true;
    }
    int CheckDestination(const std::string&,const Destination& d) {
        ++checks;return d.mtime==stamp ? 0 : EBUSY;
    }
};
''' + section('plugins/adb/src/ADBPlugin.cpp','class NewerPairs', '// mkdir -p on host') + r'''
int main(){
    ADBDevice a,b;
    NewerPairs skip(a,b);
    for(int i=0;i<1000;++i)skip.Add("a","b");
    for(int i=0;i<1000;++i)assert(skip.Check(i)<0);
    assert(a.calls==1 && b.calls==1 && !b.checks);
    a.stamp=2;
    NewerPairs copy(a,b); copy.Add("a","b");copy.Add("x","y");
    assert(copy.Check(0)==0);
    b.stamp=3;assert(copy.Check(1)==EBUSY);
    a.stamp=0; NewerPairs unknown(a,b);unknown.Add("a","b");assert(unknown.Check(0)==EIO);
}
''')
