"""Mix the narration (lineN.wav from synth.ps1, timed by narration.tsv) into a video.

usage: voiceover.py <video.mp4> <dir with narration.tsv and lineN.wav> <out.mp4>

Each line starts at its narration.tsv start time (seconds in the video). The voice is lowered a little (pitch -10 %,
same speed) and given some body, then the mix is normalized to -16 LUFS. The video stream is copied.
"""
import os
import subprocess
import sys
from pathlib import Path

FF = os.environ.get("MAT_FFMPEG", "ffmpeg")


def main(video, folder, out):
    folder = Path(folder)
    rows = [line.split("\t") for line in (folder / "narration.tsv").read_text(encoding="utf-8").splitlines()
            if line.strip()]
    cmd = [FF, "-hide_banner", "-loglevel", "error", "-y", "-i", str(video)]
    parts, labels = [], []
    for i, row in enumerate(rows):
        cmd += ["-i", str(folder / f"line{i}.wav")]
        ms = int(float(row[0]) * 1000)
        parts.append(f"[{i + 1}:a]asetrate=43200,aresample=48000,atempo=1.1111,equalizer=f=140:t=q:w=1:g=3,"
                     f"adelay={ms}|{ms}[a{i}]")
        labels.append(f"[a{i}]")
    parts.append("".join(labels) + f"amix=inputs={len(rows)}:normalize=0,loudnorm=I=-16:TP=-1.5,apad[aout]")
    cmd += ["-filter_complex", ";".join(parts), "-map", "0:v", "-map", "[aout]", "-c:v", "copy", "-c:a", "aac",
            "-b:a", "160k", "-shortest", "-movflags", "+faststart", str(out)]
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        raise SystemExit(r.stderr[-1500:])
    print(out)


if __name__ == "__main__":
    main(*sys.argv[1:4])
