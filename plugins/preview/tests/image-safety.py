from pathlib import Path
import os
import platform
import shutil
import shlex
import struct
import subprocess
import tempfile
import zlib

ROOT = Path(__file__).resolve().parents[3]
with tempfile.TemporaryDirectory(prefix='preview-regression-') as tmp:
    directory = Path(tmp)
    # Compile the actual fallback decoder with isolated codec dependencies.
    source = (ROOT / 'plugins/preview/src/decoder/ImageDecoder.cpp').read_text()
    begin = source.index('namespace {\nclass FallbackImageDecoder')
    end = source.index('std::vector<std::shared_ptr<ImageDecoder>> DecoderFactory::CreateDecoders()', begin)
    (directory/'fallback.inc').write_text(source[begin:end])
    def chunk(kind, data):
        return struct.pack('>I', len(data)) + kind + data + struct.pack('>I', zlib.crc32(kind + data))
    png = directory/'test.png'
    png.write_bytes(b'\x89PNG\r\n\x1a\n' +
                    chunk(b'IHDR', struct.pack('>IIBBBBB', 4, 2, 8, 2, 0, 0, 0)) +
                    chunk(b'IDAT', zlib.compress((b'\0' + bytes(range(12))) * 2)) + chunk(b'IEND', b''))
    large_png = directory/'large.png'
    large_png.write_bytes(b'\x89PNG\r\n\x1a\n' +
                          chunk(b'IHDR', struct.pack('>IIBBBBB', 256, 128, 8, 2, 0, 0, 0)) +
                          chunk(b'IDAT', zlib.compress((b'\0' + bytes(range(256)) * 3) * 128)) +
                          chunk(b'IEND', b''))
    src = ROOT/'plugins/preview/src'
    rotation = (src/'Image.cpp').read_text()
    rotation = rotation.replace('std::thread::hardware_concurrency()', 'test_threads')
    rotation = rotation.replace('constexpr uint64_t budget = 512ULL * 1024 * 1024;', 'const uint64_t budget = test_budget;')
    rotation = rotation.replace('threads.emplace_back(rotate_y_range', '++launched; threads.emplace_back(rotate_y_range')
    (directory/'rotation.cpp').write_text('unsigned test_threads=12, launched=0; unsigned long long test_budget=512ULL*1024*1024;\n' + rotation)
    sources = ['plugins/preview/tests/image-safety.cpp', directory/'rotation.cpp',
               'plugins/preview/src/decoder/ImageDecoder_stb.cpp',
               'plugins/preview/src/decoder/ImageDecoder_common.cpp']
    flags = ['-I'+str(src)]
    if shutil.which('pkg-config') and not subprocess.call(['pkg-config','--exists','libtiff-4']):
        flags += ['-DHAVE_TIFF', *shlex.split(subprocess.check_output(
            ['pkg-config','--cflags','--libs','libtiff-4'], text=True))]
        # Cancel deterministically as soon as the real libtiff read returns.
        tiff = (src/'decoder/ImageDecoder_tiff.cpp').read_text()
        tiff = tiff.replace('tif.reset();', 'if (cancel_during_read) cancel_during_read->store(true); tif.reset();')
        (directory/'tiff.cpp').write_text('#include "ImageDecoder.h"\nDecodeCancelFlag* cancel_during_read=nullptr;\n'+tiff)
        sources.append(directory/'tiff.cpp')
        flags += ['-I'+str(src/'decoder')]
    if platform.system() == 'Darwin':
        sources += ['plugins/preview/src/decoder/ImageDecoder_mac.cpp']
        for framework in ['Accelerate', 'ImageIO', 'CoreGraphics', 'CoreFoundation']:
            flags += ['-framework', framework]
    else:
        flags += ['-pthread']
    executable = directory/'test'
    subprocess.run([os.environ.get('CXX', 'clang++'), '-std=c++17', '-g', '-O1',
                    '-fsanitize=address,undefined', '-fno-sanitize-recover=all', '-I'+str(directory),
                    *[str(ROOT/path) for path in sources], *flags, '-o', str(executable)], check=True)
    subprocess.run([str(executable), str(png), str(large_png)], check=True, timeout=60)
    print('Preview allocation failures, RGB/RGBA transforms and available PNG decoders: PASS')
