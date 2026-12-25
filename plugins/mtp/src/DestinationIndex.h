#pragma once
#include "Types.h"
#include <cctype>
#include <unordered_map>
#include <unordered_set>
#include <vector>

// The device listing owns all entries. Buckets contain only positions, so
// lookups never depend on the lifetime of a temporary ListChildren result.
class DestinationIndex {
    std::vector<proto::ObjectEntry> entries;
    std::unordered_map<std::string, std::vector<size_t>> names;
    std::unordered_set<std::string> reserved;
    bool fold;

    std::string Key(std::string name) const {
        if (fold) for (char& ch : name) ch = static_cast<char>(std::tolower(static_cast<unsigned char>(ch)));
        return name;
    }

public:
    DestinationIndex(std::vector<proto::ObjectEntry>&& children, bool insensitive)
        : entries(std::move(children)), fold(insensitive) {
        names.reserve(entries.size());
        for (size_t i = 0; i < entries.size(); ++i)
            names[Key(entries[i].name)].push_back(i);
    }

    const auto& Entries() const { return entries; }
    const proto::ObjectEntry* Find(const std::string& name) const {
        auto it = names.find(Key(name));
        if (it == names.end()) return nullptr;
        const proto::ObjectEntry* best = nullptr;
        for (auto i : it->second) {
            const auto& item = entries[i];
            if (item.name == name) return &item;
            if (!best || item.name < best->name) best = &item;
        }
        return best;
    }

    void Invalidate(const std::string& name) { names.erase(Key(name)); }
    bool Reserve(const std::string& name) { return reserved.insert(Key(name)).second; }

    std::string FindFreeName(const std::string& base) {
        const auto dot = base.rfind('.');
        const auto split = dot == 0 || dot == base.npos ? base.size() : dot;
        const auto stem = base.substr(0, split), ext = base.substr(split);
        for (int n = 2; n < 1000; ++n) {
            const auto candidate = stem + "(" + std::to_string(n) + ")" + ext;
            if (!Find(candidate) && Reserve(candidate)) return candidate;
        }
        return {};
    }
};
