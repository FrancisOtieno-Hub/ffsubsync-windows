#!/usr/bin/env python3
"""Download the source packages (sdists) of everything pinned, checking PyPI's SHA-256.

usage: fetch_sdists.py OUTDIR REQUIREMENTS.txt [MORE_REQUIREMENTS.txt ...]
The ffsubsync version comes from the FFSUBSYNC_VERSION environment variable.
(Only downloads; nothing is built or run.)
"""
import hashlib
import json
import os
import pathlib
import re
import sys
import urllib.request


def pins(path):
    for line in pathlib.Path(path).read_text(encoding="utf-8").splitlines():
        line = line.split("#")[0].strip()
        if "==" in line:
            name, version = line.split("==", 1)
            yield name.strip(), version.strip()


def main():
    out = pathlib.Path(sys.argv[1])
    out.mkdir(parents=True, exist_ok=True)
    wanted = [("ffsubsync", os.environ.get("FFSUBSYNC_VERSION", "0.5.1"))]
    for path in sys.argv[2:]:
        wanted += list(pins(path))
    for name, version in wanted:
        url = "https://pypi.org/pypi/%s/%s/json" % (name, version)
        with urllib.request.urlopen(url, timeout=60) as r:
            data = json.load(r)
        sdists = [f for f in data["urls"] if f["packagetype"] == "sdist"]
        if not sdists:
            print("WARNING: no source package on PyPI for %s %s" % (name, version))
            continue
        f = sdists[0]
        with urllib.request.urlopen(f["url"], timeout=300) as r:
            blob = r.read()
        if hashlib.sha256(blob).hexdigest() != f["digests"]["sha256"]:
            raise SystemExit("ERROR: checksum mismatch for " + f["filename"])
        (out / f["filename"]).write_bytes(blob)
        print("ok  %s (%d KB)" % (f["filename"], len(blob) // 1024))


if __name__ == "__main__":
    main()
