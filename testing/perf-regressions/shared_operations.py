from common import check

check('Both delete windows, private stage cleanup and independent concurrent logs',r'''
#include <cassert>
#include <fstream>
#include <thread>
#include <vector>
#include "DeleteDialogLoop.h"
#include "PluginDebugLog.h"
#include "utils/src/StagedFile.cpp"
struct State{bool finished=false,abort=false;bool IsAborting(){return abort;}void SetAborting(){abort=true;}};
void log(PluginDebugLog& logger,const char* path,const char* fmt,...){
    va_list args;va_start(args,fmt);logger.Write(path,fmt,args);va_end(args);
}
int main(int argc,char**argv){
    assert(!chdir(argv[1]));
    for(bool escape:{false,true}){
        State state;bool closed=false;int shows=0,questions=0;
        auto confirm=[&]{if(++questions==2)state.finished=true;return state.finished;};
        RunDeleteDialog(state,closed,[&]{
            ++shows;
            if(escape)HandleDeleteDialogEvent(state,closed,false,true,confirm,[]{},[]{});
        },confirm);
        assert(!state.abort && questions==2 && shows==(escape?1:2));
        state={};RunDeleteDialog(state,closed,[]{},[]{return true;});assert(state.abort);
    }
    std::ofstream("external")<<"data";
    std::string folder;
    try {
        StagedFile temp("stage");assert(temp);folder=temp.Directory();
        assert(!symlink("../external",temp.Path().c_str()));throw 1;
    } catch (int) {}
    assert(access(folder.c_str(),F_OK)!=0 && !access("external",F_OK));
    PluginDebugLog bad,ok;
    log(bad,"missing/log","failed");
    std::vector<std::thread> writers;
    for(int i=0;i<4;i++)writers.emplace_back([&]{for(int j=0;j<100;j++)log(ok,"good","record\n");});
    for(auto& thread:writers)thread.join();
    std::ifstream input("good");std::string line;int count=0;
    while(getline(input,line)){assert(line.substr(11)=="record");++count;}assert(count==400);
}
''')

check('Overwrite dialog label, size and date columns', r'''
#include <cassert>
#include <FormatFileInfo.h>
int main(){
    auto text=FormatFileInfo(L"Label",UINT64_MAX,0);
    assert(text.size()==42 && text.find(L"18446744073709551615")==22);
    assert(FormatFileInfo(L"Test",1,1000000000).size()==62);
}
''')
