#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Fix only mkdir-p's parent-directory existence probe in the pinned 64bit blob.
No permissions or real file operations are changed. Re-extract the input to roll back.
"""
import hashlib
import os
from pathlib import Path
import stat
import struct
import sys
import tempfile

ORIGINAL_SHA256 = "2d5280897fb2ba3a56c29501ee7d21216e3df11a000500dd20a32d0412375167"
PATCHED_SHA256 = "c9c65c089a62f77802f521685a420c6cfd6e98a1b0aa30812cd0ef342298b764"
CALL = 0x2e44
ORIGINAL_CALL = 0x9400001a  # BL 0x2eac shared opendir probe
HELPER = 0x3c54            # original RX PT_LOAD end, inside same mapped page
OPEN_PLT = 0x13b8
CLOSE_PLT = 0x12a8

def sha(x):
    return hashlib.sha256(x).hexdigest()

def bl(pc, target):
    delta = target - pc
    assert delta % 4 == 0 and -(1 << 27) <= delta < (1 << 27)
    return 0x94000000 | ((delta // 4) & 0x03ffffff)

def helper():
    # ARM64 Linux/Bionic flags: O_DIRECTORY 040000=0x4000,
    # O_CLOEXEC 02000000=0x80000, O_PATH 010000000=0x200000.
    # int exists(const char *path) {
    #     int fd = open(path, O_PATH | O_DIRECTORY | O_CLOEXEC, 0);
    #     if (fd < 0) return -1;
    #     close(fd); return 0;
    # }
    # Original helper ignores close result. fd==0 is a valid success.
    return struct.pack("<11I",
        0xa9bf7bfd,                   # stp x29,x30,[sp,#-16]!
        0x910003fd,                   # mov x29,sp
        0x52880001,                   # mov w1,#0x4000
        0x72a00501,                   # movk w1,#0x28,lsl#16
        0x2a1f03e2,                   # mov w2,wzr
        bl(HELPER+20, OPEN_PLT),     # bl open@plt
        0x37f80060,                   # tbnz w0,#31,helper+36
        bl(HELPER+28, CLOSE_PLT),    # bl close@plt
        0x2a1f03e0,                   # mov w0,wzr
        0xa8c17bfd,                   # ldp x29,x30,[sp],#16
        0xd65f03c0)                   # ret

def patch(original):
    if not __debug__: raise RuntimeError("run without python -O")
    if sha(original) != ORIGINAL_SHA256:
        raise ValueError("unknown libdrmfs input (not the pinned M1L AArch64 blob)")
    assert original[:6] == b"\x7fELF\x02\x01"
    assert struct.unpack_from("<HH", original, 16) == (3, 183)  # ET_DYN, EM_AARCH64
    phoff, = struct.unpack_from("<Q", original, 32)
    phentsize, phnum = struct.unpack_from("<HH", original, 54)
    assert (phoff, phentsize, phnum) == (64, 56, 8)
    ph = [struct.unpack_from("<II6Q", original, phoff+i*phentsize) for i in range(phnum)]
    assert ph[1] == (1, 5, 0, 0, 0, HELPER, HELPER, 0x1000)  # PT_LOAD RX
    assert ph[2][0:4] == (1, 6, 0x4bd8, 0x5bd8)
    assert ph[2][3] >= 0x5000
    assert struct.unpack_from("<I", original, CALL)[0] == ORIGINAL_CALL
    payload = helper(); end = HELPER + len(payload)
    assert HELPER % 4 == 0 and end <= 0x4000
    assert original[HELPER:0x4000] == bytes(0x4000-HELPER)
    # Extend the existing segment only within its already aligned RX page.
    # No new mapping and no change to section data, RW segment or dynamic tables.
    out = bytearray(original)
    sizeoff = phoff + phentsize + 32
    struct.pack_into("<QQ", out, sizeoff, end, end)
    struct.pack_into("<I", out, CALL, bl(CALL,HELPER))
    out[HELPER:end] = payload
    allowed = set(range(sizeoff,sizeoff+16)) | set(range(CALL,CALL+4)) | set(range(HELPER,end))
    assert all(i in allowed for i,(x,y) in enumerate(zip(original,out)) if x!=y)
    assert len(out)==len(original)
    assert out[0x214c:0x2150] == original[0x214c:0x2150]
    assert out[0x2bcc:0x2bd0] == original[0x2bcc:0x2bd0]
    assert out[0x2eac:0x2f4c] == original[0x2eac:0x2f4c]
    patched=bytes(out)
    assert sha(patched)==PATCHED_SHA256
    return patched

def main():
    if len(sys.argv)!=2:
        raise SystemExit("usage: patch-fpc-libdrmfs.py <extracted 64bit libdrmfs.so>")
    path=Path(sys.argv[1])
    if not path.is_file() or path.is_symlink():
        raise SystemExit("refuse non-regular or symlink input")
    original=path.read_bytes()
    if sha(original)==PATCHED_SHA256:
        print("FPC mkdir-p O_PATH patch already applied");return
    patched=patch(original)
    # Replace only caller's extracted copy, atomically; never modify original source.
    fd,tmp=tempfile.mkstemp(prefix=path.name+".",dir=path.parent)
    try:
        with os.fdopen(fd,"wb") as f: f.write(patched)
        os.chmod(tmp,stat.S_IMODE(path.stat().st_mode))
        os.replace(tmp,path)
    finally:
        if os.path.exists(tmp):os.unlink(tmp)
    print("FPC mkdir-p O_PATH: "+sha(original)+" -> "+sha(patched))

if __name__=="__main__":main()
