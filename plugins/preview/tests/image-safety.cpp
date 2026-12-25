#include <algorithm>
#include <cassert>
#include <climits>
#include <chrono>
#include <cstdio>
#ifdef HAVE_TIFF
#include <tiffio.h>
#include "../src/decoder/external/stb_image_resize2.h"
#endif
#include <cstdlib>
#include <cstring>
#include <new>
#include <stdexcept>
#include <string>
#include "../src/Image.h"
#include "../src/decoder/ImageDecoder.h"
#include "fallback.inc"

static bool fail_allocation = false;
static size_t large_allocations = 0, threshold = 4096;
void* operator new(std::size_t size)
{
    if (size >= threshold) ++large_allocations;
    if (fail_allocation && size >= 4096) throw std::bad_alloc();
    if (void* data = std::malloc(size ? size : 1)) return data;
    throw std::bad_alloc();
}
void operator delete(void* data) noexcept { std::free(data); }
void* operator new[](std::size_t n) { return ::operator new(n); }
void operator delete[](void* data) noexcept { ::operator delete(data); }

class AllocationDecoder : public ImageDecoder {
public:
    bool Decode(const std::string&, Image& out, ImageDecodeInfo&, int, const DecodeCancelFlag*) override
    { out.Resize(256, 128); return true; }
    bool CanHandle(const char*) const override { return true; }
    const char* Name() const override { return "AllocationDecoder"; }
};

static void CheckFailure()
{
    Image source(256, 128), destination(3, 2);
    std::fill_n(static_cast<unsigned char*>(destination.Data()), destination.Size(), 42);
    const auto original = destination;
    bool failed = false;
    fail_allocation = true;
    try { source.Rotate(destination, true); } catch (const std::bad_alloc&) { failed = true; }
    fail_allocation = false;
    assert(failed && destination.Width() == original.Width() && destination.Height() == original.Height());
    assert(destination.Size() == original.Size() && !std::memcmp(destination.Data(), original.Data(), original.Size()));
    failed = false;
    try { destination.Resize(INT_MAX, INT_MAX, 4); } catch (const std::length_error&) { failed = true; }
    assert(failed && destination.Size() == original.Size());
    FallbackImageDecoder decoder({std::make_shared<AllocationDecoder>()});
    ImageDecodeInfo info;
    fail_allocation = true;
    const bool decoded = decoder.Decode("file.png", destination, info, 0, nullptr);
    fail_allocation = false;
    assert(!decoded && destination.Size() == original.Size());
    assert(decoder.Decode("file.png", destination, info, 0, nullptr));
    assert(destination.Width() == 256 && destination.Height() == 128);
}

static void CheckTransforms()
{
    for (const int channels : {3, 4}) for (const int width : {0, 1, 2, 17, 1025})
        for (const int height : {0, 1, 2, 3, 33}) {
            Image image(width, height, channels);
            for (size_t i = 0; i < image.Size(); ++i) static_cast<unsigned char*>(image.Data())[i] = (i * 31) % 251;
            const Image original = image;
            image.MirrorV();
            for (int y = 0; y < image.Height(); ++y) for (int x = 0; x < image.Width(); ++x)
                for (int c = 0; c < channels; ++c)
                    assert(*image.Ptr(x, y, c) == *original.Ptr(x, height - 1 - y, c));
            image.MirrorV();
            assert(image.Size() == original.Size());
            if (image.Size()) assert(!std::memcmp(image.Data(), original.Data(), image.Size()));
            if (!image.Size()) continue;
            Image rotated, restored;
            image.Rotate(rotated, true);rotated.Rotate(restored, false);
            assert(restored.Width() == width && restored.Height() == height);
            assert(!std::memcmp(restored.Data(), original.Data(), original.Size()));
        }
    Image source(256, 128, 3), scaled, rotated;
    for (bool native : {false, true}) {
        source.Scale(scaled, .5, native);
        assert(scaled.Width() == 128 && scaled.Height() == 64);
        source.Scale(scaled, 2, native);
        assert(scaled.Width() == 512 && scaled.Height() == 256);
        source.RotateArbitrary(rotated, 7, false, native);
        assert(rotated.Width() >= source.Width() && rotated.Height() >= source.Height());
    }
}

