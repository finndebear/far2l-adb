#pragma once

#include <cerrno>
#include <filesystem>
#include <string>
#include <vector>
#include <sys/stat.h>
#include <unistd.h>
#include "utils.h"

// A successful recursive upload covers only a stable tree. Never enumerate
// new entries for deletion after the device reports completion.
class LocalMoveSource
{
	struct Entry {
		std::string path;
		struct stat before;

		bool Unchanged(bool removing) const
		{
			struct stat now{};
			if (lstat(path.c_str(), &now) != 0) return false;
			if (now.st_dev != before.st_dev || now.st_ino != before.st_ino
					|| now.st_mode != before.st_mode) return false;
			// Removing our own children changes directory timestamps.
			if (removing && S_ISDIR(now.st_mode)) return true;
			return now.st_size == before.st_size
				&& now.st_mtim.tv_sec == before.st_mtim.tv_sec && now.st_mtim.tv_nsec == before.st_mtim.tv_nsec
				&& now.st_ctim.tv_sec == before.st_ctim.tv_sec && now.st_ctim.tv_nsec == before.st_ctim.tv_nsec;
		}
	};
	std::vector<Entry> _entries;

	int Add(const std::string &path)
	{
		struct stat st{};
		if (lstat(path.c_str(), &st) != 0) return errno;
		if (!S_ISREG(st.st_mode) && !S_ISDIR(st.st_mode)) return ENOTSUP;
		_entries.push_back({path, st});
		return 0;
	}

public:
	int Capture(const std::string &path)
	{
		_entries.clear();
		if (int error = Add(path)) return error;
		if (!S_ISDIR(_entries.front().before.st_mode)) return 0;
		std::error_code ec;
		std::filesystem::recursive_directory_iterator it(path, ec), end;
		for (; !ec && it != end; it.increment(ec)) {
			if (int error = Add(it->path().native())) return error;
		}
		return ec.value();
	}

	int RemoveTransferred() const
	{
		// Check the complete set first, then check each entry again at removal.
		for (const auto &entry : _entries)
			if (!entry.Unchanged(false)) return EBUSY;
		for (auto it = _entries.rbegin(); it != _entries.rend(); ++it) {
			if (!it->Unchanged(true)) return EBUSY;
			const auto name = it->path.c_str();
			if ((S_ISDIR(it->before.st_mode) ? rmdir(name) : unlink(name)) != 0) return errno;
		}
		return 0;
	}
};
