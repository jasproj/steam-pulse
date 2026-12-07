#!/usr/bin/env python3
"""Gameplay background: pull a game's official Steam store trailer and cut a vertical clip.

clip(appid, seconds, out) -> path or None
- Source: Steam store appdetails "movies" (official publisher trailers on Steam's CDN).
- Output: 1080x1920 H.264, darkened so the chart/captions stay readable, no audio.
- Starts a few seconds in (skips publisher logos), loops/holds if the trailer is short.
- Returns None if the game has no trailer or the download fails (caller falls back to plain bg).
Copyright note: trailers are publisher promo material used as background for commentary;
Content ID claims are possible. Keep it background, never the whole point of the video.
"""
import json
import os
import subprocess
import urllib.request

UA = "steam-pulse/1.0 (+https://github.com/jasproj/steam-pulse)"
SKIP = float(os.environ.get("TRAILER_SKIP_S", "18"))  # skip logo/title cards at the start of trailers


def trailer_url(appid):
    url = f"https://store.steampowered.com/api/appdetails?appids={appid}&l=english"
    try:
        req = urllib.request.Request(url, headers={"User-Agent": UA})
        with urllib.request.urlopen(req, timeout=20) as r:
            d = json.load(r)[str(appid)]
    except Exception as e:  # noqa: BLE001
        print(f"WARN trailer lookup {appid}: {e}")
        return None
    if not d.get("success"):
        return None
    movies = d["data"].get("movies") or []
    movies.sort(key=lambda m: not m.get("highlight", False))
    for m in movies:
        for key in ("mp4", "webm"):
            v = m.get(key) or {}
            if v.get("max") or v.get("480"):
                return v.get("max") or v.get("480")
        for key in ("hls_h264", "dash_h264", "dash_av1"):
            if m.get(key):
                return m[key]
    return None


def clip(appid, seconds, out, brightness=-0.08):
    src = trailer_url(appid)
    if not src:
        print(f"no trailer for {appid}")
        return None
    os.makedirs(os.path.dirname(out) or ".", exist_ok=True)
    vf = ("scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,"
          f"eq=brightness={brightness}:saturation=1.15,fps=24,"
          "drawbox=x=0:y=0:w=iw:h=ih:color=black@0.32:t=fill,"
          "drawbox=x=0:y=230:w=iw:h=1420:color=black@0.42:t=fill,"  # extra dim behind headers+chart: trailer text/HUD was fighting our text
          f"tpad=stop_mode=clone:stop_duration={seconds}")
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-ss", str(SKIP), "-i", src, "-t", f"{seconds:.2f}",
           "-an", "-vf", vf, "-c:v", "libx264", "-preset", "veryfast", "-crf", "22", "-pix_fmt", "yuv420p", out]
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=180)
    if r.returncode != 0 or not os.path.exists(out):
        print(f"WARN clip {appid}: {r.stderr[-300:]}")
        return None
    return out


def clips_concat(appids, seconds, out):
    """Split the duration across several games' trailers (h2h / race)."""
    part = seconds / len(appids)
    parts = [p for i, a in enumerate(appids) if (p := clip(a, part + 0.1, f"{out}.{i}.mp4"))]
    if not parts:
        return None
    if len(parts) == 1:
        return clip(appids[0], seconds, out)
    lst = f"{out}.txt"
    with open(lst, "w") as f:
        f.writelines(f"file '{os.path.abspath(p)}'\n" for p in parts)
    r = subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", lst,
                        "-t", f"{seconds:.2f}", "-c", "copy", out], capture_output=True, text=True)
    return out if r.returncode == 0 else None
