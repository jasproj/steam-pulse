#!/usr/bin/env python3
"""Build one finished Short: script -> voice -> chart -> captions -> final mp4.

Usage: python make.py --appid 730 [--days 14] [--fake-voice]
Output: out/<appid>/final.mp4, out/<appid>/meta.json (title, description, facts)
"""
import argparse
import json
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.abspath(__file__))
for d in ("render", "script", "voice"):
    sys.path.insert(0, os.path.join(ROOT, d))
from chart import render  # noqa: E402
from story import build, facts  # noqa: E402
from tts import voice  # noqa: E402

PAGE = 3  # words per caption page
CAP_Y = 650  # px from top: between the big counter and the chart, clear of Shorts UI


def ass_time(t):
    h, m = int(t // 3600), int(t % 3600 // 60)
    return f"{h}:{m:02d}:{t % 60:05.2f}"


def write_ass(words, path):
    head = ("[Script Info]\nScriptType: v4.00+\nPlayResX: 1080\nPlayResY: 1920\n\n[V4+ Styles]\n"
            "Format: Name, Fontname, Fontsize, PrimaryColour, OutlineColour, BackColour, Bold, Outline, Shadow, Alignment, MarginV\n"
            "Style: Cap,DejaVu Sans,60,&H00FFFFFF,&H00000000,&H64000000,1,5,0,8,0\n\n"
            "[Events]\nFormat: Layer, Start, End, Style, Text\n")
    lines = []
    for i in range(0, len(words), PAGE):
        pg = words[i:i + PAGE]
        end = words[i + PAGE]["s"] if i + PAGE < len(words) else pg[-1]["e"] + 0.4
        text = " ".join(w["w"] for w in pg).upper()
        lines.append(f"Dialogue: 0,{ass_time(pg[0]['s'])},{ass_time(end)},Cap,{{\\pos(540,{CAP_Y})}}{text}")
    with open(path, "w") as f:
        f.write(head + "\n".join(lines) + "\n")


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--appid", required=True, type=int)
    p.add_argument("--days", type=int, default=14)
    p.add_argument("--fake-voice", action="store_true")
    a = p.parse_args()

    out = os.path.join(ROOT, "out", str(a.appid))
    os.makedirs(out, exist_ok=True)
    s = build(facts(a.appid, a.days))
    words = voice(s["vo"], f"{out}/vo.mp3", fake=a.fake_voice)
    dur = words[-1]["e"] + 1.2
    render(a.appid, a.days, s["card"], f"{out}/chart.mp4", True, seconds=dur)
    write_ass(words, f"{out}/caps.ass")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", f"{out}/chart.mp4", "-i", f"{out}/vo.mp3",
                    "-vf", f"ass={out}/caps.ass", "-c:v", "libx264", "-preset", "veryfast", "-crf", "20",
                    "-pix_fmt", "yuv420p", "-af", "apad", "-c:a", "aac", "-b:a", "160k", "-t", f"{dur:.2f}", f"{out}/final.mp4"],
                   check=True)
    with open(f"{out}/meta.json", "w") as f:
        json.dump({**s, "duration_s": round(dur, 2), "synthetic_voice": True}, f, indent=1)
    print(f"{out}/final.mp4 | {s['kind']} | {dur:.1f}s | {s['title']}")


if __name__ == "__main__":
    main()
