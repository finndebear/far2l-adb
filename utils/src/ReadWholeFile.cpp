#include <fcntl.h>
#include <unistd.h>
#include <algorithm>
#include <cerrno>
#include "utils.h"
#include "ScopeHelpers.h"

bool ReadWholeFile(const char *path, std::string &result, size_t limit)
{
	FDScope fd(path, O_RDONLY);
	if (!fd.Valid())
		return false;

	char buf[0x1000];
	while (result.size() < limit) {
		const ssize_t r = read(fd, buf, std::min(sizeof(buf), limit - result.size()));
		if (r < 0 && errno == EINTR) continue;
		if (r <= 0) return r == 0;
		result.append(buf, static_cast<size_t>(r));
	}
	return true;
}
