#pragma once
#include "Types.h"
#include <UtfConvert.hpp>
#include <locale>
#include <algorithm>
#include <unordered_map>
#include <unordered_set>
#include <vector>

inline std::string FoldMtpName(std::string name) {
    if (std::all_of(name.begin(), name.end(), [](unsigned char ch) { return ch < 128; })) {
        for (auto& ch : name) if (ch >= 'A' && ch <= 'Z') ch += 'a' - 'A';
        return name;
    }
    static const std::locale locale = [] {
        for (auto id : {"C.UTF-8", "en_US.UTF-8", ""}) {
            try { return std::locale(id); } catch (const std::runtime_error&) {}
        }
        return std::locale::classic();
    }();
    std::wstring wide;
    size_t n = name.size();
    if (UtfConvertStd(name.data(), n, wide, true)) return name;
    std::use_facet<std::ctype<wchar_t>>(locale).tolower(wide.data(), wide.data() + wide.size());
    std::string result;
    n = wide.size();
    return UtfConvertStd(wide.data(), n, result, true) ? name : result;
}

// The device listing owns all entries. Buckets contain only positions, so
// lookups never depend on the lifetime of a temporary ListChildren result.
class DestinationIndex {
    std::vector<proto::ObjectEntry> entries;
    std::unordered_map<std::string, std::vector<size_t>> names;
    std::unordered_set<std::string> reserved;
    std::unordered_map<std::string, int> suffix;
    bool fold;

    std::string Key(std::string name) const {
        return fold ? FoldMtpName(std::move(name)) : std::move(name);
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

    void Invalidate(const std::string& name) { names.erase(Key(name)); suffix.clear(); }
    bool Reserve(const std::string& name) { return reserved.insert(Key(name)).second; }

    std::string FindFreeName(const std::string& base) {
        const auto dot = base.rfind('.');
        const auto split = dot == 0 || dot == base.npos ? base.size() : dot;
        const auto stem = base.substr(0, split), ext = base.substr(split);
        auto& next = suffix.try_emplace(Key(base), 2).first->second;
        while (next < 1000) {
            const int n = next++;
            const auto candidate = stem + "(" + std::to_string(n) + ")" + ext;
            if (!Find(candidate) && Reserve(candidate)) return candidate;
        }
        return {};
    }
};
