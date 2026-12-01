## ffsubsync for Windows (unofficial build)

A portable Windows build of [ffsubsync](https://github.com/smacke/ffsubsync), which fixes subtitles that are out of sync with a video. Unzip it and run `ffsubsync-window.exe`: drag in the video and the subtitle file, click **Sync subtitles**. No installation, no Python, no ffmpeg to set up.

**This is an experimental, unofficial build. It is not made or endorsed by the ffsubsync project or by FFmpeg.**

### Downloads

| File | What it is | SHA-256 |
|---|---|---|
| `__ZIP__` | the program (Windows, 64-bit) | `__SHA256__` |
| `__SOURCES_ZIP__` | corresponding source code (FFmpeg and the packages used) | `__SOURCES_SHA256__` |

### What was tested

For every build, an automatic test on Windows runs the finished `ffsubsync.exe` on synthetic speech in three formats (WAV, MKV with AAC, AVI with MP3) with subtitles that are 3.5 seconds late, and checks that it finds the shift again. It also checks a subtitle file that is not UTF-8, a path with spaces, and that the window's Tcl/Tk loads.

Not tested yet by a person on a Windows PC: the window itself (clicking, dragging files in) and real films and subtitle files. Please report what you find.

### What is different from the original

- Python 3.12, ffsubsync __FFSUBSYNC__, packed with PyInstaller.
- ffmpeg and ffprobe are a small custom build of FFmpeg `__FFMPEG_TAG__` (commit `__FFMPEG_COMMIT__`), LGPL 2.1+, no external libraries, no network code. Only common audio formats and text subtitles are included; web addresses cannot be used as the video.
- The optional `--vad auditok` mode is left out (the auditok library is GPL-3.0) and the optional cchardet encoding detector is left out; charset-normalizer detects encodings instead.
- A small window program was added. The build scripts are in this repository.

### Verify your download (PowerShell)

```
Get-FileHash .\__ZIP__ -Algorithm SHA256
```
The result must match the SHA-256 in the table above.

### Windows warnings

The files are not code-signed, so Windows SmartScreen may show a warning. Click **More info**, then **Run anyway**, after checking the SHA-256 above. Antivirus programs sometimes flag programs packed with PyInstaller; the source and the build recipe are public.

### License and source

ffsubsync is MIT-licensed. FFmpeg is LGPL 2.1 or later. The other libraries have their own licenses; the license texts are in the `THIRD-PARTY` folder and in the `ffmpeg` folder of the download. The source code of FFmpeg as built, the build script and the source packages of the Python libraries are in the sources file above.
