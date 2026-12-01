#!/usr/bin/env python3
"""Collect licence texts of the Python packages (and Python/Tcl/Tk) that go into the bundle.

usage: collect_notices.py REQUIREMENTS.txt OUTDIR
Writes OUTDIR/THIRD-PARTY-NOTICES.md and OUTDIR/<package>-<version>/<licence files>.
Run it with the same Python that built the bundle (the one the packages are installed in).
"""
import importlib.metadata as md
import pathlib
import re
import shutil
import sys

LICENCE_FILE = re.compile(r"(^|/)(licen[cs]e|copying|notice)[^/]*$", re.I)


def pinned_names(requirements):
    names = []
    for line in pathlib.Path(requirements).read_text(encoding="utf-8").splitlines():
        line = line.split("#")[0].strip()
        if line:
            names.append(re.split(r"[=<>!~ ;]", line)[0])
    return names


def licence_of(meta):
    for key in ("License-Expression", "License"):
        value = (meta.get(key) or "").strip()
        if value and value.upper() != "UNKNOWN":
            return value.splitlines()[0][:120]
    classes = [c.split("::")[-1].strip() for c in meta.get_all("Classifier", []) if c.startswith("License")]
    return "; ".join(classes) or "see the licence files"


def homepage_of(meta):
    if meta.get("Home-page"):
        return meta["Home-page"]
    for item in meta.get_all("Project-URL", []):
        return item.split(",", 1)[-1].strip()
    return ""


def main():
    requirements, out = sys.argv[1], pathlib.Path(sys.argv[2])
    out.mkdir(parents=True, exist_ok=True)
    rows = []
    # pyinstaller's own licence file is the bootloader licence (GPL-2.0 with the exception
    # that allows distributing programs built with it under any licence)
    for name in pinned_names(requirements) + ["ffsubsync", "pyinstaller"]:
        dist = md.distribution(name)
        meta = dist.metadata
        folder = out / ("%s-%s" % (meta["Name"], dist.version))
        count = 0
        for f in dist.files or []:
            if LICENCE_FILE.search(str(f).replace("\\", "/")):
                src = pathlib.Path(dist.locate_file(f))
                if src.is_file():
                    folder.mkdir(parents=True, exist_ok=True)
                    shutil.copy(src, folder / src.name)
                    count += 1
        rows.append((meta["Name"], dist.version, licence_of(meta), homepage_of(meta), count))
    base = pathlib.Path(sys.base_prefix)
    extra = []
    for candidate in (base / "LICENSE.txt", base / "LICENSE"):
        if candidate.is_file():
            (out / "Python-LICENSE.txt").write_bytes(candidate.read_bytes())
            extra.append("Python itself: PSF licence text in Python-LICENSE.txt")
            break
    for lic in sorted(base.glob("tcl/**/license.terms"))[:4]:
        target = out / ("Tcl-Tk-%s-license.terms" % lic.parent.name)
        target.write_bytes(lic.read_bytes())
        extra.append("Tcl/Tk (the window): %s" % target.name)
    lines = ["# Third-party software in the Python part of this bundle", "",
             "| Package | Version | Licence (from its metadata) | Home page | Licence files |",
             "|---|---|---|---|---|"]
    for name, version, lic, home, count in rows:
        lines.append("| %s | %s | %s | %s | %d |" % (name, version, lic, home, count))
    lines += ["", "Notes", "",
              "- tqdm is MPL-2.0 AND MIT. It is included unmodified; its source is in the sources download.",
              "- pyinstaller (the program that packs the bundle): its bootloader is in the .exe files; "
              "GPL-2.0 with a special exception that allows the packed programs to use any licence.",
              "- ffmpeg.exe / ffprobe.exe are separate programs under the LGPL; see the ffmpeg folder.",
              "- auditok (GPL-3.0) and faust-cchardet (MPL/GPL/LGPL) are deliberately NOT included."]
    lines += ["- " + e for e in extra]
    (out / "THIRD-PARTY-NOTICES.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("notices for %d packages written to %s" % (len(rows), out))


if __name__ == "__main__":
    main()
