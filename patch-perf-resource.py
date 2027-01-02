#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Mark the unavailable Colombo core_ctl minimum-core resource unsupported."""
import hashlib
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

ORIGINAL_SHA1 = "478715f7bcb07e08e62be023ac0b6302ef65bdb3"
MARK = b'        <Config MajorValue="0x4" MinorValue="0x0" Supported="no" /> <!-- lock_min_cores: Colombo lacks CONFIG_SCHED_CORE_CTL -->\n'
ANCHOR = b"    <PerfResources>\n"


def verify_and_patch(data):
    if data.count(MARK) == 1:
        original = data.replace(MARK, b"", 1)
    elif MARK in data:
        raise ValueError("duplicate Colombo capability patch")
    else:
        original = data
    if hashlib.sha1(original).hexdigest() != ORIGINAL_SHA1:
        raise ValueError("unexpected targetresourceconfigs.xml baseline")
    before = ET.fromstring(original)
    old = before.find("PerfResources")
    if old is None or original.count(ANCHOR) != 1:
        raise ValueError("unexpected PerfResources layout")
    key = {"MajorValue": "0x4", "MinorValue": "0x0", "Supported": "no"}
    if any(x.attrib.get("MajorValue") == key["MajorValue"] and
           x.attrib.get("MinorValue") == key["MinorValue"] for x in old):
        raise ValueError("resource already has a target-specific override")
    patched = original.replace(ANCHOR, ANCHOR + MARK, 1)
    after = ET.fromstring(patched).find("PerfResources")
    if [x.attrib for x in after] != [key] + [x.attrib for x in old]:
        raise ValueError("unexpected resource change")
    return patched


if __name__ == "__main__":
    path = Path(sys.argv[1])
    data = path.read_bytes()
    patched = verify_and_patch(data)
    if patched != data:
        path.write_bytes(patched)
