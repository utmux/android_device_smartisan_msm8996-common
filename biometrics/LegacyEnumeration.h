// SPDX-License-Identifier: Apache-2.0
#pragma once
#include <errno.h>
#include <stdint.h>

namespace smartisan {
// The legacy API is synchronous; only success with exactly zero items means
// an empty database. Never synthesize an empty result from an error.
template <class Finger, class Emit>
int emitEnumeration(int status, const Finger* items, uint32_t count, uint32_t capacity,
                    bool validGroup, uint32_t gid, const Emit& emit) {
    if (status != 0) return status;
    if (!validGroup || count > capacity) return -EINVAL;
    for (uint32_t i = 0; i < count; ++i) {
        if (!items[i].fid || items[i].gid != gid) return -EINVAL;
    }
    if (count == 0) return emit(0, gid, 0) ? 0 : -EIO;
    for (uint32_t i = 0; i < count; ++i) {
        if (!emit(items[i].fid, items[i].gid, count - i - 1)) return -EIO;
    }
    return 0;
}
}  // namespace smartisan
