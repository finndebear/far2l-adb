#include "MTPLog.h"
#include <time.h>
#include <stdlib.h>
#include <unistd.h>
#include <mutex>
#include <string>
#include <utils.h>
#include <WideMB.h>

// Plugin directory, set once by MTPLog_Init from SetStartupInfoW.
static std::string g_plugin_dir;

void MTPLog_Init(const wchar_t *module_path) {
    if (!module_path || !*module_path) return;
    g_plugin_dir = ExtractFilePath<char>(StrWide2MB(module_path));
}

const char *MTPLog_GetPluginDir() {
    return g_plugin_dir.c_str();
}

#if defined(DEBUG) || defined(_DEBUG)

static const char *DebugLogPath() {
    static std::string path = []() {
        if (!g_plugin_dir.empty())
            return g_plugin_dir + "/mtp.log";
        // Fallback before MTPLog_Init runs.
        const char *base = getenv("TMPDIR");
        if (!base || !*base) base = "/tmp";
        std::string p = base;
        if (!p.empty() && p.back() == '/') p.pop_back();
        return p + "/mtp.log";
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
