#include "ImageDecoder.h"
#include "ImageDecoder_tiff.h"

#ifdef HAVE_TIFF
#include <tiff.h>
#include <tiffio.h>
#include "external/stb_image_resize2.h"
#include <string>
#include <vector>
#include <algorithm>
#include <atomic>
#include <cstring>

#include <strings.h>

class TiffImageDecoder : public ImageDecoder {
public:
	const char* Name() const override { return "libtiff"; }

	bool SupportsDecodeScaling(const std::string&) const override { return true; }

	bool CanHandle(const char* ext) const override
	{
		if (!ext) return false;
		return strcasecmp(ext, "tiff") == 0 || strcasecmp(ext, "tif") == 0;
	}

	bool Decode(const std::string& path, Image& out, ImageDecodeInfo& info,
	            int maxPixelSize, const DecodeCancelFlag* cancel) override
	{
		if (DecodeCancelled(cancel)) return false;
		info = {};

		struct TiffCloser { void operator()(TIFF* t) const { if (t) TIFFClose(t); } };
		std::unique_ptr<TIFF, TiffCloser> tif(TIFFOpen(path.c_str(), "r"));
		if (!tif) return false;

		uint32_t image_width = 0, image_height = 0;
		if (!TIFFGetField(tif.get(), TIFFTAG_IMAGEWIDTH, &image_width) ||
		    !TIFFGetField(tif.get(), TIFFTAG_IMAGELENGTH, &image_height) ||
		    image_width == 0 || image_height == 0) {
			return false;
		}

		if ((uint64_t)image_width * image_height > kMaxImagePixels) {
			return false;
		}
		info.sourceWidth = (int)image_width;
		info.sourceHeight = (int)image_height;

		int targetWidth = (int)image_width;
		int targetHeight = (int)image_height;
		if (maxPixelSize > 0 &&
		    ((int)image_width > maxPixelSize || (int)image_height > maxPixelSize)) {
			float scale = (float)maxPixelSize / (float)std::max(image_width, image_height);
			targetWidth  = std::max(1, (int)(image_width  * scale));
			targetHeight = std::max(1, (int)(image_height * scale));
		}

		// TIFFReadRGBAImageOriented stores RGBA as uint32 per pixel
		std::vector<uint32_t> rgba_buf(image_width * image_height);
		if (!TIFFReadRGBAImageOriented(tif.get(), image_width, image_height,
		                               rgba_buf.data(), ORIENTATION_TOPLEFT, 0)) {
			return false;
		}
		tif.reset(); // close file handle as soon as read completes
		if (DecodeCancelled(cancel)) return false;

		// Pack RGB into the same allocation for thumbnails. Read the entire
		// native-endian word before writing the three overlapping bytes.
		const bool thumbnail = targetWidth != (int)image_width || targetHeight != (int)image_height;
		out.Resize(targetWidth, targetHeight, 3);
		auto* rgb = thumbnail ? reinterpret_cast<uint8_t*>(rgba_buf.data()) : static_cast<uint8_t*>(out.Data());
		for (uint32_t y = 0; y < image_height; ++y) {
			if (DecodeCancelled(cancel)) return false;
			const size_t offset = size_t(y) * image_width;
			for (uint32_t x = 0; x < image_width; ++x) {
				const uint32_t pixel = rgba_buf[offset + x];
				uint8_t* dst = rgb + (offset + x) * 3;
				dst[0] = TIFFGetR(pixel);
				dst[1] = TIFFGetG(pixel);
				dst[2] = TIFFGetB(pixel);
			}
		}

		if (thumbnail && !stbir_resize_uint8_linear(rgb, image_width, image_height, 0,
			static_cast<uint8_t*>(out.Data()), targetWidth, targetHeight, 0, STBIR_RGB)) return false;
		if (DecodeCancelled(cancel)) return false;
		info.fullResolution = (out.Width() == info.sourceWidth && out.Height() == info.sourceHeight);
		return true;
	}
};
#endif // HAVE_TIFF

void CreateTiffDecoder(std::vector<std::shared_ptr<ImageDecoder>>& decoders)
{
#ifdef HAVE_TIFF
	decoders.push_back(std::make_shared<TiffImageDecoder>());
#endif
}
