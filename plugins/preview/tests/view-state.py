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
#include <FileVersion.h>
#include <atomic>
#include <thread>
#include <fstream>
#include <cmath>
#include <unistd.h>
using DecodeCancelFlag=std::atomic<bool>;
bool DecodeCancelled(const DecodeCancelFlag* ptr){return ptr && *ptr;}
int FileSizeString(off_t){return 1;}
void StrWide2MB(int,std::string&){}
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
    int w=80,h=40; char pixel=0;
    int Width() const {return w;} int Height() const {return h;}
    void Resize() {w=h=0;}
};
struct ImageDecodeInfo {int sourceWidth=160,sourceHeight=80,orientation=1;bool fullResolution=false;};
struct DecoderFactory {
    static inline ImageDecodeInfo info;
    static inline int calls=0;
    static DecoderFactory* FindDecoder(const std::string&){static DecoderFactory decoder;return &decoder;}
    bool SupportsDecodeScaling(const std::string&){return true;}
    bool Decode(const std::string& path,Image& image,ImageDecodeInfo& out,int,const DecodeCancelFlag*){
        ++calls; image={}; std::ifstream(path).get(image.pixel); out=info;return true;
    }
};
struct ImageView {
    std::vector<std::pair<std::string,bool>>& _all_files;
    size_t _initial_file,_cur_file;
    struct {struct {int X=0,Y=0;} PixPerCell;} _wgi;
    struct {int X=0,Y=0;} _size;
    struct PrefetchedImage {struct stat version{};bool valid=false;std::string file="test";int max_pixel_size=80;
        Image image;ImageDecodeInfo info;} _prefetch_next,_prefetch_prev;
    std::mutex _prefetch_mtx;
    std::string _render_file="test",_err_str;
    Image _orig_image,_scaled_image,_base_image,_ready_image,_tmp_image;
    ImageDecodeInfo _decode_info;
    const DecodeCancelFlag* _cancel=nullptr;
    struct stat _render_stat{};
    std::thread _prefetch_thread,_fullres_thread;
    DecodeCancelFlag _prefetch_cancel{false},_fullres_cancel{false},_fullres_ready{false},_fullres_done{false};
    Image _fullres_img; ImageDecodeInfo _fullres_info; std::string _fullres_file,_file_size_str;
    bool IterateFile(bool); void CancelAndJoinFullRes(); void CancelPrefetch(); void StartPrefetch();
    void RequestResolution(int);
    bool ApplyPendingFullRes(); bool ReadImage(); bool PrepareImage(); bool Iterate(bool);
    void JustReset(){} const auto& CurFile() const {return _all_files[_cur_file].first;}
    void FinishPrefetch(){if(_prefetch_thread.joinable())_prefetch_thread.join();}
    bool render=true;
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
    bool RenderImage(){ if(!render)_err_str="Image too large";return render; }
    void DenoteState(const char* stage=nullptr){notice=stage?stage:"";}
};
''' + section(view,'ImageView::ImageView(', 'ImageView::~ImageView()') +
section(view,'bool ImageView::IterateFile(', 'void ImageView::ApplyEXIFOrientation(') +
section(view,'bool ImageView::Iterate(', 'void ImageView::Scale(') +
section(view,'void ImageView::ApplyEXIFOrientation(', 'bool ImageView::RefreshWGI()') +
section(view,'void ImageView::RotateFine(', 'void ImageView::Shift(') +
section(view,'void ImageView::SetupInitialScale(', 'bool ImageView::EnsureReadyAndScaled()') + r'''
int main(int argc, char **argv){
    assert(argc==2 && !chdir(argv[1]));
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
        cached.render=false;
        cached.RotateFine(46);
        assert(cached.notice=="Image too large" && cached._fine_rotate==0 && cached._rotate==disk._rotate);
        cached._prefetch_prev.valid=true; cached._prefetch_prev.info.sourceWidth=0;
        assert(!cached.ReadImageInternal(80) && !cached._err_str.empty());
    }

    std::ofstream("a")<<'a'; std::ofstream("b")<<'b';
    std::vector<std::pair<std::string,bool>> pair{{"a",false},{"b",false}};
    ImageView v(0,pair);
    v._wgi.PixPerCell={1,1}; v._size={80,80};
    DecoderFactory::info={}; DecoderFactory::info.fullResolution=true;
    DecoderFactory::calls=0;
    assert(v.PrepareImage()); v.StartPrefetch(); v.FinishPrefetch();
    for(bool forward : {true,true,false,false}) {
        assert(v.Iterate(forward)); v.FinishPrefetch();
        assert(v._orig_image.pixel==v.CurFile()[0] && DecoderFactory::calls==2);
    }
    std::ofstream("c")<<'c'; assert(!rename("c","b"));
    assert(v.Iterate(true)); v.FinishPrefetch();
    assert(v._orig_image.pixel=='c' && DecoderFactory::calls==3);
    // A discarded version must never be selectable again, even if a later
    // replacement reuses the first file's inode and timestamps.
    for (const auto* slot : {&v._prefetch_next, &v._prefetch_prev})
        assert(!slot->valid || slot->file!="b");
    v.RequestResolution(0); v._fullres_thread.join();
    std::ofstream("d")<<'d'; assert(!rename("d","b"));
    assert(!v.ApplyPendingFullRes() && v._orig_image.pixel=='c');
    assert(v.PrepareImage() && v._orig_image.pixel=='d');
    v.RequestResolution(0); v._fullres_thread.join();
    assert(v.ApplyPendingFullRes() && v._orig_image.pixel=='d');
}
''')
