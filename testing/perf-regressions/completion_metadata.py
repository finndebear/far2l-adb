"""Count metadata reads in the production autocomplete worker."""
from common import check, section
worker = section('far2l/src/FilesSuggestor.cpp', 'void *FilesSuggestor::ThreadProc()', 'void MenuFilesSuggestor::Suggest(')
check('Reuse known directory entry types and stat remaining entries once', r'''

#include <cassert>
#include <cstring>
#include <string>
#include <mutex>
#include <dirent.h>
#include <sys/stat.h>
#include <iostream>
#include <vector>
#include <cstdio>
#define GOOD_SLASH '/'
struct SudoClientRegion{};
struct SudoSilentQueryRegion{};
struct FilesSuggestor {
 struct Suggestion{ std::string name; bool dir; };
 std::string _dir_path="top";
 std::vector<Suggestion> _suggestions;
 std::mutex _mtx;
 bool _stopping=false;
 void *ThreadProc();
};
int stats=0,iterated=0;
auto sdc_opendir(const char*){return reinterpret_cast<DIR*>(&iterated);}
void sdc_closedir(DIR*){}
struct dirent *sdc_readdir(DIR*) {
 static struct dirent obj{};
 static const char *names[]={".","..","a","b","link","unknown","dangling"};
 static const int types[]={DT_DIR,DT_DIR,DT_REG,DT_DIR,DT_LNK,DT_UNKNOWN,DT_LNK};
 if(iterated==7) return nullptr;
 strcpy(obj.d_name,names[iterated]);obj.d_type=types[iterated++];return &obj;
}
int sdc_stat(const std::string &name,struct stat *s) {
 ++stats;
 if(name=="top/dangling")return -1;
 s->st_mode=name=="top/a"?S_IFREG:S_IFDIR;return 0;
}
''' + worker + r'''
int main(){
 FilesSuggestor s;
 s.ThreadProc();assert(s._suggestions.size()==5);
 for(auto &item:s._suggestions)assert(item.dir==(item.name!="a" && item.name!="dangling"));
 assert(stats==3);
}
''')
