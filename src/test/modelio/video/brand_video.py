"""Re-render a ModelioAutoTest recording (raw MP4 + events JSON) with MYRTUS branding.

Title and end cards: white, the MYRTUS logo, navy/cyan type (colours of the MYRTUS presentation template),
and the EU funding notice with the "Funded by the European Union" emblem. Step captions: a navy bar with a cyan
rule and the MYRTUS flower. The timeline is the Recorder's (title 3.5 s before the recording, end card 7 s after),
so a narration timed on the Recorder's video still fits.

usage: brand_video.py <raw.mp4> <events.json> <out.mp4> <assets dir> <end line>...
assets dir: logo.png (MYRTUS logo with name), flower.png (flower only), eu.jpg (EU emblem), on white.
"""
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

FF = os.environ.get("MAT_FFMPEG", "ffmpeg")
FP = str(Path(FF).with_name("ffprobe.exe")) if FF != "ffmpeg" else "ffprobe"
NAVY, SLATE, CYAN, GREY = "0x00334D", "0x335B74", "0x27CED7", "0xF2F2F2"
TITLE = "TOSCA Designer for Modelio 5.4"
SUBTITLE = ["From a blank project to a CSAR:", "TOSCA model, topology, node templates, export"]
NOTE = "Recorded from an automated UI test (ToscaDesigner/src/test/modelio)"
FUNDING = ["MYRTUS is funded by the European Union, by grant No. 101135183.",
           "Views and opinions expressed are however those of the author(s) only and do not necessarily reflect",
           "those of the European Union. Neither the European Union nor the granting authority can be held",
           "responsible for them."]
TITLE_END, END_SECONDS = 3.5, 7.0


def run(cmd, cwd):
    r = subprocess.run(cmd, capture_output=True, text=True, cwd=cwd)
    if r.returncode != 0:
        raise SystemExit(r.stderr[-1500:])


