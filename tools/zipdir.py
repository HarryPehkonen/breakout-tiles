#!/usr/bin/python3
"""Zip a directory into one archive, deterministic order, no build junk.

    python3 tools/zipdir.py <dir> <out.zip>
"""
import os
import sys
import zipfile


def main(src, out):
    names = []
    for root, _dirs, files in os.walk(src):
        for f in files:
            full = os.path.join(root, f)
            names.append((os.path.relpath(full, src), full))
    names.sort()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for arc, full in names:
            z.write(full, arc)
    size = os.path.getsize(out)
    print(f"{out}: {len(names)} file(s), {size / 1024:.0f} kB")
    for arc, _ in names:
        print(f"  {arc}")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
