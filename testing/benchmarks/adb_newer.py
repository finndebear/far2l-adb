'''Run the production ADB metadata path against local files or a read-only Android target.'''
import argparse
import os
from pathlib import Path
import subprocess
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'perf-regressions'))
from common import ROOT, check, section

device = 'plugins/adb/src/ADBDevice.cpp'
plugin = 'plugins/adb/src/ADBPlugin.cpp'
shell = (ROOT / 'plugins/adb/src/ADBShell.cpp').read_text()
source = r'''
#include <cassert>
#include <charconv>
#include <ctime>
#include <fstream>
#include <sys/stat.h>
#include "plugins/adb/src/ADBShell.h"
#define DBG(...) ((void)0)
namespace ADBUtils {
''' + section(device,'std::string ShellQuote(', '// "drwxr-xr-x"') + r'''
}
''' + shell[shell.index('// Standard library includes'):].replace('#include "ADBDevice.h"', '') + r'''
struct ADBDevice {
    ADBShell shell;
    size_t calls=0;
    explicit ADBDevice(const std::string& serial):shell(serial){}
    std::string RunShellCommand(const std::string& cmd){
        assert(cmd.size()<=8192);
        ++calls;
        return shell.shellCommand(cmd);
    }
    int LastShellExitCode(){return shell.lastExitCode();}
''' + section('plugins/adb/src/ADBDevice.h','    struct Destination {','    bool FileExists(') + r'''
};
''' + section(device,'bool ADBDevice::QueryDestinations(', 'bool ADBDevice::FileExists(') + section(
    plugin,'class NewerPairs', '// mkdir -p on host') + r'''
constexpr int kClockSkewWarnSec=86400,kClockSkewWarnThrottleSec=60;
''' + section(plugin,'static time_t GetAdbMtime(', '// Overwrite-dialog viewer:') + r'''
void compare(ADBDevice& src, ADBDevice& dst, size_t count, bool batch){
    src.calls=dst.calls=0;
    const auto start=std::chrono::steady_clock::now();
    NewerPairs pairs(src,dst);
    const std::string from="/system/bin/sh",to="/system/bin/toybox";
    if(batch)for(size_t i=0;i<count;++i)pairs.Add(from,to);
    for(size_t i=0;i<count;++i){
        if(batch)assert(pairs.Check(i)==-1);
        else {
            const auto s=GetAdbMtime(src,from),d=GetAdbMtime(dst,to);
            assert(s>0 && d>0 && s<=d);
        }
    }
    const auto elapsed=std::chrono::steady_clock::now()-start;
    assert(src.calls==dst.calls && src.calls==(batch?(count+63)/64:count));
    printf("%s pairs=%zu commands=%zu time_ms=%.2f\n",batch?"batch":"single",count,
           src.calls+dst.calls,std::chrono::duration<double,std::milli>(elapsed).count());
    fflush(stdout);
}
int main(int argc,char** argv){
    assert(chdir(argv[1])==0);
    if(argc==5){
        ADBDevice src(argv[2]),dst(argv[2]);
        // Warm both persistent shells. Read only the two fixed system files.
        auto s=GetAdbMtime(src,"/system/bin/sh"),d=GetAdbMtime(dst,"/system/bin/toybox");
        if(s<=0 || d<=0 || s>d){fprintf(stderr,"Target does not fit the skip workload\n");return 2;}
        for(int i=0;i<atoi(argv[4]);++i){
            compare(src,dst,atoi(argv[3]),i%2!=0);
            compare(src,dst,atoi(argv[3]),i%2==0);
        }
        return 0;
    }
    assert(argc==2);
    // Exercise the real persistent shell and parser without accessing adb in CI.
    _adbPath="./local-shell";
    std::ofstream(_adbPath)<<"#!/bin/sh\nPATH=.:/bin:/usr/bin exec /bin/sh\n";
    std::ofstream("stat")<<"#!/bin/sh\nprintf . >>calls\n"
#ifdef __APPLE__
        "shift 3\nexec /usr/bin/stat -f '%d:%i:%z:%m:%c' \"$@\"\n";
#else
        "exec /usr/bin/stat \"$@\"\n";
#endif
    assert(!chmod("stat",0700));
    assert(!chmod(_adbPath.c_str(),0700));
    const std::string older="a ' $", newer="b with spaces";
    std::ofstream(older)<<"a";
    std::ofstream(newer)<<"b";
    timespec times[2]={{100,0},{100,0}};
    assert(!utimensat(AT_FDCWD,older.c_str(),times,0));
    ADBDevice a(""),b("");
    NewerPairs skip(a,b);
    for(int i=0;i<129;++i)skip.Add(older,newer);
    for(int i=0;i<129;++i)assert(skip.Check(i)==-1);
    struct stat calls{};
    assert(a.calls==3 && b.calls==3 && !stat("calls",&calls) && calls.st_size==6);
    NewerPairs copy(a,b);
    copy.Add(newer,older);copy.Add(newer,older);
    assert(copy.Check(0)==0);
    std::ofstream(older)<<"replacement";
    assert(copy.Check(1)==EBUSY);
    assert(a.calls==4 && b.calls==6);
    NewerPairs unknown(a,b);unknown.Add("missing",older);
    assert(unknown.Check(0)==EIO);
    std::vector<ADBDevice::Destination> mixed;
    assert(a.QueryDestinations({older,"missing",newer},mixed) && mixed.size()==3);
    assert(mixed[0].size==11 && mixed[1].version.empty() && mixed[2].size==1);
    const std::string quoted(200,'\'');
    std::ofstream(quoted)<<"x";
    std::vector<ADBDevice::Destination> out;
    a.calls=0;
    assert(a.QueryDestinations(std::vector<std::string>(17,quoted),out));
    assert(out.size()==17 && a.calls==3);
    assert(!a.QueryDestinations({std::string(2000,'\'')},out) && a.calls==3);
}
'''


def regression():
    check('ADB only-newer shell batches, quoting, limits, missing and changed targets', source)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--serial', required=True, help='Android device or emulator from adb devices')
    parser.add_argument('--pairs', type=int, default=1000)
    parser.add_argument('--runs', type=int, default=3)
    args = parser.parse_args()
    if not args.serial or min(args.pairs,args.runs) < 1:
        parser.error('Supply a serial and positive counts')
    with tempfile.TemporaryDirectory() as tmp:
        cpp = Path(tmp)/'bench.cpp'
        exe = Path(tmp)/'bench'
        cpp.write_text(source)
        subprocess.run([os.environ.get('CXX','clang++'), '-std=c++17','-O2','-I'+str(ROOT),
                        str(cpp),'-o',str(exe),'-lutil','-pthread'],check=True)
        subprocess.run([str(exe),tmp,args.serial,str(args.pairs),str(args.runs)],check=True,
                       timeout=60+args.runs*args.pairs)
