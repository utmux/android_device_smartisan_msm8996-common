// SPDX-License-Identifier: Apache-2.0
#pragma once

#include <cerrno>
#include <cstdint>
#include <dirent.h>
#include <fcntl.h>
#include <string>
#include <sys/stat.h>
#include <unistd.h>

namespace smartisan {
enum class DirectoryState { Missing, Empty, NonEmpty, Invalid };
enum class StorageChoice { Reject, Legacy, Vendor };

struct StoragePaths {
    std::string legacy;
    std::string vendor;
};

inline StoragePaths storagePaths(uint32_t gid) {
    const std::string id = std::to_string(gid);
    return {"/data/system/users/" + id + "/fpdata",
            "/data/vendor_de/" + id + "/fpdata"};
}

inline bool usable(DirectoryState s) {
    return s == DirectoryState::Empty || s == DirectoryState::NonEmpty;
}

// All components are traversed without following symlinks. Intermediate
// O_PATH descriptors need only directory traversal permissions.
inline int openStorageDirectory(const std::string& path) {
    if (path.empty() || path.front() != '/' || path.back() == '/') {
        errno = EINVAL;
        return -1;
    }
    int fd = open("/", O_PATH | O_DIRECTORY | O_CLOEXEC);
    if (fd < 0) return -1;
    size_t start = 1;
    while (start < path.size()) {
        const size_t slash = path.find('/', start);
        const bool last = slash == std::string::npos;
        const std::string part = path.substr(start, last ? slash : slash - start);
        if (part.empty() || part == "." || part == ".." ||
                part.find('\0') != std::string::npos) {
            close(fd);
            errno = EINVAL;
            return -1;
        }
        const int next = openat(fd, part.c_str(),
                (last ? O_RDONLY : O_PATH) | O_DIRECTORY | O_NOFOLLOW | O_CLOEXEC);
        const int saved = errno;
        close(fd);
        if (next < 0) {
            errno = saved;
            return -1;
        }
        fd = next;
        if (last) return fd;
        start = slash + 1;
    }
    close(fd);
    errno = EINVAL;
    return -1;
}

inline DirectoryState inspectStorageDirectory(const std::string& path,
        uid_t expectedUid, gid_t expectedGid) {
    const int fd = openStorageDirectory(path);
    if (fd < 0) return errno == ENOENT ? DirectoryState::Missing : DirectoryState::Invalid;
    struct stat st {};
    if (fstat(fd, &st) || !S_ISDIR(st.st_mode) || st.st_uid != expectedUid ||
            st.st_gid != expectedGid || (st.st_mode & 07777) != 0700 ||
            faccessat(fd, ".", R_OK | W_OK | X_OK, 0)) {
        close(fd);
        return DirectoryState::Invalid;
    }
    DIR* dir = fdopendir(fd);
    if (!dir) {
        close(fd);
        return DirectoryState::Invalid;
    }
    DirectoryState result = DirectoryState::Empty;
    errno = 0;
    while (const dirent* entry = readdir(dir)) {
        const std::string name(entry->d_name);
        if (name != "." && name != "..") {
            result = DirectoryState::NonEmpty;
            break;
        }
        errno = 0;
    }
    if (result == DirectoryState::Empty && errno) result = DirectoryState::Invalid;
    if (closedir(dir)) result = DirectoryState::Invalid;
    return result;
}

// Android Q vold prepares and labels vendor_de/<user>/fpdata, even on
// legacy launch-SDK devices. Never move/delete old files or switch away
// from an existing legacy template DB. Conflicting or unreadable stores
// are rejected rather than letting the framework enumerate the wrong user.
inline StorageChoice chooseStorage(const StoragePaths& paths,
        const std::string& requested, DirectoryState legacy, DirectoryState vendor) {
    if (requested != paths.legacy && requested != paths.vendor)
        return StorageChoice::Reject;
    if (legacy == DirectoryState::Invalid || vendor == DirectoryState::Invalid)
        return StorageChoice::Reject;
    if (legacy == DirectoryState::NonEmpty) {
        if (requested == paths.legacy &&
                (vendor == DirectoryState::Empty || vendor == DirectoryState::Missing))
            return StorageChoice::Legacy;
        return StorageChoice::Reject;
    }
    if (requested == paths.legacy && legacy != DirectoryState::Empty)
        return StorageChoice::Reject;
    return usable(vendor) ? StorageChoice::Vendor : StorageChoice::Reject;
}
}  // namespace smartisan
