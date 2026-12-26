from common import check, section

check('Preview title and status text',r'''
#include <algorithm>
#include <cassert>
#include <string>
#include "far2l/far2sdk/farplug-wide.h"
#define ConsoleRepaintsDeferScope TestConsoleRepaintsDeferScope
struct ConsoleRepaintsDeferScope{ConsoleRepaintsDeferScope(void*){}};
std::wstring StrMB2Wide(const std::string& s){return {s.begin(),s.end()};}
void StrMB2Wide(const std::string& s,std::wstring& result,bool){result+=StrMB2Wide(s);}
struct Dialog {
    std::wstring text[6];bool visible[6]={};
    int SendDlgMessage(HANDLE,int msg,int id,LONG_PTR data){
        if(msg==DM_SHOWITEM)visible[id]=data;
        if(msg==DM_SETTEXT)text[id]=reinterpret_cast<FarDialogItemData*>(data)->PtrData;
        return 0;
    }
} g_far;
#include "plugins/common/ImageTitle.hpp"
int main(){
    for(bool mark:{true,false}){
        UpdateImageTitle(nullptr,mark,"file","info","pan");
        assert(g_far.text[0]==g_far.text[1] && g_far.text[0]==(mark?L"* file":L"  file"));
        assert(g_far.visible[1]==mark && g_far.visible[0]!=mark && g_far.text[4]==L"pan" && g_far.text[5]==L"info");
    }
}
''')
check('Preview F3/F4 reads selection only for a changed panel directory',r'''
#include <cassert>
#include <string>
#include <vector>
enum {KEY_F3,KEY_F4,EXITED_DUE_ESCAPE,RESUME};
using Selection=std::vector<int>;
struct Viewer{
    int operation_key,reads=0,resets=0;
    bool _is_configured=true,resume_view=false;
    int CurFile(){return 7;}
    Selection GetSelection(){++reads;return {7,42};}
    int GetCurrentFileIndex(){return 3;}
    void ResetCurrentFile(int i){assert(i==3);++resets;}
};
bool changed,edited,editor;
int opens;
bool OpenStandardViewer(int file,bool edit){assert(file==7);++opens;editor=edit;return edited;}
std::string GetPreviewPanelDirectory(){return changed?"new":"same";}
int run(Viewer& iv,Selection* selection){
    const std::string panel_directory="same";
''' + section('plugins/preview/src/ImageAtFull.cpp','iv.resume_view = true;\n\t\t\tif (iv.operation_key',
              '} else {\n\t\t\t\tiv.Pause();') + r'''
    }
    return RESUME;
}
int main(){
    for(int key:{KEY_F3,KEY_F4})for(bool output:{true,false})
    for(bool change:{true,false})for(bool edit:{true,false}){
        changed=change;edited=edit;opens=0;
        Viewer iv{key};Selection out{99};
        const bool leave=change && output;
        assert(run(iv,output?&out:nullptr)==(leave?EXITED_DUE_ESCAPE:RESUME));
        assert(opens==1 && editor==(key==KEY_F4) && iv.reads==int(leave));
        assert(out==(leave?Selection{7,42}:Selection{99}));
        assert(iv.resets==int(!leave && edit));
        assert(iv.resume_view==(!edit || leave) && iv._is_configured==iv.resume_view);
    }
}
''')
