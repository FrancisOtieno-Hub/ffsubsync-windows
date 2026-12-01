#!/usr/bin/env python3
"""Check that an accented letter survived syncing and was written as UTF-8.

usage: check_encoding.py SYNCED.srt
The test input was a Latin-1 subtitle file where "weather" was spelled "w<e-acute>ather".
The result must contain that word as UTF-8 (the two bytes C3 A9). If not, the bytes around
the word are printed so the cause can be seen. Exit code 0 = ok, 1 = problem.
"""
import sys

WANTED = "w\u00e9ather".encode("utf-8")


def main():
    data = open(sys.argv[1], "rb").read()
    if WANTED in data:
        print("accented text found, written as UTF-8")
        return 0
    i = data.find(b"ather")
    print("FAIL: expected bytes %r not found" % WANTED)
    print("bytes around 'ather':", data[max(0, i - 8):i + 8] if i >= 0 else "(the word 'ather' is missing)")
    print("file starts with:", data[:12])
    return 1


if __name__ == "__main__":
    sys.exit(main())
