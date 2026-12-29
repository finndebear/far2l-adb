#include "StagedFile.h"

#include <cerrno>
#include <cstdio>
#include <cstdlib>
#include <filesystem>
#include <memory>
#include <fcntl.h>
#include <sys/stat.h>
#include <unistd.h>
#if defined(__linux__)
#include <sys/syscall.h>
#endif

static int RenameWithFlags(const char *from, const char *to, bool swap)
{
#ifdef __APPLE__
	return renamex_np(from, to, swap ? RENAME_SWAP : RENAME_EXCL);
#elif defined(__linux__) && defined(SYS_renameat2)
	return syscall(SYS_renameat2, AT_FDCWD, from, AT_FDCWD, to, swap ? 2 : 1);
#else
	errno = ENOTSUP;
	return -1;
#endif
}

bool IsLocalFileName(std::string_view name)
{
	return !name.empty() && name != "." && name != ".."
		&& name.find('/') == name.npos && name.find('\0') == name.npos;
}

ApprovedDestination ApprovedDestination::Version(const struct stat &s, bool preserve_permissions)
{
	ApprovedDestination result(s);
	result.watch_version = true;
	result.size = s.st_size;
	result.mode = s.st_mode;
#ifdef __APPLE__
	result.changed = s.st_ctimespec;
	result.modified = s.st_mtimespec;
#else
	result.changed = s.st_ctim;
	result.modified = s.st_mtim;
#endif
	if (preserve_permissions && S_ISREG(s.st_mode)) result.permissions = s.st_mode & 0777;
	return result;
}

bool ApprovedDestination::CaptureRegularFile(std::string &path, struct stat &target)
{
	*this = {};
	if (lstat(path.c_str(), &target) != 0)
		return errno == ENOENT;
	if (S_ISLNK(target.st_mode)) {
		std::unique_ptr<char, decltype(&free)> resolved(realpath(path.c_str(), nullptr), &free);
		if (!resolved)
			return false;
		path.assign(resolved.get());
		if (lstat(path.c_str(), &target) != 0)
			return false;
	}
	if (!S_ISREG(target.st_mode)) {
		errno = EINVAL;
		return false;
	}
	if (access(path.c_str(), W_OK) != 0)
		return false;
	*this = Version(target, true);
	return true;
}

bool ApprovedDestination::Matches(const std::string &path) const
{
	struct stat current{};
	if (lstat(path.c_str(), &current) != 0) return !exists && errno == ENOENT;
	if (exists && current.st_dev == device && current.st_ino == inode) {
		if (!watch_version) return true;
		const auto stamp = Version(current).changed;
		if (stamp.tv_sec == changed.tv_sec && stamp.tv_nsec == changed.tv_nsec) return true;
		errno = ESTALE;
		return false;
	}
	errno = EEXIST;
	return false;
}

// Moving an entry can update ctime. Check the identity and the remaining
// version fields on the entry we actually captured, before disposing of it.
bool ApprovedDestination::MatchesAfterRename(const std::string &path) const
{
	struct stat st{};
	if (lstat(path.c_str(), &st) != 0) return false;
	const auto stamp = Version(st).modified;
	return watch_version && st.st_dev == device && st.st_ino == inode
		&& st.st_size == size && st.st_mode == mode
		&& stamp.tv_sec == modified.tv_sec && stamp.tv_nsec == modified.tv_nsec;
}

StagedFile::StagedFile(const std::string &destination, ApprovedDestination approved)
	: _destination(destination), _approved(approved)
{
	if (!_approved.Matches(destination)) return;
	const auto slash = destination.find_last_of('/');
	_directory = (slash == std::string::npos ? "" : destination.substr(0, slash + 1))
		+ ".far2l-stage-XXXXXX";
	_path = _directory + "/item";
	if (mkdtemp(_directory.data())) {
		_path.replace(0, _directory.size(), _directory);
	} else {
		_directory.clear();
		_path.clear();
	}
}

StagedFile::~StagedFile()
{
	if (!_directory.empty() && !_keep_backup) {
		const int error = errno;
		std::error_code ec;
		try { std::filesystem::remove_all(_directory, ec); }
		catch (const std::bad_alloc &) {}
		errno = error;
	}
}

static bool UnsupportedRenameFlags()
{
	return errno == ENOSYS || errno == ENOTSUP || errno == EINVAL;
}

static bool InstallExclusive(const std::string &from, const std::string &to)
{
	if (RenameWithFlags(from.c_str(), to.c_str(), false) == 0) return true;
	// A successful link leaves a second name inside the private staging directory.
	return UnsupportedRenameFlags() && link(from.c_str(), to.c_str()) == 0;
}

bool StagedFile::RemoveApproved()
{
	if (!_approved.watch_version || _path.empty()) {
		errno = EINVAL;
		return false;
	}
	return CommitVersion(true);
}

