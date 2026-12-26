from pathlib import Path
import sys
sys.dont_write_bytecode = True
sys.path.insert(0,str(Path(__file__).resolve().parents[3] / 'testing/perf-regressions'))
from common import check, section

p='plugins/preview/src/Plugin.cpp'
image='plugins/preview/src/Image.cpp'
check('One panel traversal, no stale name or partial selection on failed read',r'''
#include <algorithm>
#include <cassert>
#include <string>
#include <vector>
#include <unordered_set>
#include "far2l/far2sdk/farplug-wide.h"
std::string Wide2MB(const wchar_t* name){std::wstring w(name);return {w.begin(),w.end()};}
int reads, updates, redraw, fail=-1;
struct {
    int Control(HANDLE,int cmd,int index,LONG_PTR data) {
        if(cmd==FCTL_GETPANELITEM){
            if(data){
                ++reads;if(index==fail)return 0;
                PluginPanelItem row{};
                row.FindData.lpwszFileName=const_cast<wchar_t*>(index==1?L"target":L"other");
                *reinterpret_cast<PluginPanelItem*>(data)=row;
            }
            return sizeof(PluginPanelItem);
        }
        if(cmd==FCTL_SETSELECTION){++updates;assert(!!data==(index==1));}
        if(cmd==FCTL_REDRAWPANEL){
            ++redraw;assert(reinterpret_cast<PanelRedrawInfo*>(data)->CurrentItem==1);
        }
        return 1;
    }
} g_far;
''' + section(p,'static std::pair<std::string, bool> GetPanelItem(', 'static std::string GetCurrentPanelItem(') + r'''
enum {EXITED_DUE_ENTER,EXITED_DUE_ESCAPE};
int apply(int ed){
    PanelInfo pi{}; pi.ItemsNumber=4;
    std::unordered_set<std::string> selection{"target"};
    std::string final_filename="target";
''' + section(p,'\t\tconst bool apply = ed ==', '\n\t}\n\treturn ed;') + r'''
    return ed;
}
int main(){
    fail=1;apply(EXITED_DUE_ENTER);assert(reads==2 && !updates && !redraw);
    reads=0;fail=-1; apply(EXITED_DUE_ESCAPE);assert(reads==4 && updates==4 && redraw==1);
    reads=0;apply(5);assert(reads==2 && updates==4 && redraw==2);
}
''')

check('Preview rotation overwrites RGB and RGBA while public resize preserves bytes', r'''
#include <cassert>
#include <cstring>
#include <limits>
#include <stdexcept>
#include "plugins/preview/src/Image.h"
''' + section(image,'Image::Image(int width','Image::Image(const Image') +
section(image,'void Image::Resize(', 'void Image::Blit(') + r'''
int main(){
    for(int channels:{3,4}) {
        Image src(13,17,channels),out(1,1,channels),back;
        for(size_t i=0;i<src.Size();++i)*static_cast<unsigned char*>(src.Data(i))=i;
        src.Rotate(out,true);out.Rotate(back,false);
        assert(src.Size()==back.Size() && !memcmp(back.Data(),src.Data(),src.Size()));
        out.Resize(30,40,channels);
        assert(!memcmp(out.Ptr(16,0),src.Ptr(0,0),channels));
        for(size_t i=src.Size();i<out.Size();++i)assert(!*static_cast<unsigned char*>(out.Data(i)));
        auto ptr=out.Data();
        try{out.Resize(2147483647,2147483647,channels);assert(false);}catch(const std::length_error&){}
        assert(ptr==out.Data());
    }
}
''')

check('Every FFmpeg file action failure closes both pipe ends',r'''
#include <unistd.h>
#include <fcntl.h>
#include <cassert>
#include <cerrno>
using posix_spawn_file_actions_t=int;
int step,fail,destructs,closed;
int action(){return ++step==fail?ENOMEM:0;}
void checked_close(int fd){assert(!close(fd));++closed;}
#define close checked_close
#define posix_spawn_file_actions_init(...) action()
#define posix_spawn_file_actions_destroy(...) ++destructs
#define posix_spawn_file_actions_addclose(...) action()
#define posix_spawn_file_actions_adddup2(...) action()
#define posix_spawn_file_actions_addopen(...) action()
bool prepare(){
''' + section('plugins/preview/src/decoder/VideoDecoder_cross.cpp','\tint pipefd[2];','\t// Scale before buffering') + r'''
    close(pipefd[0]);close(pipefd[1]);return true;
}
int main(){
    for(fail=1;fail<=7;++fail){
        closed=step=destructs=0;
        assert(prepare()==(fail==7));assert(closed==2);
        assert(destructs==(fail>1 && fail<=6));
    }
}
''')
