'''Compare Traverse on identical inputs against the pre-audit implementation.'''
import os
from pathlib import Path
from statistics import median
import subprocess
import tempfile

root = Path(__file__).resolve().parents[2]
base = '82aaadb881c784a7a2c48d12bafb13ef4ddafd58'
source = 'utils/src/PathParts.cpp'
driver = r'''
#include "PathParts.h"
#include <cassert>
#include <chrono>
#include <iostream>
int main() {
    for(int count:{1000,2000,4000,8000}){
        std::string path;
        for(int i=0;i<count;++i)path+="./";
        path+="x";
        auto start=std::chrono::steady_clock::now();
        for(int i=0;i<8;++i){
            PathParts parts;
            parts.Traverse(path);
            assert(parts.size()==1 && parts[0]=="x");
        }
        auto elapsed=std::chrono::steady_clock::now()-start;
        std::cout << count << " " << std::chrono::duration<double,std::milli>(elapsed).count() << '\n';
    }
}
'''
with tempfile.TemporaryDirectory() as output:
    tmp = Path(output)
    (tmp/'main.cpp').write_text(driver)
    (tmp/'old.cpp').write_bytes(subprocess.check_output(['git','show',base+':'+source],cwd=root))
    results = {}
    for version, path in [('before',tmp/'old.cpp'),('after',root/source)]:
        subprocess.run([os.environ.get('CXX','clang++'),'-O2','-std=c++17',
                        '-I'+str(root/'utils/include'),'-I'+str(root/'WinPort'),
                        str(tmp/'main.cpp'),str(path),'-o',str(tmp/version)],check=True)
    for i in range(5):
        for version in (['after','before'] if i%2 else ['before','after']):
            for row in subprocess.check_output([str(tmp/version)],text=True).splitlines():
                n,ms = row.split()
                results.setdefault((version,n),[]).append(float(ms))
    for n in ('1000','2000','4000','8000'):
        print(f'{n} groups, eight calls, median ms',
              *(f'{v}={median(results[v,n]):.3f}' for v in ('before','after')))