bool StagedFile::CommitVersion(bool remove)
{
	const std::string backup = _directory + "/previous";
	const std::string candidate = _directory + "/candidate";
	struct stat staged{};
	if (!remove && lstat(_path.c_str(), &staged) != 0) return false;
	if (!_approved.Matches(_destination)) return false;

	// Prefer a single atomic exchange for saves. For deletion (or when
	// exchange is unavailable), claim the directory entry before checking it.
	const bool swapped = !remove && RenameWithFlags(_path.c_str(), _destination.c_str(), true) == 0;
	if (!swapped) {
		if (!remove && !UnsupportedRenameFlags()) return false;
		if (rename(_destination.c_str(), backup.c_str()) != 0) return false;
	}
	const auto &previous = swapped ? _path : backup;
	int error = ESTALE;
	if (_approved.MatchesAfterRename(previous)) {
		if (swapped) return true;
		if (remove) {
			if (ApprovedDestination{}.Matches(_destination) && unlink(previous.c_str()) == 0) return true;
		} else if (InstallExclusive(_path, _destination)) {
			return true;
		}
		error = errno;
	} else if (swapped) {
		// Recover our staged file without replacing a third writer. If
		// another version arrived, preserve it as well as the first one.
		if (rename(_destination.c_str(), candidate.c_str()) == 0
				&& !ApprovedDestination::Version(staged).MatchesAfterRename(candidate)) {
			InstallExclusive(candidate, _destination);
			_keep_backup = true;
		}
	}
	if (!InstallExclusive(previous, _destination)) _keep_backup = true;
	if (_keep_backup) fprintf(stderr, "far2l: conflict, recover files from '%s'\n", _directory.c_str());
	errno = error;
	return false;
}

bool StagedFile::Publish()
{
	if (_path.empty()) {
		errno = EINVAL;
		return false;
	}
	const char* destination = _destination.c_str();
	if (!_approved.exists) {
		if (RenameWithFlags(_path.c_str(), destination, false) == 0) return true;
		if (!UnsupportedRenameFlags()) return false;
		struct stat staged{};
		if (lstat(_path.c_str(), &staged) != 0) return false;
		// A link does not clobber a concurrent destination. For directories, reserve
		// an empty destination first, then replace our own reservation.
		if (!S_ISDIR(staged.st_mode)) return link(_path.c_str(), destination) == 0;
		if (mkdir(destination, 0700) != 0) return false;
		if (rename(_path.c_str(), destination) == 0) return true;
		const int error = errno;
		rmdir(destination);
		errno = error;
		return false;
	}

	if (_approved.watch_version) return CommitVersion(false);
	if (!_approved.Matches(_destination)) return false;
	if (rename(_path.c_str(), destination) == 0) return true;
	if (errno != ENOTEMPTY && errno != EEXIST && errno != EISDIR && errno != ENOTDIR) return false;

	// Nonempty directories and changes of object type require a swap or backup.
	if (RenameWithFlags(_path.c_str(), destination, true) == 0) return true;
	if (!UnsupportedRenameFlags()) return false;
	const std::string backup = _directory + "/previous";
	if (rename(destination, backup.c_str()) != 0) return false;
	_approved = {};
	if (Publish()) return true;
	const int error = errno;
	// Never overwrite a new destination during rollback. Leave our backup intact.
	if (RenameWithFlags(backup.c_str(), destination, false) != 0) {
		struct stat current{};
		if (!UnsupportedRenameFlags() || lstat(destination, &current) == 0
				|| errno != ENOENT || rename(backup.c_str(), destination) != 0) {
			_keep_backup = true;
			fprintf(stderr, "far2l: previous destination retained at '%s'\n", backup.c_str());
		}
	}
	errno = error;
	return false;
}

bool WriteFileAtomically(const std::string &path, std::string_view content, bool replace)
{
	ApprovedDestination approved;
	if (replace) {
		struct stat current{};
		if (lstat(path.c_str(), &current) == 0) approved = ApprovedDestination(current);
		else if (errno != ENOENT) return false;
	}
	return WriteFileAtomically(path, content, approved);
}

bool WriteFileAtomically(const std::string &path, std::string_view content, ApprovedDestination approved)
{
	StagedFile stage(path, approved);
	if (stage.Path().empty()) return false;
	const int fd = open(stage.Path().c_str(), O_WRONLY | O_CREAT | O_EXCL | O_CLOEXEC, 0600);
	if (fd < 0) return false;
	int error = 0;
	while (!content.empty()) {
		const auto n = write(fd, content.data(), content.size());
		if (n > 0) content.remove_prefix(n);
		else if (n == 0 || errno != EINTR) {
			error = n == 0 ? EIO : errno;
			break;
		}
	}
	if (!error && approved.permissions != 0600 && fchmod(fd, approved.permissions) != 0) error = errno;
	if (!error && fsync(fd) != 0) error = errno;
	if (close(fd) != 0 && !error) error = errno;
	if (!error) return stage.Publish();
	errno = error;
	return false;
}
