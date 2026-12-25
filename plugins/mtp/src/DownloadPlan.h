#pragma once
#include "Types.h"
#include <algorithm>
#include <map>
#include <vector>
#include <StagedFile.h>

// Keep the same snapshot for progress accounting and the actual downloads.
// A move must still compare a fresh listing before recursive deletion.
struct DownloadPlan {
    std::map<uint32_t, std::vector<proto::ObjectEntry>> directories;
    uint64_t bytes = 0, files = 0;

    template<class Backend>
    proto::Status Scan(Backend& backend, uint32_t storage, uint32_t handle,
                       proto::CancellationToken token, unsigned depth = 0) {
        if (token.IsCancelled())
            return proto::Status::Failure(proto::ErrorCode::Cancelled, "Cancelled by user");
        if (depth > 128 || directories.count(handle))
            return proto::Status::Failure(proto::ErrorCode::InvalidArgument, "Invalid directory depth or cycle");
        auto result = backend.ListChildren(storage, handle);
        if (!result.ok) return proto::Status::Failure(result.code, result.message, result.retryable);
        auto& children = directories.emplace(handle, std::move(result.value)).first->second;
        for (const auto& child : children) {
            if (token.IsCancelled())
                return proto::Status::Failure(proto::ErrorCode::Cancelled, "Cancelled by user");
            if (!IsLocalFileName(child.name))
                return proto::Status::Failure(proto::ErrorCode::InvalidArgument, "Invalid file name on device");
            if (child.is_dir) {
                auto status = Scan(backend, child.storage_id, child.handle, token, depth+1);
                if (!status.ok) return status;
            } else {
                bytes += child.size;
                ++files;
            }
        }
        return proto::OkStatus();
    }

    static bool Same(const proto::ObjectEntry& a, const proto::ObjectEntry& b) {
        return a.handle == b.handle && a.storage_id == b.storage_id && a.parent == b.parent &&
               a.name == b.name && a.is_dir == b.is_dir && a.size == b.size &&
               a.mtime_epoch == b.mtime_epoch && a.ctime_epoch == b.ctime_epoch;
    }

    template<class Backend>
    bool Unchanged(Backend& backend, const proto::ObjectEntry& root, proto::CancellationToken token) const {
        for (const auto& dir : directories) {
            if (token.IsCancelled()) return false;
            auto current = backend.ListChildren(root.storage_id, dir.first);
            if (!current.ok || current.value.size() != dir.second.size()) return false;
            std::map<uint32_t, const proto::ObjectEntry*> expected;
            for (const auto& item : dir.second) expected.emplace(item.handle, &item);
            for (const auto& item : current.value) {
                const auto it = expected.find(item.handle);
                if (it == expected.end() || !Same(*it->second, item)) return false;
                expected.erase(it);
            }
        }
        auto current = backend.Stat(root.handle);
        return !token.IsCancelled() && current.ok && Same(current.value, root);
    }
};
