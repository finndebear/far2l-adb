from pathlib import Path
import sys
sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[3] / 'testing/perf-regressions'))
from common import check, section

local_info = section('plugins/NetRocks/src/Host/HostLocal.cpp', 'void HostLocal::GetInformation(',
                     'void HostLocal::FileDelete(')
source = 'plugins/NetRocks/src/Op/OpXfer.cpp'
query = section(source, 'static bool ReadDestination(', 'void OpXfer::Process()')
decision = section(source, '\t\tFileInformation existing_file_info{};', '\t\tif (S_ISLNK(e.second.mode))')
check('Destination metadata errors cannot authorize overwrite', r'''
#include <cassert>
#include <memory>
#include <strings.h>
#include <cerrno>
#include <sys/stat.h>
#include <utils.h>
#include "plugins/NetRocks/src/Erroring.h"
ProtocolError::ProtocolError(const char *msg,int):std::runtime_error(msg){}
struct FileInformation {
    timespec access_time, modification_time, status_change_time;
    off_t size;
    mode_t mode;
};
struct HostLocal {
    int error=0;
    int Probe(const char*,struct stat*) {
        errno=error;
        return error ? -1 : 0;
    }
    void GetInformation(FileInformation&,const std::string&,bool);
};
#define API(name) Probe
''' + local_info + r'''
struct IHost: HostLocal {
    bool remote=false, present=true, retry=false;
    struct Identity {std::string protocol;};
    void GetIdentity(Identity &id){if(remote)id.protocol="ftp";}
    IHost *DirectoryEnum(const std::string& path){assert(remote && path=="dir/");return this;}
    bool Enum(std::string& name,std::string&,std::string&,FileInformation&){
        name="file";return present;
    }
};
enum {WEK_QUERYINFO};
int _wea_state=0,_state=0,questions=0;
template<int K,class F> void WhatOnErrorWrap(int,int,IHost* host,const std::string&,F fn){
    try {fn();} catch(const ProtocolError&) {
        ++questions;
        if(!host->retry) return; // user selected Skip
        host->error=0;
        fn();
    }
}
''' + query + r'''
int main(){
    auto _dst_host=std::make_shared<IHost>();
    const std::string path_dst="dir/file";
    int would_create=0, would_confirm=0;
    struct Case {int error;bool remote,present,retry;};
    const Case cases[] = {
        {EIO,false,true,false}, {EACCES,false,true,false}, {EIO,false,true,true},
        {ENOENT,false,false,false}, {0,false,true,false},
        {EIO,true,true,false}, {EIO,true,false,false}
    };
    for(const auto& test:cases){
        _dst_host->error=test.error;
        _dst_host->remote=test.remote;
        _dst_host->present=test.present;
        _dst_host->retry=test.retry;
''' + decision + r'''
        assert(existing==test.present);
        if(existing) ++would_confirm;
        else ++would_create;
    }
    assert(questions==4 && would_create==2 && would_confirm==2);
}
''')