extern unsigned test_threads, launched;
extern unsigned long long test_budget;
static int released;
static void CheckRotationBudget()
{
    Image frame(2,2);
    *frame.Ptr(0,0)=42;
    Image panorama(20000,100);
    for (bool native : {false,true}) {
        bool limited=false;
        large_allocations=0;
        try { panorama.RotateArbitrary(frame,45,false,native); }
        catch (const std::length_error&) { limited=true; }
        assert(limited && !large_allocations && frame.Size()==12 && *frame.Ptr(0,0)==42);
    }
    {
        Image src, scaled;
        src.AdoptRGB(Image::Pixels(new unsigned char[256*128*3]{}, [](void* p){
            ++released; delete[] static_cast<unsigned char*>(p);
        }),256,128);
        src.Scale(scaled,1.5,true);
        large_allocations=0;
        Image copy(src);
        assert(large_allocations==1 && copy.Size()==src.Size() && !memcmp(copy.Data(),src.Data(),src.Size()));
        large_allocations=0;
        Image moved=std::move(src);
        assert(!large_allocations && !src.Size() && !released);
        moved.Scale(scaled,.5,true);
        assert(scaled.Width()==128);
    }
    assert(released==1);
    {
        Image src(64,64), dst, software;
        *src.Ptr(32,32)=212;
        src.RotateArbitrary(software,20,false,false);
        test_budget=src.Size()+software.Size();
        src.RotateArbitrary(dst,20,false,true);
        assert(dst.Size()==software.Size() && !memcmp(dst.Data(),software.Data(),dst.Size()));
        --test_budget;
        bool limited=false;
        try { src.RotateArbitrary(dst,20,false,true); }
        catch (const std::length_error&) { limited=true; }
        assert(limited && !memcmp(dst.Data(),software.Data(),dst.Size()));
        test_budget=512ULL*1024*1024;
    }
    for (int w : {32, 1920}) {
        Image src(w,w==32?32:1080), serial, result;
        for (size_t i=0; i<src.Size(); ++i) static_cast<unsigned char*>(src.Data())[i]=i%251;
        test_threads=1;
        src.RotateArbitrary(serial,20,false,false);
        test_threads=12;
        launched=0;
        auto start=std::chrono::steady_clock::now();
        for (int n=0; n<(w==32?100:1); ++n) src.RotateArbitrary(result,20,false,false);
        auto us=std::chrono::duration_cast<std::chrono::microseconds>(std::chrono::steady_clock::now()-start);
        printf("width %d: %u workers in %lld us\n",w,launched,(long long)us.count());
        assert(w==32 ? launched==0 : launched>0);
        assert(result.Size()==serial.Size() && !memcmp(result.Data(),serial.Data(),result.Size()));
    }
}

