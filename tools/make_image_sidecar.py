#!/usr/bin/env python3
"""Build a TinyBüro image sidecar (docs/formats/COMMON.md §9) from images.

Reference implementation of the archive rules, used to make the example
files and, later, the conformance corpus:

    python3 tools/make_image_sidecar.py OUT.longpage-images IMAGE [IMAGE ...]

Each IMAGE must already be named `<uuid>.<ext>`. The archive is flat,
entries are sorted by name, every entry has the fixed timestamp
1980-01-01 00:00:00 and no extra fields, raster images are stored and SVG
is deflated, so the same images always give byte-identical archives.
"""

import os
import re
import sys
import tempfile
import zipfile

ENTRY = re.compile(r"^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-"
                   r"[0-9a-f]{12}\.(jpg|png|webp|gif|svg)$")
FIXED_TIME = (1980, 1, 1, 0, 0, 0)


def build(out_path, image_paths):
    entries = []
    for p in image_paths:
        name = os.path.basename(p)
        if not ENTRY.match(name):
            sys.exit(f"not a valid sidecar entry name: {name}")
        entries.append((name, p))
    entries.sort()
    folder = os.path.dirname(os.path.abspath(out_path))
    fd, tmp = tempfile.mkstemp(dir=folder, suffix=".tmp")
    os.close(fd)
    with zipfile.ZipFile(tmp, "w") as z:
        for name, p in entries:
            info = zipfile.ZipInfo(name, date_time=FIXED_TIME)
            info.compress_type = (zipfile.ZIP_DEFLATED if name.endswith(".svg")
                                  else zipfile.ZIP_STORED)
            info.create_system = 3          # Unix
            info.external_attr = 0o100644 << 16
            with open(p, "rb") as f:
                z.writestr(info, f.read())
    os.replace(tmp, out_path)              # atomic replace


if __name__ == "__main__":
    if len(sys.argv) < 3:
        sys.exit(__doc__)
    build(sys.argv[1], sys.argv[2:])
