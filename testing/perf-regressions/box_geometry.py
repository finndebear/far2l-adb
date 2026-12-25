from common import check
prefix=r'''
#include <cassert>
#include <vector>
#include <cstdint>
#include <cstdio>
#include <algorithm>
#include "UtfDefines.h"
template<int Tag> struct Raster {
    int fw,fh,thickness,wc;
    int color=1;
    unsigned char pixels[32][32]{};
    bool MayDrawFadedEdges(){return true;}
    void SetColorFaded(){color=2;}
    void SetColorExtraFaded(){color=3;}
    void FillPixel(int x,int y){if(x>=0 && y>=0 && x<32 && y<32)pixels[y][x]=color;}
    void FillRectangle(int a,int b,int c,int d){for(int y=b;y<=d;y++)for(int x=a;x<=c;x++)FillPixel(x,y);}
};
'''
main=r'''
template<int Tag> uint64_t render(){
    uint64_t hash=0;
    for(int w:{8,9,13})for(int h:{15,16,19}) for(int c=0;c<=0x1fb3b;c++){
        auto fn=BoxCharGeometry<Raster<Tag>>::Get(c);
        if(!fn)continue;
        Raster<Tag> p{w,h,w>10?2:1,c};
        fn(p,0,0);
        for(auto& row:p.pixels)for(auto value:row)hash=hash*31+value;
    }
    return hash;
}
int main(){auto result=render<0>();assert(result==8783215074131827403ULL);assert(result==render<1>());}
'''
check('WX and SDL character rasters',prefix+'#include "WinPort/src/Backend/BoxCharGeometry.hpp"\n'+main)
