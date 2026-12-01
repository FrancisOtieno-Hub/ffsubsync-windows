#!/usr/bin/env python3
"""Check a synchronized subtitle file against the known-good one.

usage: check_sync.py SYNCED.srt TRUTH.srt [TOLERANCE_SECONDS]
Exit code 0 if every cue starts within the tolerance (default 0.25 s), else 1.
"""
import re
import sys

PATTERN = re.compile(r"(\d+):(\d+):(\d+),(\d+) --> (\d+):(\d+):(\d+),(\d+)")


def cue_starts(path):
    text = open(path, encoding="utf-8-sig", errors="replace").read()
    starts = []
    for m in PATTERN.finditer(text):
        h, mi, s, ms = (int(x) for x in m.groups()[:4])
        starts.append(h * 3600 + mi * 60 + s + ms / 1000.0)
    return starts


def main():
    synced, truth = cue_starts(sys.argv[1]), cue_starts(sys.argv[2])
    tolerance = float(sys.argv[3]) if len(sys.argv) > 3 else 0.25
    if not synced or len(synced) != len(truth):
        print("FAIL: %d cues in the result, %d expected" % (len(synced), len(truth)))
        return 1
    worst = max(abs(a - b) for a, b in zip(synced, truth))
    print("worst cue start error: %.3f s (tolerance %.2f s)" % (worst, tolerance))
    return 0 if worst <= tolerance else 1


if __name__ == "__main__":
    sys.exit(main())
