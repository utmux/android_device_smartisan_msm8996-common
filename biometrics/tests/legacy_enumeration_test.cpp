// SPDX-License-Identifier: Apache-2.0
#include "../LegacyEnumeration.h"
#include <array>
#include <cassert>
#include <vector>

struct Finger { uint32_t fid, gid; };
int main() {
    using E=std::array<uint32_t,3>;
    std::vector<E> events;
    const auto emit=[&](uint32_t a,uint32_t b,uint32_t c) { events.push_back({a,b,c}); return true; };
    Finger list[2]={{23,10},{44,10}};
    assert(smartisan::emitEnumeration(0,list,0,2,true,0,emit)==0);
    assert((events==std::vector<E>{{0,0,0}}));
    events.clear();
    assert(smartisan::emitEnumeration(0,list,0,2,true,10,emit)==0);
    assert((events==std::vector<E>{{0,10,0}})); events.clear();
    assert(smartisan::emitEnumeration(0,list,2,2,true,10,emit)==0);
    assert((events==std::vector<E>{{23,10,1},{44,10,0}})); events.clear();
    assert(smartisan::emitEnumeration(-EBUSY,list,0,2,true,10,emit)==-EBUSY);
    assert(smartisan::emitEnumeration(0,list,0,2,false,0,emit)==-EINVAL);
    assert(smartisan::emitEnumeration(0,list,3,2,true,10,emit)==-EINVAL);
    list[1].gid=11;
    assert(smartisan::emitEnumeration(0,list,2,2,true,10,emit)==-EINVAL);
    list[1]={0,10};
    assert(smartisan::emitEnumeration(0,list,2,2,true,10,emit)==-EINVAL);
    assert(events.empty());
    const auto dead=[](uint32_t,uint32_t,uint32_t){return false;};
    assert(smartisan::emitEnumeration(0,list,0,2,true,0,dead)==-EIO);
}
