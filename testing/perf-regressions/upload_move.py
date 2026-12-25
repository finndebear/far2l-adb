from common import check

check('ADB and MTP move cleanup keeps new, replaced and edited entries', r'''
#include "LocalMoveSource.h"
#include <cassert>
#include <fstream>

int main(int argc, char **argv) {
    assert(chdir(argv[1]) == 0);
    LocalMoveSource source;
    std::filesystem::create_directories("src/sub");
    std::ofstream("src/sub/file") << "sent";
    assert(!source.Capture("src"));
    std::ofstream("src/sub/late") << "new";
    assert(source.RemoveTransferred() == EBUSY);
    assert(!access("src/sub/late", F_OK) && !access("src/sub/file", F_OK));
    assert(!source.Capture("src/sub/file"));
    std::ofstream("other") << "same";
    assert(!rename("other", "src/sub/file"));
    assert(source.RemoveTransferred() == EBUSY && !access("src/sub/file", F_OK));
    assert(!source.Capture("src"));
    std::ofstream("src/sub/file") << "edited after upload";
    assert(source.RemoveTransferred() == EBUSY && !access("src/sub/file", F_OK));
    assert(!symlink("file", "src/sub/link"));
    assert(source.Capture("src") == ENOTSUP);
    assert(!unlink("src/sub/link"));
    assert(!source.Capture("src") && !source.RemoveTransferred());
    assert(access("src", F_OK) != 0 && errno == ENOENT);
}
''')
