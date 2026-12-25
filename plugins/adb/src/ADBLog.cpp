#include "ADBLog.h"
#include <time.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>
#include <dlfcn.h>
#include <mutex>
#include <string>

#if defined(DEBUG) || defined(_DEBUG)

// Log next to the plugin's own .so/.dylib; falls back to $TMPDIR if dladdr fails.
static const char *DebugLogPath() {
    static std::string path = []() {
        Dl_info info;
        if (dladdr((const void *)&DebugLogPath, &info) && info.dli_fname) {
            std::string p = info.dli_fname;
            auto slash = p.find_last_of('/');
            if (slash != std::string::npos) {
                return p.substr(0, slash) + "/adb_plugin.log";
            }
        }
        const char *base = getenv("TMPDIR");
        if (!base || !*base) base = "/tmp";
        std::string p = base;
        if (!p.empty() && p.back() == '/') p.pop_back();
        p += "/adb_plugin.log";
        return p;
    }();
    return path.c_str();
}

#include <PluginDebugLog.h>

void DebugLog(const char *format, ...)
{
    static PluginDebugLog log;
    va_list args;
    va_start(args, format);
    log.Write(DebugLogPath(), format, args);
    va_end(args);
}

#endif // defined(DEBUG) || defined(_DEBUG)
