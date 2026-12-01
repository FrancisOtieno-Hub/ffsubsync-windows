# ffsubsync for Windows (unofficial build)

Builds a portable Windows version of [ffsubsync](https://github.com/smacke/ffsubsync) (MIT) that needs no installation: `ffsubsync.exe` (command line), `ffsubsync-window.exe` (a small drag-and-drop window) and a minimal LGPL build of FFmpeg.

Unofficial: not made or endorsed by the ffsubsync project or by FFmpeg.

## How it is built (GitHub Actions, `.github/workflows/build.yml`)

1. **Linux job**: `scripts/build_ffmpeg.sh` fetches FFmpeg at a pinned commit, cross-compiles a minimal `ffmpeg.exe` / `ffprobe.exe` (LGPL only, no external libraries), and fails if a requested component is missing or the licence is not plain LGPL. `tests/make_testdata.py` makes synthetic speech test files.
2. **Windows job**: installs the pinned packages from `packaging/requirements.txt` (without ffsubsync's GPL-3.0 `auditok`), freezes with PyInstaller (`packaging/ffsubsync.spec`), adds ffmpeg and licence notices, then **tests the finished `ffsubsync.exe` on real syncing** before zipping.

## Make a release (GitHub website only)

1. Open **Actions → Build ffsubsync for Windows → Run workflow** to test a build; download the zip from the run's **Artifacts**.
2. To publish: **Releases → Draft a new release**, type a new tag such as `v1.0.0-beta.1`, choose **Create new tag on publish**, and publish. The workflow runs and attaches the zip, the sources zip and checksums. Tags containing a dash become pre-releases.

## Update a pinned version

- FFmpeg: change `FFMPEG_TAG` and `FFMPEG_COMMIT` at the top of `scripts/build_ffmpeg.sh` (the commit is what the tag points to: `git ls-remote https://github.com/FFmpeg/FFmpeg refs/tags/TAG^{}`).
- Python packages: edit `packaging/requirements.txt`; every pin needs a Windows 64-bit wheel for Python 3.12 (srt is pure Python and builds on the runner).
- ffsubsync: change `FFSUBSYNC_VERSION` at the top of the workflow (nowhere else).

## Licences

The scripts here are MIT (see `LICENSE`). Everything packaged keeps its own licence; the download contains the texts and a sources file.
