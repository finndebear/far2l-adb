"""B14 and B15: check both the in-memory order and a real INI round trip."""
from common import check

check('B14/B15 INI rename preserves sections, order and values', r'''
#include <cassert>
#include <fstream>
#include <unistd.h>
#include "utils/src/KeyFileHelper.cpp"
#include "utils/src/ScopeHelpers.cpp"
#include "utils/src/StrPrintf.cpp"
#include "utils/src/WideMB.cpp"
#include "utils/src/IntStrConv.cpp"
#include "utils/src/FcntlHelpers.cpp"
#include "utils/src/utils.cpp"
void Panic(const char*, ...) noexcept { std::abort(); }

using Names = std::vector<std::string>;

void verify(KeyFileHelper& ini, const Names& names, bool insensitive) {
    assert(ini.EnumSections() == names);
    assert(ini.SectionsCount() == names.size());
    for (size_t i = 0; i < names.size(); ++i)
        assert(ini.GetString(names[i], "key") == std::to_string(i));
    assert(ini.Save());
    // Reloading alone could hide duplicate headers merged by the parser.
    Names headers;
    std::ifstream input("test.ini");
    for (std::string line; std::getline(input, line); )
        if (!line.empty() && line.front() == '[')
            headers.push_back(line.substr(1, line.size() - 2));
    assert(headers == names);
    KeyFileReadHelper saved("test.ini", nullptr, insensitive);
    assert(saved.EnumSections() == names);
    for (size_t i = 0; i < names.size(); ++i)
        assert(saved.GetString(names[i], "key") == std::to_string(i));
}

void run(Names names, const char* from, const char* to, bool insensitive,
         bool recursive, const Names& expected) {
    KeyFileHelper ini("test.ini", false, insensitive);
    for (size_t i = 0; i < names.size(); ++i)
        ini.SetString(names[i], "key", std::to_string(i));
    assert(ini.Save());
    ini.RenameSection(from, to, recursive);
    verify(ini, expected, insensitive);
}

int main(int argc, char** argv) {
    assert(!chdir(argv[1]));
    KeyFileHelper tree("bulk.ini", false, true);
    for (int i=0; i<5000; ++i) {
        tree.SetString("Top", "k"+std::to_string(i), std::string(256, 'x'));
        tree.SetString("Top/"+std::to_string(i), "key", "value");
    }
    tree.SetString("Toplevel/1", "key", "sibling");
    assert(tree.Save() && tree.RemoveSectionsAt("top")==5000 && tree.Save());
    KeyFileHelper reread("bulk.ini", true, true);
    assert(reread.SectionsCount()==2 && reread.GetString("Top","k4999")==std::string(256,'x'));
    assert(reread.GetString("Toplevel/1", "key")=="sibling");
    // B14: a conflict at either level must reject the entire rename.
    run({"a", "b"}, "a", "b", false, false, {"a", "b"});
    run({"A", "A/sub", "B"}, "a", "b", true, true, {"A", "A/sub", "B"});
    run({"a", "a/sub", "b/sub"}, "a", "b", false, true, {"a", "a/sub", "b/sub"});
    run({"a", "a/sub", "c"}, "a", "b", false, true, {"b", "b/sub", "c"});
    run({"a/sub", "c"}, "a", "b", false, true, {"b/sub", "c"});
    // B15: changing spelling must preserve the entry and its position.
    run({"Test"}, "Test", "test", true, false, {"test"});
    run({"x", "Test", "Test/Sub", "y"}, "TEST", "test", true, true,
        {"x", "test", "test/Sub", "y"});
    run({"Test", "test"}, "Test", "test", false, false, {"Test", "test"});
}
''')
