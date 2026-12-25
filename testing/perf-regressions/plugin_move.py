from common import check, section

put = section('far2l/src/panels/flplugin.cpp', 'static int PutStagedPluginFiles(', 'void FileList::PluginToPluginFiles(')
check('F6 refuses source deletion after partial plugin batches', r'''
#include "utils/src/StagedFile.cpp"
#include <cassert>
#include <fstream>
#include <vector>
using HANDLE=int;
constexpr int FALSE=0;
#define sdc_lstat lstat
struct PluginPanelItem {struct {const wchar_t *lpwszFileName;} FindData;};
std::string Wide2MB(const wchar_t *name){std::wstring w(name);return {w.begin(),w.end()};}
struct Controller {
    struct {
        int result=1, consumed=0, calls=0;
        int PutFiles(int,PluginPanelItem *items,int count,int move,int) {
            ++calls;
            if (move) for (int i=0;i<consumed;i++)
                assert(!unlink(Wide2MB(items[i].FindData.lpwszFileName).c_str()));
            return result;
        }
    } Plugins;
} controller, *CtrlObject=&controller;
''' + put + r'''
int main(int argc,char**argv){
    assert(!chdir(argv[1]));
    PluginPanelItem items[]={{{L"one"}},{{L"two"}}};
    auto& p=controller.Plugins;
    auto put=[&](int move){return PutStagedPluginFiles(0,items,2,move,argv[1]);};
    std::ofstream("one")<<"a";
    assert(!put(1) && p.calls==0);
    for(int code : {1,2,0,-1}){
        std::ofstream("one")<<"a";std::ofstream("two")<<"b";
        p.consumed=1;p.result=code;
        int rc=put(1);
        assert(rc!=1 && rc!=2 && !access("two",F_OK));
    }
    std::ofstream("one")<<"a";p.result=1;p.consumed=2;
    assert(put(0)==1 && !access("one",F_OK));
    assert(put(1)==1 && access("one",F_OK) && access("two",F_OK));
}
''')
