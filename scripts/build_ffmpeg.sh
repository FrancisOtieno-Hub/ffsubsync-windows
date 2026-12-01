#!/usr/bin/env bash
# Cross-compiles a minimal, LGPL-only ffmpeg.exe and ffprobe.exe for Windows x64 on Linux.
#
#   scripts/build_ffmpeg.sh /absolute/output/dir
#
# Needs: git, make, nasm, gcc-mingw-w64-x86-64, binutils-mingw-w64-x86-64
# Output: OUT/ffmpeg/    ffmpeg.exe, ffprobe.exe, licence texts, BUILD-INFO.txt
#         OUT/source/    ffmpeg-<tag>-source.tar.gz (the exact source that was built)
#
# What the programs are for: ffsubsync only asks ffmpeg to (1) turn the audio of a
# video/audio file into raw 16 kHz mono PCM, (2) copy a text subtitle track to SRT, and
# (3) list streams (ffprobe). Everything else is switched off: no video decoding, no
# network code, no external libraries, no GPL code.
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
FFMPEG_TAG="n8.1.3"
FFMPEG_COMMIT="1041abdc962f4cc4f394aa8de9dc5236c0c3b9e7"   # commit the tag points to
OUT="${1:?usage: build_ffmpeg.sh /absolute/output/dir}"
case "$OUT" in /*) ;; *) echo "OUT must be an absolute path"; exit 1;; esac
CROSS="x86_64-w64-mingw32-"

# ---- components (names as used by FFmpeg's configure, which is NOT always the public name:
#      the s16le muxer is called pcm_s16le, the mov_text decoder is called movtext)
PROTOCOLS="file,pipe"
DEMUXERS="matroska,mov,avi,mpegts,mpegps,flv,asf,ogg,mp3,wav,flac,aac,ac3,eac3,dts,dtshd,truehd,mlp,amr,caf,aiff,ape,wv"
MUXERS="srt,pcm_s16le,matroska"
DECODERS="aac,aac_latm,ac3,eac3,mp1,mp1float,mp2,mp2float,mp3,mp3float,flac,vorbis,opus,alac,dca,truehd,mlp,wmav1,wmav2,wmapro,wmalossless,amrnb,amrwb,ape,wavpack,adpcm_ima_wav,adpcm_ima_qt,adpcm_ms,adpcm_swf,pcm_s16le,pcm_s16be,pcm_s24le,pcm_s24be,pcm_s32le,pcm_s32be,pcm_u8,pcm_s8,pcm_f32le,pcm_f32be,pcm_f64le,pcm_alaw,pcm_mulaw,pcm_bluray,pcm_dvd,subrip,srt,ass,ssa,movtext,webvtt,text"
ENCODERS="pcm_s16le,srt,subrip"
PARSERS="aac,aac_latm,ac3,mpegaudio,dca,flac,vorbis,opus,mlp,amr,h264,hevc,mpeg4video,mpegvideo,vc1,av1,vp9,vp8"
FILTERS="aresample,aformat,anull,format,null,atrim,asetpts"

WORK="$(mktemp -d)"
trap 'rm -rf "$WORK"' EXIT
mkdir -p "$OUT/ffmpeg" "$OUT/source"

echo "== fetch FFmpeg $FFMPEG_TAG ($FFMPEG_COMMIT)"
git init -q "$WORK/src"
cd "$WORK/src"
git remote add origin https://github.com/FFmpeg/FFmpeg.git
git fetch -q --depth 1 origin "$FFMPEG_COMMIT"
git checkout -q FETCH_HEAD
if [ "$(git rev-parse HEAD)" != "$FFMPEG_COMMIT" ]; then
  echo "ERROR: fetched commit $(git rev-parse HEAD) is not the pinned $FFMPEG_COMMIT"; exit 1
fi
git archive --format=tar --prefix="ffmpeg-$FFMPEG_TAG/" HEAD | gzip -n -9 > "$OUT/source/ffmpeg-$FFMPEG_TAG-source.tar.gz"

echo "== configure"
./configure --arch=x86_64 --target-os=mingw32 --cross-prefix="$CROSS" \
  --disable-gpl --disable-nonfree --disable-autodetect --disable-debug --disable-doc \
  --disable-network --disable-iconv --disable-ffplay --disable-avdevice --disable-everything \
  --enable-ffmpeg --enable-ffprobe \
  --enable-protocol="$PROTOCOLS" --enable-demuxer="$DEMUXERS" --enable-muxer="$MUXERS" \
  --enable-decoder="$DECODERS" --enable-encoder="$ENCODERS" --enable-parser="$PARSERS" \
  --enable-filter="$FILTERS" > "$WORK/configure.log" 2>&1 || { tail -30 "$WORK/configure.log"; exit 1; }

echo "== check: licence is LGPL and every requested component was really enabled"
grep -q '#define FFMPEG_LICENSE "LGPL version 2.1 or later"' config.h \
  || { echo "ERROR: build is not plain LGPL 2.1+"; grep FFMPEG_LICENSE config.h; exit 1; }
missing=0
check_kind() {  # KIND-in-upper-case comma-separated-list
  local kind="$1" list="$2" n up
  for n in ${list//,/ }; do
    up="$(echo "$n" | tr 'a-z' 'A-Z')"
    if ! grep -q "^#define CONFIG_${up}_${kind} 1\$" config_components.h; then
      echo "ERROR: $kind '$n' was requested but is not enabled (misspelled configure name?)"; missing=1
    fi
  done
}
check_kind PROTOCOL "$PROTOCOLS"; check_kind DEMUXER "$DEMUXERS"; check_kind MUXER "$MUXERS"
check_kind DECODER "$DECODERS"; check_kind ENCODER "$ENCODERS"; check_kind PARSER "$PARSERS"
check_kind FILTER "$FILTERS"
[ "$missing" = 0 ] || exit 1

echo "== build"
make -j"$(nproc)" ffmpeg.exe ffprobe.exe > "$WORK/make.log" 2>&1 || { tail -30 "$WORK/make.log"; exit 1; }

echo "== check: the programs only import Windows system DLLs"
for exe in ffmpeg.exe ffprobe.exe; do
  for dll in $("${CROSS}objdump" -p "$exe" | awk '/DLL Name/ {print tolower($3)}' | sort -u); do
    case "$dll" in
      kernel32.dll|shell32.dll|bcrypt.dll|msvcrt.dll|advapi32.dll|user32.dll|ws2_32.dll|ole32.dll) ;;
      *) echo "ERROR: $exe imports unexpected library $dll"; exit 1;;
    esac
  done
done

echo "== collect"
"${CROSS}strip" -o "$OUT/ffmpeg/ffmpeg.exe" ffmpeg.exe
"${CROSS}strip" -o "$OUT/ffmpeg/ffprobe.exe" ffprobe.exe
cp COPYING.LGPLv2.1 LICENSE.md "$OUT/ffmpeg/"
{
  echo "FFmpeg $FFMPEG_TAG, commit $FFMPEG_COMMIT"
  echo "Built with: $("${CROSS}gcc" --version | head -1)"
  echo "License: LGPL version 2.1 or later (no GPL code, no external libraries)"
  echo "Source: the file ffmpeg-$FFMPEG_TAG-source.tar.gz that ships with this program,"
  echo "        also https://github.com/FFmpeg/FFmpeg/commit/$FFMPEG_COMMIT"
  echo "Build script: scripts/build_ffmpeg.sh in the ffsubsync-windows repository"
  echo
  grep '#define FFMPEG_CONFIGURATION' config.h | sed 's/^#define FFMPEG_CONFIGURATION //'
} > "$OUT/ffmpeg/BUILD-INFO.txt"
cp "$SCRIPT_DIR/build_ffmpeg.sh" "$OUT/source/build_ffmpeg.sh"
ls -la "$OUT/ffmpeg" "$OUT/source"
echo "== done"
