#pragma once
#include <cstdarg>
#include <cstdio>
#include <ctime>
#include <mutex>

class PluginDebugLog
{
	std::mutex mutex;
	FILE *file = nullptr;
	bool disabled = false;

public:
	~PluginDebugLog() { if (file) fclose(file); }

	void Write(const char *path, const char *format, va_list args)
	{
		std::lock_guard<std::mutex> lock(mutex);
		if (disabled) return;
		if (!file) file = fopen(path, "a");
		if (!file) {
			disabled = true;
			return;
		}
		time_t now = time(nullptr);
		struct tm local{};
		char timestamp[64] = "??:??:??";
		if (localtime_r(&now, &local)) strftime(timestamp, sizeof(timestamp), "%H:%M:%S", &local);
		if (fprintf(file, "[%s] ", timestamp) < 0 || vfprintf(file, format, args) < 0 || fflush(file) != 0) {
			fclose(file);
			file = nullptr;
			disabled = true;
		}
	}
};
