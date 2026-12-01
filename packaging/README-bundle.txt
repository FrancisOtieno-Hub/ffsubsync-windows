ffsubsync for Windows (unofficial build)
========================================

ffsubsync fixes subtitles that are out of sync with a video, by listening for speech in
the video's sound and shifting the subtitles to match. This is an unofficial Windows
build of ffsubsync (https://github.com/smacke/ffsubsync). It is not made or endorsed by
the ffsubsync project or by FFmpeg. No installation is needed: unzip and run.

HOW TO USE (window)
  1. Double-click  ffsubsync-window.exe
  2. Drag your video (or audio) file and your subtitle file onto the window, or use the
     Choose buttons.
  3. Click "Sync subtitles". A corrected copy is saved next to your subtitle file as
     NAME.synced.srt (or NAME.synced (2).srt if that name is taken).
  Your own files are never changed.

HOW TO USE (command line)
  ffsubsync.exe video.mkv -i late.srt -o fixed.srt
  ffsubsync.exe --help        (all options)
  The bundled ffmpeg is found automatically.

WHAT TO KNOW
  * Check the result in your video player before relying on it.
  * Only a plain shift is certain to work; other timing problems (a different frame rate,
    cuts) may need ffsubsync's other options (see --help).
  * The bundled ffmpeg is a small, trimmed build. It reads common formats (MKV, MP4, AVI,
    MOV, TS, WebM, WMV/ASF, FLV, MPEG, MP3, AAC, AC3, E-AC3, DTS, TrueHD, FLAC, Opus,
    Vorbis, WAV and others) but not every rare audio codec; if one is missing you get a
    clear "decoder not found" message. Web addresses (http/https) cannot be used as the
    video. Only text subtitles inside a video (SRT, ASS, WebVTT, MP4 text) can be used as
    the reference, not picture subtitles (PGS, VobSub).
  * Subtitle text encodings are detected automatically with a smaller detector than the
    original; if accents look wrong in the result, tell ffsubsync the encoding with
    --encoding (for example --encoding cp1252) .
  * Nothing is sent over the internet by these programs. The one exception is something you
    ask for: if you give ffsubsync a web address as the subtitle file, it downloads that file.
  * Windows may warn about an unknown publisher (the files are not code-signed). Check the
    SHA-256 on the download page before you click "Run anyway".

LICENSES AND SOURCE
  ffsubsync is MIT-licensed. ffmpeg.exe and ffprobe.exe are separate programs under the
  LGPL 2.1 or later (folder "ffmpeg": licence text and build information). The other
  libraries have their own licences: see the THIRD-PARTY folder. The matching source code
  is in the "-sources.zip" file next to this download.
