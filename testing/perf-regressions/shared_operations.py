from common import ROOT,check,section
import re

palette = (ROOT / 'far2l/src/ColorTableNavigation.hpp').read_text()
keys = sorted(set(re.findall(r'\bKEY_\w+',palette)))
check('Color table keyboard and wheel movement', '#include <cassert>\n#include <initializer_list>\nenum {'+
      ','.join(keys)+'};\n#include "far2l/src/ColorTableNavigation.hpp"\n'+r'''
int main(){
    for(int mode:{0,1,2}) {
        int count=mode<2?768:96,width=mode<2?64:16;
        assert(ColorTableIndex(0,mode,KEY_LEFT)==count-1);
        assert(ColorTableIndex(count-1,mode,KEY_MSWHEEL_RIGHT)==0);
        assert(ColorTableIndex(0,mode,KEY_MSWHEEL_UP)==count-width);
        assert(ColorTableIndex(0,mode,KEY_NUMPAD2)==width);
        assert(ColorTableIndex(8,mode,KEY_HOME)==0 && ColorTableIndex(8,mode,KEY_END)==count-1);
        assert(ColorTableIndex(8,mode,-1)==-1);
    }
}
''')

check('Narrow and wide metadata keys, Cyrillic menus and preload',r'''
#include <map>
#include <cassert>
#include <string>
#include "utils/src/WideMB.cpp"
char MakeHexDigit(unsigned char n){return "0123456789abcdef"[n];}
void Panic(const char*,...) noexcept {std::abort();}
enum {PF_PREOPEN=1,PF_PRELOAD=2};
const char *szCache_Preopen="Preopen",*szCache_Preload="Preload",*szCache_SysID="SysID";
const char *FmtDiskMenuStringD="disk",*FmtPluginMenuStringD="menu",*FmtPluginConfigStringD="config";
std::string StrPrintf(const char* fmt,int i){return fmt+std::to_string(i);}
struct Cache:std::map<std::string,std::string>{
    void SetString(const char*,std::string k,const char*v){(*this)[k]=v;}
    void SetString(const char*,std::string k,const wchar_t*v){(*this)[k]=Wide2MB(v);}
    void SetUInt(const char*,std::string k,int v){(*this)[k]=std::to_string(v);}
    void SetInt(const char*s,std::string k,int v){SetUInt(s,k,v);}
};
#include "far2l/src/plug/PluginCache.hpp"
template<class T> Cache run(const T* value){
    struct {const T*DiskMenuStrings[1],*PluginMenuStrings[1],*PluginConfigStrings[1],*CommandPrefix;
            int Flags=1,SysID=4,DiskMenuStringsNumber=1,PluginMenuStringsNumber=1,PluginConfigStringsNumber=1;
    } info{{value},{value},{value},value};
    Cache cache,preload;
    assert(!WritePluginMetadata(cache,"section","id",info));
    info.Flags=PF_PRELOAD;
    assert(WritePluginMetadata(preload,"section","id",info) && preload.size()==2 && preload.at("Preload")=="1");
    return cache;
}
int main(){auto a=run("Кириллица");assert(a==run(L"Кириллица") && a.size()==8 && a.at("menu0")=="Кириллица");}
''')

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

f='far2l/src/dizlist.cpp'
check('Incremental descriptions index, duplicates, continuation and deletion', r'''
#include <cwchar>
#include <cstring>
#include <algorithm>
#include <cassert>
#include <vector>
#include <string>
using FARString=std::wstring;using UINT=unsigned;
int comparisons=0;
int StrCmpNI(const wchar_t*a,const wchar_t*b,size_t n){++comparisons;return wcsncasecmp(a,b,n);}
int StrLength(const wchar_t*s){return wcslen(s);}
bool IsSpace(wchar_t c){return c==L' '||c==L'\t';}
bool IsSpaceOrEos(wchar_t c){return !c||IsSpace(c);}
#define CP_AUTODETECT 0
#include <map>
#include <string_view>
#define private public
#include "far2l/src/dizlist.hpp"
#undef private
int DizList::GetDizPosEx(const wchar_t *s,int *p){return GetDizPos(s,p);}
''' + section(f,'bool DizList::NameLess::operator()', 'void DizList::PR_ReadingMsg') +
section(f,'bool DizList::AddRecord(', 'const wchar_t *DizList::GetDizTextAddr') +
section(f,'int DizList::GetDizPos(', 'static bool DizWriteError(') + r'''
int main(){
    DizList d;
    for(int i=0;i<10000;i++){
        auto name=std::to_wstring(i);
        assert(!d.DeleteDiz(name.c_str()) && d.AddRecord((name+L" text").c_str()));
    }
    assert(comparisons<1500000);
    int pos;assert(d.AddRecord(L"\"a b\" text") && d.AddRecord(L" more"));
    assert(d.GetDizPos(L"A B",&pos)==10000 && pos==5);
    assert(d.DeleteDiz(L"a b") && d.DizData[10001].Deleted && d.GetDizPos(L"a b",nullptr)<0);
    assert(d.AddRecord(L"dup old") && d.AddRecord(L"DUP next"));
    assert(d.DeleteDiz(L"dup") && d.GetDizPos(L"dup",nullptr)==10003);
    assert(d.AddRecord(L"dot. text") && d.GetDizPos(L"dot",nullptr)==10004);
}
''')