#ifdef HAVE_TIFF
extern DecodeCancelFlag* cancel_during_read;
void CreateTiffDecoder(std::vector<std::shared_ptr<ImageDecoder>>&);
static void CheckTiff(const std::string& path)
{
    constexpr int w=128,h=64;
    TIFF* file=TIFFOpen(path.c_str(),"w");
    assert(file);
    TIFFSetField(file,TIFFTAG_IMAGEWIDTH,w);
    TIFFSetField(file,TIFFTAG_IMAGELENGTH,h);
    TIFFSetField(file,TIFFTAG_SAMPLESPERPIXEL,3);
    TIFFSetField(file,TIFFTAG_BITSPERSAMPLE,8);
    TIFFSetField(file,TIFFTAG_ORIENTATION,ORIENTATION_BOTLEFT);
    TIFFSetField(file,TIFFTAG_PHOTOMETRIC,PHOTOMETRIC_RGB);
    TIFFSetField(file,TIFFTAG_PLANARCONFIG,PLANARCONFIG_CONTIG);
    Image rgb(w,h), expected(32,16), out;
    for (int y=0;y<h;++y) {
        for (int x=0;x<w;++x) {
            auto* p=rgb.Ptr(x,y);
            p[0]=x; p[1]=y; p[2]=255-x-y;
        }
    }
    for (int y=0;y<h;++y) assert(TIFFWriteScanline(file,rgb.Ptr(0,h-y-1),y,0)==1);
    TIFFClose(file);
    assert(stbir_resize_uint8_linear(rgb.Ptr(0,0),w,h,0,expected.Ptr(0,0),32,16,0,STBIR_RGB));
    std::vector<std::shared_ptr<ImageDecoder>> backends;
    CreateTiffDecoder(backends);
    auto decoder=backends.at(0);
    ImageDecodeInfo info;
    assert(decoder->SupportsDecodeScaling(path));
    large_allocations=0; threshold=w*h*3;
    assert(decoder->Decode(path,out,info,32,nullptr));
    assert(large_allocations==1 && !info.fullResolution && out.Size()==expected.Size());
    assert(!memcmp(out.Data(),expected.Data(),out.Size()));
    threshold=4096;
    assert(decoder->Decode(path,out,info,0,nullptr));
    assert(info.fullResolution && !memcmp(out.Data(),rgb.Data(),rgb.Size()));
    DecodeCancelFlag stop{false};
    cancel_during_read=&stop;
    assert(!decoder->Decode(path,out,info,32,&stop) && stop.load());
    cancel_during_read=nullptr;
    puts("TIFF channels, orientation, full-size allocations and cancellation: PASS");
}
#endif

void CreateCrossPlatformDecoders(std::vector<std::shared_ptr<ImageDecoder>>&);
#ifdef __APPLE__
void CreateMacDecoders(std::vector<std::shared_ptr<ImageDecoder>>&);
#endif

int main(int argc, char** argv)
{
    CheckFailure();
    CheckTransforms();
    CheckRotationBudget();
#ifdef HAVE_TIFF
    CheckTiff(std::string(argv[1])+".tiff");
#endif
    std::vector<std::shared_ptr<ImageDecoder>> backends;
    CreateCrossPlatformDecoders(backends);
#ifdef __APPLE__
    CreateMacDecoders(backends);
#endif
    for (const auto& backend : backends) if (backend->CanHandle("png")) {
        Image image;
        ImageDecodeInfo info;
        assert(backend->Decode(argv[1], image, info, 0, nullptr));
        assert(image.Width() == 4 && image.Height() == 2 && info.sourceWidth == 4 && info.sourceHeight == 2);
        for (int y = 0; y < 2; ++y) for (int x = 0; x < 4; ++x) for (int c = 0; c < 3; ++c)
            assert(*image.Ptr(x, y, c) == x * 3 + c);
        FallbackImageDecoder wrapped({backend});
        fail_allocation = true;
        const bool decoded = wrapped.Decode(argv[2], image, info, 0, nullptr);
        fail_allocation = false;
        if (std::string(backend->Name())=="stb_image") {
            // The full-size decoder transfers its malloc buffer without a second new[].
            assert(decoded && image.Width()==256 && image.Height()==128);
            for (size_t i=0; i<image.Size(); ++i)
                assert(static_cast<unsigned char*>(image.Data())[i] == i%256);
            auto pixels=image.Data();
            Image moved=std::move(image);
            assert(!image.Size() && moved.Data()==pixels);
            image=moved;
            assert(image.Data()!=pixels && !memcmp(image.Data(),pixels,image.Size()));
            moved.Resize(1,1);
            moved.Resize();
        } else {
            assert(!decoded && image.Width() == 4 && image.Height() == 2);
        }
        assert(wrapped.Decode(argv[2], image, info, 0, nullptr));
        assert(image.Width() == 256 && image.Height() == 128);
    }
}
