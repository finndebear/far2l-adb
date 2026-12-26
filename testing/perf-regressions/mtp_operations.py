from common import check, section

mtp = 'plugins/mtp/src/MTPPlugin.cpp'
check('MTP sticky choices avoid recursive directory sizing', r'''
#include <cassert>
#include <cstdint>
#include <string>
#include <sys/stat.h>
int walks;
uint64_t LocalRecursiveSize(std::string){++walks;return 42;}
uint64_t size(bool overwrite_all, bool skip_all, bool newer_all, bool rename_all) {
    std::string localPath="path";struct stat fs{};fs.st_mode=S_IFDIR;
''' + section(mtp,'uint64_t dst_show = S_ISDIR(fs.st_mode)', 'auto view_new =') + r'''
    return dst_show;
}
int main(){
    assert(size(false,false,false,false)==42);
    for(int mask=1;mask<16;++mask)size(mask&1,mask&2,mask&4,mask&8);
    assert(walks==1);
}
''')