def main(raw, events_file, out, assets, end_lines):
    raw, out, assets = Path(raw).resolve(), Path(out).resolve(), Path(assets).resolve()
    ev = json.loads(Path(events_file).read_text(encoding="utf-8"))
    events, t_end = ev["events"], ev["t_end"]
    w, h = [int(x) for x in subprocess.run([FP, "-v", "error", "-select_streams", "v:0", "-show_entries",
                                             "stream=width,height", "-of", "csv=p=0", str(raw)],
                                            capture_output=True, text=True).stdout.strip().split(",")[:2]]
    work = out.parent / (out.stem + "-brand")
    work.mkdir(exist_ok=True)
    for f in ("calibri.ttf", "calibrib.ttf"):
        shutil.copyfile(Path("C:/Windows/Fonts") / f, work / f)
    for f in ("logo.png", "flower.png", "eu.jpg"):
        shutil.copyfile(assets / f, work / f)
    n = [0]

    def text(value, size, x, y, color, bold=False, enable=None):
        n[0] += 1
        (work / f"t{n[0]}.txt").write_text(value, encoding="utf-8")
        s = (f"drawtext=fontfile={'calibrib' if bold else 'calibri'}.ttf:textfile=t{n[0]}.txt:expansion=none:ft_load_flags=no_bitmap"
             f":fontcolor={color}:fontsize={size}:x={x}:y={y}")
        return s + (f":enable='{enable}'" if enable else "")

    # --- cards (PNG, w x h): logo left, type right, funding band at the bottom ---
    band_y = int(h * 0.80)
    logo_h = int(h * 0.46)
    left = int(w * 0.075)
    col = left + int(logo_h * 1.12) + int(w * 0.04)

    def card(png, lines):
        parts = [f"color=white:s={w}x{h}:d=1[bg]",
                 f"[1:v]scale=-1:{logo_h}[logo]",
                 f"[2:v]scale=-1:{int(h * 0.105)}[eu]",
                 f"[bg][logo]overlay={left}:{int(h * 0.20)}[a]",
                 f"[a]"
                 f"drawbox=x=0:y={band_y}:w={w}:h=5:color={CYAN}:t=fill[b]",
                 f"[b][eu]overlay={left}:{band_y + int((h - band_y - h * 0.105) / 2)}[c]"]
        draw = []
        y = int(h * 0.25)
        for kind, value in lines:
            if kind == "title":
                draw.append(text(value, int(h * 0.068), col, y, NAVY, bold=True))
                y += int(h * 0.095)
                draw.append(f"drawbox=x={col}:y={y}:w={int(w * 0.36)}:h=7:color={CYAN}:t=fill")
                y += int(h * 0.04)
            elif kind == "sub":
                draw.append(text(value, int(h * 0.040), col, y, SLATE))
                y += int(h * 0.055)
            elif kind == "item":
                draw.append(text(value, int(h * 0.034), col, y, NAVY))
                y += int(h * 0.050)
            elif kind == "note":
                y += int(h * 0.03)
                draw.append(text(value, int(h * 0.026), col, y, SLATE))
                y += int(h * 0.04)
        fx = left + int(h * 0.105 * 1100 / 231) + int(w * 0.03)
        fy = band_y + int(h * 0.035)
        for i, line in enumerate(FUNDING):
            draw.append(text(line, int(h * (0.024 if i == 0 else 0.019)), fx, fy, NAVY if i == 0 else SLATE,
                             bold=(i == 0)))
            fy += int(h * (0.036 if i == 0 else 0.027))
        parts.append("[c]" + ",".join(draw) + "[out]")
        run([FF, "-hide_banner", "-loglevel", "error", "-y", "-f", "lavfi", "-i", "nullsrc", "-i", "logo.png",
             "-i", "eu.jpg", "-filter_complex", ";".join(parts), "-map", "[out]", "-frames:v", "1", png], work)

    card("title.png", [("title", TITLE)] + [("sub", s) for s in SUBTITLE] + [("note", NOTE)])
    first, rest = (end_lines[0], end_lines[1:]) if end_lines else ("", [])
    card("end.png", [("title", first)] + [("item", s) for s in rest])

    # --- the recording, captions as a navy bar with the flower ---
    bar_h = max(64, h // 15)
    icon = int(bar_h * 0.72)
    graph = [f"[0:v]tpad=start_mode=clone:start_duration={TITLE_END}:stop_mode=clone:stop_duration={END_SECONDS}[v0]",
             f"[3:v]scale=-1:{icon},colorkey=white:0.35:0.15,lutrgb=r=255:g=255:b=255[ic]"]
    draws, spans = [], []
    for i, (t, caption) in enumerate(events):
        t_next = events[i + 1][0] if i + 1 < len(events) else t_end
        a, b = t + TITLE_END, t_next + TITLE_END
        if b <= a:
            continue
        en = f"between(t,{a:.2f},{b:.2f})"
        spans.append(en)
        draws.append(text(caption, int(bar_h * 0.42), int(bar_h * 1.15), f"h-{bar_h}+{int(bar_h * 0.29)}", "white",
                          bold=True, enable=en))
    bar_on = "+".join(spans) or "0"
    graph.append(f"[v0]drawbox=x=0:y=ih-{bar_h}:w=iw:h={bar_h}:color={NAVY}:t=fill:enable='{bar_on}',"
                 f"drawbox=x=0:y=ih-{bar_h}:w=iw:h=4:color={CYAN}:t=fill:enable='{bar_on}',"
                 + ",".join(draws) + "[v1]")
    graph.append(f"[v1][ic]overlay={int(bar_h * 0.22)}:H-{bar_h}+{int((bar_h - icon) / 2) + 2}:enable='{bar_on}'[v2]")
    graph.append(f"[v2][1:v]overlay=0:0:enable='lt(t,{TITLE_END})'[v3]")
    graph.append(f"[v3][2:v]overlay=0:0:enable='gte(t,{t_end + TITLE_END:.2f})'[v]")
    run([FF, "-hide_banner", "-loglevel", "error", "-y", "-i", str(raw), "-loop", "1", "-i", "title.png",
         "-loop", "1", "-i", "end.png", "-i", "flower.png", "-filter_complex", ";".join(graph), "-map", "[v]",
         "-t", f"{t_end + TITLE_END + END_SECONDS:.2f}", "-c:v", "libx264", "-preset", "medium", "-crf", "20",
         "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(out)], work)
    print(out)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4], sys.argv[5:])
