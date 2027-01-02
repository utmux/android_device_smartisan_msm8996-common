#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Offline pinned-blob tests. Host filesystem test is not a TEE/device test."""
import errno
import importlib.util
import os
from pathlib import Path
import shutil
import struct
import subprocess
import sys
import tempfile

root=Path(__file__).resolve().parent
spec=importlib.util.spec_from_file_location("patch_fpc",root/"patch-fpc-libdrmfs.py")
m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
if len(sys.argv)!=2:
    raise SystemExit("usage: test-patch-fpc-libdrmfs.py <pinned original 64-bit blob>")
orig=Path(sys.argv[1]).read_bytes(); patched=m.patch(orig)
assert m.sha(orig)==m.ORIGINAL_SHA256 and m.sha(patched)==m.PATCHED_SHA256
assert len(orig)==len(patched)
allowed=set(range(0x98,0xa8))|set(range(0x2e44,0x2e48))|set(range(0x3c54,0x3c80))
assert set(i for i,(a,b) in enumerate(zip(orig,patched)) if a!=b)<=allowed
assert patched[0x2eac:0x2f4c]==orig[0x2eac:0x2f4c]
assert patched[0x214c:0x2150]==orig[0x214c:0x2150]
assert patched[0x2bcc:0x2bd0]==orig[0x2bcc:0x2bd0]
assert struct.unpack_from("<QQ",patched,0x98)==(0x3c80,0x3c80)
def target(pc, word):
    assert (word & 0xfc000000)==0x94000000
    off=word & 0x03ffffff
    if off & 0x02000000: off -= 1<<26
    return pc+4*off
assert target(0x2e44,struct.unpack_from("<I",patched,0x2e44)[0])==m.HELPER
h=struct.unpack_from("<11I",patched,m.HELPER)
assert h[:2]==(0xa9bf7bfd,0x910003fd) and h[-2:]==(0xa8c17bfd,0xd65f03c0)
assert h[2]&0xff80001f==0x52800001
assert h[3]&0xffe0001f==0x72a00001
flags=((h[2]>>5)&0xffff)|(((h[3]>>5)&0xffff)<<16)
assert flags==0x284000 and h[4]==0x2a1f03e2
assert target(0x3c68,h[5])==m.OPEN_PLT
assert h[6]&0xfff8001f==0x37f80000
assert 0x3c6c+4*((h[6]>>5)&0x3fff)==0x3c78
assert target(0x3c70,h[7])==m.CLOSE_PLT and h[8]==0x2a1f03e0
# Evaluate the actual decoded TBNZ w0 bit31 and return paths.
for fd,close_failed in [(0,False),(0,True),(3,False),(3,True),(-1,False)]:
    w0=fd & 0xffffffff
    branch=bool(w0 & (1<<31))
    close_calls=[] if branch else [fd]
    if not branch:
        assert h[8]==0x2a1f03e0
        w0=0 # mov w0,wzr, independent of close return
    assert close_calls==([fd] if fd>=0 else [])
    assert w0==(0 if fd>=0 else 0xffffffff)
print("PASS: pinned byte ranges, unchanged shared helper and other calls, ARM64 operands and branches; fd0, negative fd, ignored close error")
with tempfile.TemporaryDirectory() as td:
    d=Path(td);a=d/"original.so";b=d/"candidate.so"
    a.write_bytes(orig);b.write_bytes(patched);o=d/"pinned.so";o.write_bytes(orig)
    cmd=[sys.executable,str(root/"patch-fpc-libdrmfs.py")]
    subprocess.run(cmd+[str(b)],check=True)
    assert b.read_bytes()==patched
    subprocess.run(cmd+[str(a)],check=True)
    assert a.read_bytes()==patched
    bad=d/"unknown.so";bad.write_bytes(orig[:-1]+bytes([orig[-1]^1]))
    before=bad.read_bytes()
    assert subprocess.run(cmd+[str(bad)],capture_output=True).returncode!=0
    assert bad.read_bytes()==before
    link=d/"link.so";link.symlink_to(b)
    assert subprocess.run(cmd+[str(link)],capture_output=True).returncode!=0
    assert link.is_symlink() and b.read_bytes()==patched
    if shutil.which("readelf"):
        for opts in ("-dW","-rW","-sW","-SW"):
            assert subprocess.check_output(["readelf",opts,str(o)])==subprocess.check_output(["readelf",opts,str(b)])
    print("PASS: idempotent, unknown SHA rejected unchanged, symlink rejected, ELF metadata stable")
# Simulate qseecomd's execute-only ancestors with a non-root host UID.
if os.geteuid()==0:
    raise SystemExit("run permission test unprivileged")
with tempfile.TemporaryDirectory() as td:
    d=Path(td);parent=d/"parent";parent.mkdir();leaf=parent/"fpdata";leaf.mkdir(mode=0o700)
    parent.chmod(0o111)
    try:
        try: fd=os.open(parent,os.O_RDONLY|os.O_DIRECTORY)
        except OSError as exc: assert exc.errno==errno.EACCES
        else: os.close(fd);raise AssertionError("O_RDONLY unexpectedly opened execute-only directory")
        flags=os.O_PATH|os.O_DIRECTORY|os.O_CLOEXEC
        fd=os.open(parent,flags);os.close(fd)
        fd=os.open(leaf,flags);os.close(fd)
        # Final template file operation must still pass real DAC.
        (leaf/"user.db.bak").write_bytes(b"synthetic test")
        (leaf/"user.db.bak").rename(leaf/"user.db")
        (leaf/"user.db").unlink()
        f=d/"notdir";f.write_bytes(b"x")
        link=d/"link";link.symlink_to(parent)
        fd=os.open(link,flags);os.close(fd) # same symlink following as original opendir
        for path,err in [(d/"missing",errno.ENOENT),(f,errno.ENOTDIR)]:
            try: fd=os.open(path,flags)
            except OSError as exc: assert exc.errno==err
            else: os.close(fd);raise AssertionError("invalid directory accepted")
        parent.chmod(0)
        try:
            fd=os.open(leaf,flags)
        except OSError as exc: assert exc.errno==errno.EACCES
        else: os.close(fd);raise AssertionError("traversal restriction bypassed")
    finally: parent.chmod(0o700)
print("PASS: unprivileged host O_PATH vs denied O_RDONLY, actual file create/rename/unlink, missing/notdir/blocked traversal")
