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
		std::string name;
		size_t parent;
		dev_t dev;
		ino_t ino;
		mode_t mode;
		off_t size;
		timespec modified, changed;

		bool Unchanged(const std::string &path, bool removing) const
		{
			struct stat now{};
			if (lstat(path.c_str(), &now) != 0 || now.st_dev != dev ||
					now.st_ino != ino || now.st_mode != mode) return false;
			if (removing && S_ISDIR(mode)) return true;
			return now.st_size == size && now.st_mtim.tv_sec == modified.tv_sec
				&& now.st_mtim.tv_nsec == modified.tv_nsec && now.st_ctim.tv_sec == changed.tv_sec
				&& now.st_ctim.tv_nsec == changed.tv_nsec;
		}
	};
	std::vector<Entry> _entries;

	int Add(const std::filesystem::path &path, size_t parent)
	{
		struct stat st{};
		if (lstat(path.c_str(), &st) != 0) return errno;
		if (!S_ISREG(st.st_mode) && !S_ISDIR(st.st_mode)) return ENOTSUP;
		// Unlinking one hard link would invalidate the other link's ctime.
		if (S_ISREG(st.st_mode) && st.st_nlink > 1) return ENOTSUP;
		_entries.push_back({parent == SIZE_MAX ? path.native() : path.filename().native(),
				parent, st.st_dev, st.st_ino, st.st_mode, st.st_size, st.st_mtim, st.st_ctim});
		return 0;
	}

	std::string Path(size_t i) const
	{
		std::vector<size_t> parts;
		while (_entries[i].parent != SIZE_MAX) {
			parts.push_back(i);
			i = _entries[i].parent;
		}
		std::filesystem::path path(_entries[i].name);
		for (auto p = parts.rbegin(); p != parts.rend(); ++p) path /= _entries[*p].name;
		return path.native();
	}

public:
	int Capture(const std::string &path)
	{
		_entries.clear();
		if (int error = Add(path, SIZE_MAX)) return error;
		// Store siblings consecutively so membership needs only one directory of names.
		for (size_t i = 0; i < _entries.size(); ++i) {
			if (!S_ISDIR(_entries[i].mode)) continue;
			std::error_code ec;
			std::filesystem::directory_iterator it(Path(i), ec), end;
			for (; !ec && it != end; it.increment(ec))
				if (int error = Add(it->path(), i)) return error;
			if (ec) return ec.value();
		}
		return 0;
	}

	int RemoveTransferred() const
	{
		size_t child = 1;
		for (size_t i = 0; i < _entries.size(); ++i) {
			auto path = Path(i);
			if (!_entries[i].Unchanged(path, false)) return EBUSY;
			if (!S_ISDIR(_entries[i].mode)) continue;
			std::unordered_set<std::string_view> expected;
			while (child < _entries.size() && _entries[child].parent == i)
				expected.emplace(_entries[child++].name);
			std::error_code ec;
			std::filesystem::directory_iterator it(path, ec), end;
			for (; !ec && it != end; it.increment(ec))
				if (!expected.erase(it->path().filename().native())) return EBUSY;
			if (ec) return ec.value();
			if (!expected.empty()) return EBUSY;
		}
		for (size_t i = _entries.size(); i-- > 0;) {
			const auto path = Path(i);
			if (!_entries[i].Unchanged(path, true)) return EBUSY;
			if ((S_ISDIR(_entries[i].mode) ? rmdir(path.c_str()) : unlink(path.c_str())) != 0)
				return errno;
		}
		return 0;
	}
};
