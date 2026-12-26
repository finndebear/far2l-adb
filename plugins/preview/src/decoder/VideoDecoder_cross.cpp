#include "VideoDecoder.h"
#include "external/stb_image.h"
#include "../PreviewLog.h"
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <cmath>
#include <algorithm>
#include <vector>
#include <array>
#include <memory>
#include <spawn.h>
#include <sys/wait.h>
#include <unistd.h>
#include <fcntl.h>
#include <signal.h>
#include <cerrno>
#include <poll.h>
#include <chrono>

extern char **environ;

#ifdef HAVE_FFMPEG
extern "C" {
#include <libavformat/avformat.h>
#include <libavcodec/avcodec.h>
#include <libswscale/swscale.h>
#include <libavutil/imgutils.h>
#include <libavutil/opt.h>
}
#endif

namespace {

using Clock = std::chrono::steady_clock;

struct DecodeBudget {
	Clock::time_point deadline;
	const DecodeCancelFlag* cancel;

	bool Expired() const { return DecodeCancelled(cancel) || Clock::now() >= deadline; }
};
class CrossPlatformVideoDecoder final : public ImageDecoder {
public:
	bool Decode(const std::string& path, Image& out, ImageDecodeInfo& info,
	            int maxPixelSize, const DecodeCancelFlag* cancel) override;
	bool CanHandle(const char* ext) const override;
	const char* Name() const override { return "CrossPlatformVideo"; }

private:
#ifdef HAVE_FFMPEG
	bool DecodeViaLibAV(const std::string& path, Image& out, ImageDecodeInfo& info,
	                    int maxPixelSize, const DecodeBudget& budget);
#endif
	bool DecodeViaFFmpegCLI(const std::string& path, Image& out, ImageDecodeInfo& info,
	                        int maxPixelSize, const DecodeBudget& budget);
};

bool CrossPlatformVideoDecoder::CanHandle(const char* ext) const
{
	return VideoHelpers::IsVideoExtension(ext);
}

#ifdef HAVE_FFMPEG
bool CrossPlatformVideoDecoder::DecodeViaLibAV(const std::string& path, Image& out, ImageDecodeInfo& info,
                                              int maxPixelSize, const DecodeBudget& budget)
{
	AVFormatContext* fmtCtx = avformat_alloc_context();
	if (!fmtCtx) return false;
	fmtCtx->interrupt_callback = {[](void* opaque) -> int {
		return static_cast<const DecodeBudget*>(opaque)->Expired();
	}, const_cast<DecodeBudget*>(&budget)};
	if (avformat_open_input(&fmtCtx, path.c_str(), nullptr, nullptr) != 0) {
		return false;
	}
	struct FormatGuard {
		AVFormatContext* ctx;
		~FormatGuard() { if (ctx) avformat_close_input(&ctx); }
	} fmtGuard{fmtCtx};

	if (avformat_find_stream_info(fmtCtx, nullptr) < 0) {
		return false;
	}

	int videoStreamIdx = av_find_best_stream(fmtCtx, AVMEDIA_TYPE_VIDEO, -1, -1, nullptr, 0);
	if (videoStreamIdx < 0) {
		return false;
	}

	AVCodecParameters* codecPar = fmtCtx->streams[videoStreamIdx]->codecpar;
	const AVCodec* codec = avcodec_find_decoder(codecPar->codec_id);
	if (!codec) return false;

	AVCodecContext* codecCtx = avcodec_alloc_context3(codec);
	if (!codecCtx) return false;
	struct CodecGuard {
		AVCodecContext* ctx;
		~CodecGuard() { if (ctx) avcodec_free_context(&ctx); }
	} codecGuard{codecCtx};

	codecCtx->max_pixels = kMaxImagePixels;
	if (avcodec_parameters_to_context(codecCtx, codecPar) < 0 ||
	    avcodec_open2(codecCtx, codec, nullptr) < 0) {
		return false;
	}

	double durationSec = (fmtCtx->duration > 0) ? (static_cast<double>(fmtCtx->duration) / AV_TIME_BASE) : 10.0;
	if (durationSec <= 0.0 || std::isnan(durationSec) || std::isinf(durationSec)) durationSec = 10.0;

	int videoW = codecCtx->width > 0 ? codecCtx->width : 1920;
	int videoH = codecCtx->height > 0 ? codecCtx->height : 1080;

	const int margin = 6;
	int maxCellDim = 480;
	if (maxPixelSize > 0) {
		maxCellDim = std::clamp((maxPixelSize - 4 * margin) / 3, 180, 640);
	}
	int cellW = maxCellDim;
	int cellH = maxCellDim;
	if (videoW >= videoH) {
		cellW = maxCellDim;
		cellH = std::max(60, static_cast<int>(std::round(static_cast<double>(cellW) * videoH / videoW)));
	} else {
		cellH = maxCellDim;
		cellW = std::max(60, static_cast<int>(std::round(static_cast<double>(cellH) * videoW / videoH)));
	}

	SwsContext* sws = sws_getContext(codecCtx->width, codecCtx->height, codecCtx->pix_fmt,
	                                 cellW, cellH, AV_PIX_FMT_RGB24,
	                                 SWS_FAST_BILINEAR, nullptr, nullptr, nullptr);
	if (!sws) return false;
	struct SwsGuard {
		SwsContext* s;
		~SwsGuard() { if (s) sws_freeContext(s); }
	} swsGuard{sws};

	AVFrame* rawFrame = av_frame_alloc();
	AVPacket* packet = av_packet_alloc();
	if (!rawFrame || !packet) {
		if (rawFrame) av_frame_free(&rawFrame);
		if (packet) av_packet_free(&packet);
		return false;
	}
	struct FrameGuard {
		AVFrame* f;
		AVPacket* p;
		~FrameGuard() {
			if (f) av_frame_free(&f);
			if (p) av_packet_free(&p);
		}
	} frameGuard{rawFrame, packet};

	const int numFrames = 9;
	std::vector<Image> frames;
	std::vector<std::string> timecodes;
	frames.reserve(numFrames);
	timecodes.reserve(numFrames);

	for (int i = 0; i < numFrames; ++i) {
		if (budget.Expired()) return false;

		double targetSec = durationSec * (static_cast<double>(i + 1) / (numFrames + 1));
		int64_t targetTs = static_cast<int64_t>(targetSec * AV_TIME_BASE);
		av_seek_frame(fmtCtx, -1, targetTs, AVSEEK_FLAG_BACKWARD);
		avcodec_flush_buffers(codecCtx);

		bool gotFrame = false;
		while (!gotFrame && av_read_frame(fmtCtx, packet) >= 0) {
			if (budget.Expired()) return false;

			if (packet->stream_index == videoStreamIdx) {
				if (avcodec_send_packet(codecCtx, packet) >= 0) {
					if (avcodec_receive_frame(codecCtx, rawFrame) >= 0) {
						Image frame(cellW, cellH, 3);
						uint8_t* dstData[1] = { static_cast<uint8_t*>(frame.Data()) };
						int dstLinesize[1] = { cellW * 3 };

						sws_scale(sws, rawFrame->data, rawFrame->linesize,
						          0, codecCtx->height, dstData, dstLinesize);

						frames.push_back(std::move(frame));
						timecodes.push_back(VideoHelpers::FormatTimecode(targetSec));
						gotFrame = true;
					}
				}
			}
			av_packet_unref(packet);
		}

		if (!gotFrame && !frames.empty()) {
			frames.push_back(frames.back());
			timecodes.push_back(timecodes.back());
		}
	}

	if (frames.empty()) return false;

	while (frames.size() < static_cast<size_t>(numFrames)) {
		frames.push_back(frames.back());
		timecodes.push_back(timecodes.back());
	}

	if (!VideoHelpers::ComposeGrid(frames, timecodes, cellW, cellH, margin, out)) {
		return false;
	}

	info.sourceWidth = out.Width();
	info.sourceHeight = out.Height();
	info.orientation = 1;
	info.fullResolution = true;
	return true;
}
#endif

bool CrossPlatformVideoDecoder::DecodeViaFFmpegCLI(const std::string& path, Image& out, ImageDecodeInfo& info,
                                                   int maxPixelSize, const DecodeBudget& budget)
{
	if (budget.Expired()) return false;
	int pipefd[2];
	if (pipe(pipefd) != 0) return false;

	posix_spawn_file_actions_t actions;
	const int init = posix_spawn_file_actions_init(&actions);
	if (init != 0
			|| posix_spawn_file_actions_addclose(&actions, pipefd[0]) != 0
			|| posix_spawn_file_actions_adddup2(&actions, pipefd[1], STDOUT_FILENO) != 0
			|| posix_spawn_file_actions_addclose(&actions, pipefd[1]) != 0
			|| posix_spawn_file_actions_addopen(&actions, STDERR_FILENO, "/dev/null", O_WRONLY, 0) != 0
			|| posix_spawn_file_actions_addopen(&actions, STDIN_FILENO, "/dev/null", O_RDONLY, 0) != 0) {
		if (!init) posix_spawn_file_actions_destroy(&actions);
		close(pipefd[0]);
		close(pipefd[1]);
		return false;
	}

	// Scale before buffering the 30-frame thumbnail window.
	const char* filter = "scale=360:360:flags=fast_bilinear:force_original_aspect_ratio=decrease:force_divisible_by=2,thumbnail=30,tile=3x3";
	constexpr size_t maxOutput = 8 * 1024 * 1024;
	constexpr int maxSide = 3 * 360;
	const char* argv[] = {
		"ffmpeg",
		"-v", "error",
		"-ss", "0.5",
		"-i", path.c_str(),
		"-vf", filter,
		"-frames:v", "1",
		"-f", "image2pipe",
		"-vcodec", "png",
		"-",
		nullptr
	};

	pid_t pid = 0;
	int spawn_res = posix_spawnp(&pid, "ffmpeg", &actions, nullptr, const_cast<char* const*>(argv), environ);
#ifdef __APPLE__
    // Finder launches need not inherit the user's Homebrew PATH.
    if (spawn_res == ENOENT) {
        const char* paths[] = {"/opt/homebrew/bin/ffmpeg", "/usr/local/bin/ffmpeg"};
        for (const char* executable : paths) {
            spawn_res = posix_spawn(&pid, executable, &actions, nullptr,
                                   const_cast<char* const*>(argv), environ);
            if (spawn_res != ENOENT) break;
        }
    }
#endif
	posix_spawn_file_actions_destroy(&actions);
	close(pipefd[1]);

	if (spawn_res != 0) {
		close(pipefd[0]);
		return false;
	}
	struct ChildGuard {
		pid_t pid;
		int fd;
		~ChildGuard() {
			if (fd >= 0) close(fd);
			if (pid <= 0) return;
			int result;
			do { result = waitpid(pid, nullptr, WNOHANG); } while (result < 0 && errno == EINTR);
			if (result == 0) {
				kill(pid, SIGKILL);
				do { result = waitpid(pid, nullptr, 0); } while (result < 0 && errno == EINTR);
			}
		}
	} child{pid, pipefd[0]};

	std::vector<uint8_t> buffer;
	buffer.reserve(256 * 1024);
	std::array<uint8_t, 65536> chunk;
	while (true) {
		if (budget.Expired()) return false;
		struct pollfd ready{child.fd, POLLIN, 0};
		int polled = poll(&ready, 1, 50);
		if (polled == 0 || (polled < 0 && errno == EINTR)) continue;
		if (polled < 0 || (ready.revents & (POLLERR | POLLNVAL))) return false;
		ssize_t bytesRead = read(child.fd, chunk.data(), chunk.size());
		if (bytesRead > 0) {
			if (size_t(bytesRead) > maxOutput - buffer.size()) return false;
			buffer.insert(buffer.end(), chunk.data(), chunk.data() + bytesRead);
		} else if (bytesRead == 0) {
			break; // EOF
		} else {
			if (errno == EINTR) continue;
			return false;
		}
	}
	close(child.fd);
	child.fd = -1;

	int status = 0;
	for (;;) {
		if (budget.Expired()) return false;
		pid_t result = waitpid(pid, &status, WNOHANG);
		if (result == pid) {
			child.pid = 0;
			break;
		}
		if (result < 0) {
			if (errno == EINTR) continue;
			return false;
		}
		poll(nullptr, 0, 50);
	}
	if (!WIFEXITED(status) || WEXITSTATUS(status) != 0) return false;

	if (buffer.empty()) return false;

	int w = 0, h = 0, comp = 0;
	if (!stbi_info_from_memory(buffer.data(), static_cast<int>(buffer.size()), &w, &h, &comp)
			|| w < 1 || h < 1 || w > maxSide || h > maxSide) return false;
	stbi_uc* rgb = stbi_load_from_memory(buffer.data(), static_cast<int>(buffer.size()), &w, &h, &comp, 3);
	if (!rgb || w <= 0 || h <= 0) {
		if (rgb) stbi_image_free(rgb);
		return false;
	}
	std::unique_ptr<stbi_uc, decltype(&stbi_image_free)> pixels(rgb, &stbi_image_free);

	out.Resize(w, h, 3);
	out.Assign(rgb, static_cast<size_t>(w) * h * 3);

	info.sourceWidth = w;
	info.sourceHeight = h;
	info.orientation = 1;
	info.fullResolution = true;
	return true;
}

// Probe content rather than trusting the extension. The fallback decoder
// also sees files with an unrelated name or no extension at all.
static bool HasVideoSignature(const std::string& path)
{
	std::unique_ptr<FILE, decltype(&fclose)> file(fopen(path.c_str(), "rb"), fclose);
	if (!file) return false;
	unsigned char data[512];
	const size_t n = fread(data, 1, sizeof(data), file.get());
	auto tag = [&](size_t offset, const char* text) {
		return n >= offset + 4 && !memcmp(data + offset, text, 4);
	};
	if (n >= 8 && (tag(4, "ftyp") || tag(4, "moov") || tag(4, "mdat") || tag(4, "wide") || tag(4, "free"))) {
		const uint32_t size = (uint32_t(data[0]) << 24) | (uint32_t(data[1]) << 16) |
		                      (uint32_t(data[2]) << 8) | data[3];
		if (size <= 1 || (size >= 8 && (data[0] == 0 || tag(4, "mdat")))) return true;
	}
	if (tag(0, "\x1a\x45\xdf\xa3") || tag(0, "\x30\x26\xb2\x75") ||
	    tag(0, ".RMF") || tag(0, "OggS") || (tag(0, "RIFF") && tag(8, "AVI ")) ||
	    tag(0, "FLV\x01") ||
	    tag(0, "\x00\x00\x01\xba") || tag(0, "\x00\x00\x01\xb3")) return true;
	// MPEG transport streams may have a four-byte timestamp or parity bytes.
	for (size_t stride : {188, 192, 204}) {
		for (size_t start = 0; start + 2 * stride < n; ++start) {
			if (data[start] == 0x47 && data[start + stride] == 0x47 && data[start + 2 * stride] == 0x47)
				return true;
		}
	}
	return false;
}

bool CrossPlatformVideoDecoder::Decode(const std::string& path, Image& out, ImageDecodeInfo& info,
                                       int maxPixelSize, const DecodeCancelFlag* cancel)
{
	const DecodeBudget budget{Clock::now() + std::chrono::seconds(15), cancel};
	if (budget.Expired()) return false;
#ifdef HAVE_FFMPEG
	if (DecodeViaLibAV(path, out, info, maxPixelSize, budget)) {
		return true;
	}
#endif
	return !budget.Expired() && HasVideoSignature(path) &&
	       DecodeViaFFmpegCLI(path, out, info, maxPixelSize, budget);
}

} // namespace

void CreateCrossPlatformVideoDecoders(std::vector<std::shared_ptr<ImageDecoder>>& decoders)
{
	decoders.push_back(std::make_shared<CrossPlatformVideoDecoder>());
}
