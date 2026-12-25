#pragma once

#include <cerrno>
#include <filesystem>
#include <string>
#include <string_view>
#include <unordered_set>
#include <vector>
#include <sys/stat.h>
#include <unistd.h>
#include "utils.h"

// A successful recursive upload covers only a stable tree. A fresh listing
// can veto cleanup, but only captured paths are candidates for removal.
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

	int CheckChildren() const
	{
		// Directory size and timestamps can stay unchanged when an entry is
		// added. Check membership before removing even the first sent file.
		std::unordered_set<std::string_view> expected;
		expected.reserve(_entries.size() - 1);
		for (size_t i = 1; i < _entries.size(); ++i)
			expected.emplace(_entries[i].path);

		for (const auto &entry : _entries) {
			if (!S_ISDIR(entry.before.st_mode)) continue;
			std::error_code ec;
			std::filesystem::directory_iterator it(entry.path, ec), end;
			for (; !ec && it != end; it.increment(ec)) {
				if (!expected.erase(it->path().native())) return EBUSY;
			}
			if (ec) return ec.value();
		}
		return expected.empty() ? 0 : EBUSY;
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
		if (!_entries.empty() && S_ISDIR(_entries.front().before.st_mode)) {
			if (int error = CheckChildren()) return error;
		}
		for (auto it = _entries.rbegin(); it != _entries.rend(); ++it) {
			if (!it->Unchanged(true)) return EBUSY;
			const auto name = it->path.c_str();
			if ((S_ISDIR(it->before.st_mode) ? rmdir(name) : unlink(name)) != 0) return errno;
		}
		return 0;
	}
};
