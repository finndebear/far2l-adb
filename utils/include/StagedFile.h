#pragma once

#include <string>
#include <string_view>
#include <sys/types.h>
#include <sys/stat.h>

// An empty approval authorizes creation only. Capture identity before asking
// the user, not when a queued transfer eventually starts.
struct ApprovedDestination
{
	dev_t device{};
	ino_t inode{};
	bool exists = false;
	bool watch_version = false;
	timespec changed{}, modified{};
	off_t size{};
	mode_t mode{};
	mode_t permissions = 0600;

	ApprovedDestination() = default;
	explicit ApprovedDestination(const struct stat &s) : device(s.st_dev), inode(s.st_ino), exists(true) {}
	static ApprovedDestination Version(const struct stat &s, bool preserve_permissions = false);
	// For legacy writers that follow links to regular files. Resolves an
	// existing link in path and records the writable target for publication.
	bool CaptureRegularFile(std::string &path, struct stat &target);
	bool Matches(const std::string &path) const;
	bool MatchesAfterRename(const std::string &path) const;
};

// Stage a complete local result on the same filesystem as its destination.
class StagedFile
{
	std::string _directory;
	std::string _path;
	std::string _destination;
	ApprovedDestination _approved;
	bool _keep_backup = false;

	bool CommitVersion(bool remove);

public:
	explicit StagedFile(const std::string &destination, ApprovedDestination approved = {});
	~StagedFile();
	StagedFile(const StagedFile &) = delete;
	StagedFile &operator=(const StagedFile &) = delete;

	explicit operator bool() const { return !_path.empty(); }
	const std::string &Path() const { return _path; }
	const std::string &Directory() const { return _directory; }
	bool Publish();
	bool RemoveApproved();
};

bool IsLocalFileName(std::string_view name);
bool WriteFileAtomically(const std::string &path, std::string_view content, bool replace);
bool WriteFileAtomically(const std::string &path, std::string_view content, ApprovedDestination approved);
