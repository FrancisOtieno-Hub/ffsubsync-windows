# PyInstaller spec: two programs that share one folder (dist/ffsubsync-windows):
#   ffsubsync.exe          the command-line program (console)
#   ffsubsync-window.exe   the small window (no console); it starts ffsubsync.exe itself
#
#   pyinstaller packaging/ffsubsync.spec --noconfirm --distpath dist --workpath build
import os

here = os.path.dirname(os.path.abspath(SPEC))
cli_script = os.path.join(here, "ffsubsync_cli.py")
gui_script = os.path.join(here, "..", "gui", "ffsubsync_gui.py")

# Python's UTF-8 mode, so non-English file names and subtitles work the same everywhere
UTF8 = [("X utf8", None, "OPTION")]

not_needed = ["matplotlib", "scipy", "PIL", "IPython", "pytest", "pandas", "unittest"]

a_cli = Analysis(
    [cli_script],
    pathex=[here],
    excludes=not_needed + ["tkinter", "_tkinter"],
    noarchive=False,
)
a_gui = Analysis(
    [gui_script],
    excludes=not_needed + ["numpy", "ffsubsync", "rich", "webrtcvad", "srt", "pysubs2", "tqdm"],
    noarchive=False,
)

MERGE((a_cli, "ffsubsync_cli", "ffsubsync"), (a_gui, "ffsubsync_gui", "ffsubsync-window"))

pyz_cli = PYZ(a_cli.pure)
pyz_gui = PYZ(a_gui.pure)

exe_cli = EXE(pyz_cli, a_cli.scripts, [], exclude_binaries=True, name="ffsubsync",
              console=True, upx=False, options=UTF8)
exe_gui = EXE(pyz_gui, a_gui.scripts, [], exclude_binaries=True, name="ffsubsync-window",
              console=False, upx=False, options=UTF8)

COLLECT(exe_cli, a_cli.binaries, a_cli.datas,
        exe_gui, a_gui.binaries, a_gui.datas,
        strip=False, upx=False, name="ffsubsync-windows")
