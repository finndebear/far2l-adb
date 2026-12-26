#include "PathParts.h"
#include "utils.h"

void PathParts::Traverse(const std::string &path)
{
	size_t keep = size();
	StrExplode(*this, path, "/");
	for (size_t i = keep; i < size(); ++i) {
		auto &part = operator[](i);
		if (part == ".") continue;
		if (part == "..") {
			if (keep) --keep;
			else fprintf(stderr, "%s: impossible <..> in '%s'\n", __FUNCTION__, path.c_str());
		} else {
			if (keep != i) operator[](keep) = std::move(part);
			++keep;
		}
	}
	resize(keep);
}

bool PathParts::Starts(PathParts &root) const
{
	if (size() < root.size()) {
		return false;
	}

	for (size_t i = 0; i != root.size(); ++i) {
		if (operator[](i) != root[i]) {
			return false;
		}
	}

	return true;
}

std::string PathParts::Join() const
{
	std::string out;
	for (const auto &p : *this) {
		if (!out.empty()) {
			out+= '/';
		}
		out+= p;
	}
	return out;
}
