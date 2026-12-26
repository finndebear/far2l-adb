'''Execute the production decisions before any pull, rename or replacement starts.'''
from pathlib import Path
import re
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[3] / 'testing/perf-regressions'))
from common import ROOT, check, section

path = 'plugins/adb/src/ADBPlugin.cpp'
text = (ROOT / path).read_text()
pulls = re.findall(r'if \(only_newer\) \{\s+time_t s = GetAdbMtime.*?\n\s+\}(?=\s+auto onAbort)', text, re.S)
assert len(pulls) == 3
cases = ''.join('case '+str(i)+': { '+body+' break; }\n' for i, body in enumerate(pulls))
check('ADB Newer protects all pull, rename, upload and download decisions', r'''
#include <cassert>
#include <cstdint>
#include <ctime>
#include <string>
''' + section(path, 'static bool IsStrictlyNewer(', 'static time_t GetLocalMtime(') + r'''
struct OverwriteDialog { enum {ONLY_NEWER, OVERWRITE}; };
struct Tracker {bool skipped=false;void MarkSkipped(){skipped=true;}};
int device, *adb=&device, *_adbDevice=adb;
time_t source, target;
const std::string srcPath="src",srcCap="src",localDst="dst",dstPath="dst";
time_t GetAdbMtime(int,const std::string& path){return path=="src"?source:target;}
time_t GetLocalMtime(const std::string& path){return path=="src"?source:target;}
int pull(int path,bool only_newer,Tracker& tr){
    switch(path){
''' + cases + r'''
    }
    return 1; // reached the transfer
}
bool renameSkipped(int choice){
''' + section(path,'if (choice == OverwriteDialog::ONLY_NEWER)', 'const int rc = ReplaceAdbObject(*_adbDevice, dstPath') + r'''
    return false;
}
bool transferred(bool is_upload){
    std::string localPath=is_upload?"src":"dst", devicePath=is_upload?"dst":"src";
    struct { time_t mtime; } destinations[]={{target}};
    for(int i=0;i<1;++i){
''' + section(path,'const time_t srcMt = is_upload ?', '\n\t\t\t\t}') + r'''
        return true;
    }
    return false;
}
int main(){
    for(source=-1;source<=3;++source)for(target=-1;target<=3;++target){
        const bool allowed=source>target && target>0;
        assert(transferred(true)==allowed && transferred(false)==allowed);
        assert(renameSkipped(OverwriteDialog::ONLY_NEWER)==!allowed);
        assert(!renameSkipped(OverwriteDialog::OVERWRITE));
        for(int i=0;i<3;++i)for(bool newer:{true,false}){
            Tracker t;
            assert(pull(i,newer,t)==int(!newer||allowed));
            assert(t.skipped==(newer&&!allowed));
        }
    }
}
''')
