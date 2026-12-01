"""Entry point of the command-line program (ffsubsync.exe in the Windows bundle).

It runs ffsubsync exactly as upstream does, with one addition: unless you pass
--ffmpeg-path yourself, it uses the ffmpeg and ffprobe that sit in the "ffmpeg" folder
next to the program, so nothing has to be installed.
(Set FFSUBSYNC_FFMPEG_DIR to point somewhere else; the build's tests use this.)
"""
import multiprocessing
import os
import sys


def _program_dir():
    if getattr(sys, "frozen", False):
        return os.path.dirname(os.path.abspath(sys.executable))
    return os.path.dirname(os.path.abspath(__file__))


def _add_default_ffmpeg_path(argv):
    if any(a == "--ffmpeg-path" or a.startswith("--ffmpeg-path=") for a in argv):
        return argv
    folder = os.environ.get("FFSUBSYNC_FFMPEG_DIR") or os.path.join(_program_dir(), "ffmpeg")
    if os.path.isdir(folder):
        return argv + ["--ffmpeg-path", folder]
    return argv


if __name__ == "__main__":
    multiprocessing.freeze_support()
    sys.argv = _add_default_ffmpeg_path(sys.argv)
    from ffsubsync.ffsubsync import main

    sys.exit(main())
