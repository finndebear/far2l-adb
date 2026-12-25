from pathlib import Path
import sys
sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[3] / 'testing/perf-regressions'))
from common import ROOT, check, section

settings = 'plugins/preview/src/Settings.cpp'
view = 'plugins/preview/src/ImageView.cpp'
masks = section(settings, '#define DEFAULT_IMAGE_MASKS', '#define INI_PATH')
methods = (ROOT/settings).read_text().split('void Settings::CompileMasks()',1)[1]
check('Preview mask reuse, selection storage, cache and disk orientation', r'''
#include <algorithm>
#include <cassert>
#include <string>
#include <vector>
#include <mutex>
#include <cstring>
#include <utils.h>
''' + masks + r'''
struct Settings {
    std::string _image_masks=DEFAULT_IMAGE_MASKS;
    std::vector<std::string> _compiled_masks;
    bool orientation=true;
    bool UseOrientation() const { return orientation; }
    enum {FIT_AUTO,FIT_WIDTH,FIT_HEIGHT,FIT_ORIGINAL};
    int GetDefaultScale() {return FIT_AUTO;}
    int Msg(int i) {return i;}
    void CompileMasks();
    bool MatchFile(const char*) const;
} g_settings;
void Settings::CompileMasks()''' + methods + r'''
enum {M_ERR_DECODE,M_ERR_UNSUPPORTED,READY_ORIG};
std::string Wide2MB(int) {return "error";}
struct Image {
    int w=80,h=40;
    int Width() const {return w;} int Height() const {return h;}
    void Resize() {w=h=0;}
};
struct ImageDecodeInfo {int sourceWidth=160,sourceHeight=80,orientation=1;bool fullResolution=false;};
struct DecoderFactory {
    static inline ImageDecodeInfo info;
    static inline int calls=0;
    static DecoderFactory* FindDecoder(const std::string&){static DecoderFactory decoder;return &decoder;}
    bool SupportsDecodeScaling(const std::string&){return true;}
    bool Decode(const std::string&,Image& image,ImageDecodeInfo& out,int,void*){
        ++calls; image={}; out=info;return true;
    }
};
struct ImageView {
    std::vector<std::pair<std::string,bool>>& _all_files;
    size_t _initial_file,_cur_file;
    struct {struct {int X=0,Y=0;} PixPerCell;} _wgi;
    struct {int X=0,Y=0;} _size;
    struct PrefetchedImage {bool valid=false;std::string file="test";int max_pixel_size=80;
        Image image;ImageDecodeInfo info;} _prefetch_next,_prefetch_prev;
    std::mutex _prefetch_mtx;
    std::string _render_file="test",_err_str;
    Image _orig_image,_scaled_image,_base_image,_ready_image,_tmp_image;
    ImageDecodeInfo _decode_info;
    void* _cancel=nullptr;
    int _decoded_max_size,_original_width,_original_height,_ready_mode,_rotate=2,_rotated=1;
    double _scale=3,_scaled_image_scale=3,_decoded_scale,_fine_rotate=13,_scale_fit,_scale_max,_scale_min;
    bool _force_send=false,_has_full_resolution,_base_dirty,_fine_dirty,_is_identity_scale;
    bool _mirror_h=true,_mirrored_h=true,_mirror_v=true,_mirrored_v=true;
    ImageView(size_t,std::vector<std::pair<std::string,bool>>&);
    bool ReadImageInternal(int);
    bool ApplyDecodedImage(const ImageDecodeInfo&,bool);
    void ApplyEXIFOrientation(int);
    void SetupInitialScale(int,int);
    void RotateFine(int);
    std::string notice;
    bool RenderImage(){ _err_str="Image too large";return false; }
    void DenoteState(const char* stage=nullptr){notice=stage?stage:"";}
};
''' + section(view,'ImageView::ImageView(', 'ImageView::~ImageView()') +
section(view,'bool ImageView::ReadImageInternal(', 'void ImageView::CancelPrefetch()') +
section(view,'void ImageView::ApplyEXIFOrientation(', 'bool ImageView::RefreshWGI()') +
section(view,'void ImageView::RotateFine(', 'void ImageView::Shift(') +
section(view,'void ImageView::SetupInitialScale(', 'bool ImageView::EnsureReadyAndScaled()') + r'''
int main(){
    g_settings.CompileMasks();
    assert(g_settings._compiled_masks.size()==24);
    for (int i=0;i<10000;++i) {
        assert(g_settings.MatchFile("dir/picture.JpG") && !g_settings.MatchFile("file.tmp"));
    }
    g_settings._image_masks=" *.abc ;  \tfile?.dat\t,*.TT; ,";
    g_settings.CompileMasks();
    assert(g_settings._compiled_masks.size()==3 && g_settings.MatchFile("dir/FILE1.DAT"));
    assert(g_settings.MatchFile("x.tt") && g_settings.MatchFile("x.ABC") && !g_settings.MatchFile("x.jpg"));
    std::vector<std::pair<std::string,bool>> files(10000, {std::string(80,'x'),false});
    for (bool orient:{false,true}) for (int i=1;i<=8;++i) {
        g_settings.orientation=orient;
        ImageView disk(1,files),cached(1,files);
        assert(disk._all_files.data()==files.data() && cached._all_files.data()==files.data());
        DecoderFactory::info.orientation=i;
        cached._prefetch_next.valid=true;
        cached._prefetch_next.info=DecoderFactory::info;
        int previous=DecoderFactory::calls;
        assert(cached.ReadImageInternal(80) && DecoderFactory::calls==previous);
        assert(disk.ReadImageInternal(80) && DecoderFactory::calls==previous+1);
        for (auto v:{&disk,&cached}) {
            assert(v->_scaled_image.Width()==0 && v->_fine_rotate==0 && v->_decoded_scale==.5);
            assert(!v->_mirrored_h && !v->_mirrored_v && !v->_rotated && v->_scale==-1);
            assert(v->_mirror_h==(orient && (i==2||i==5||i==7)) && v->_mirror_v==(orient && i==4));
            v->SetupInitialScale(320,80);
            assert(v->_scale==(orient && i>=5?.5:1.));
        }
        assert(disk._rotate==cached._rotate);
        cached.RotateFine(46);
        assert(cached.notice=="Image too large" && cached._fine_rotate==0 && cached._rotate==disk._rotate);
        cached._prefetch_prev.valid=true; cached._prefetch_prev.info.sourceWidth=0;
        assert(!cached.ReadImageInternal(80) && !cached._err_str.empty());
    }
}
''')
