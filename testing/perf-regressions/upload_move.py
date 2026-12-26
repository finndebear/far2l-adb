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
    assert(!link("src/sub/file","src/second"));
    assert(source.Capture("src") == ENOTSUP);
    assert(!access("src/sub/file", F_OK) && !access("src/second", F_OK));
    assert(!unlink("src/second"));
    // An unselected hard link outside the tree also changes the link count.
    assert(!link("src/sub/file","outside"));
    assert(source.Capture("src/sub/file")==ENOTSUP && source.Capture("src")==ENOTSUP);
    struct stat original{},alias{};
    assert(!stat("src/sub/file",&original) && !stat("outside",&alias));
    assert(original.st_ino==alias.st_ino && original.st_nlink==2);
    assert(!unlink("outside"));
    assert(!source.Capture("src") && !source.RemoveTransferred());
    assert(access("src", F_OK) != 0 && errno == ENOENT);
}
''')

# Model an unchanged parent stat, e.g. two writes in the same filesystem tick.
check('New children stop a move even when directory metadata is unchanged', r'''
#include <cassert>
#include <filesystem>
#include <fstream>
#include <sys/stat.h>
#include <unistd.h>
#include <utils.h>
static struct stat original{};
static bool hide_change = false;
static int model_stat(const char *path, struct stat *info) {
    int result = ::lstat(path, info);
    if (!result && S_ISDIR(info->st_mode)) {
        if (hide_change) {
            info->st_size = original.st_size;
            info->st_mtim = original.st_mtim;
            info->st_ctim = original.st_ctim;
        } else original = *info;
    }
    return result;
}
#define lstat model_stat
#include "LocalMoveSource.h"
#undef lstat
int main(int, char **argv) {
    assert(!chdir(argv[1]));
    assert(!mkdir("src", 0700));
    std::ofstream("src/sent") << "sent";
    LocalMoveSource source;
    assert(!source.Capture("src"));
    hide_change = true;
    std::ofstream("src/late") << "late";
    assert(source.RemoveTransferred() == EBUSY);
    assert(!access("src/late", F_OK) && !access("src/sent", F_OK));
    hide_change = false;
    assert(!source.Capture("src") && !source.RemoveTransferred());
}
''')
