#!/usr/bin/env python3
"""Make small synthetic test media for the build's smoke test.

usage: make_testdata.py OUTDIR      (needs: espeak-ng and a full ffmpeg on PATH; run on Linux)

Writes into OUTDIR:
  speech.wav, speech_aac.mkv, speech_mp3.avi   the same synthetic speech in three containers
  truth.srt                                    subtitles with the correct timing
  shifted.srt                                  the same subtitles, 3.5 seconds late
The Windows job then runs the finished ffsubsync.exe on shifted.srt and expects it to
find the 3.5 second shift again.
"""
import pathlib
import subprocess
import sys
import wave

SENTENCES = [
    "This is the first test sentence for the subtitle synchronizer.",
    "Now we say something completely different about the weather today.",
    "The quick brown fox jumps over the lazy dog near the river.",
    "Please remember to check the results carefully before you continue.",
    "Another sentence follows after a short pause in the conversation.",
    "Finally this is the last line of our small synthetic recording.",
]
SHIFT = 3.5


def srt_time(x):
    ms = int(round(x * 1000))
    h, ms = divmod(ms, 3600000)
    m, ms = divmod(ms, 60000)
    s, ms = divmod(ms, 1000)
    return "%02d:%02d:%02d,%03d" % (h, m, s, ms)


def main():
    out = pathlib.Path(sys.argv[1])
    out.mkdir(parents=True, exist_ok=True)
    segments = []
    for i, text in enumerate(SENTENCES):
        wav = out / ("seg%d.wav" % i)
        subprocess.run(["espeak-ng", "-s", "150", "-w", str(wav), text], check=True)
        with wave.open(str(wav)) as w:
            segments.append((w.getframerate(), w.readframes(w.getnframes())))
        wav.unlink()
    rate = segments[0][0]
    silence = lambda sec: b"\x00\x00" * int(rate * sec)
    audio = bytearray(silence(3.0))
    t = 3.0
    cues = []
    for i, (_, frames) in enumerate(segments):
        dur = len(frames) / 2 / rate
        cues.append((t, t + dur, SENTENCES[i]))
        audio += frames
        gap = 2.5 + (i % 3) * 1.7
        audio += silence(gap)
        t += dur + gap
    with wave.open(str(out / "speech.wav"), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(bytes(audio))

    def write_srt(name, shift):
        with open(out / name, "w", encoding="utf-8") as f:
            for n, (a, b, text) in enumerate(cues, 1):
                f.write("%d\n%s --> %s\n%s\n\n" % (n, srt_time(max(0, a + shift)), srt_time(max(0, b + shift)), text))

    write_srt("truth.srt", 0.0)
    write_srt("shifted.srt", SHIFT)

    common = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
              "-f", "lavfi", "-i", "testsrc=size=160x120:rate=10:duration=%d" % int(t + 1),
              "-i", str(out / "speech.wav"), "-map", "0:v", "-map", "1:a", "-c:v", "mpeg4"]
    subprocess.run(common + ["-c:a", "aac", str(out / "speech_aac.mkv")], check=True)
    subprocess.run(common + ["-c:a", "libmp3lame", str(out / "speech_mp3.avi")], check=True)
    print("test data written to", out)


if __name__ == "__main__":
    main()
