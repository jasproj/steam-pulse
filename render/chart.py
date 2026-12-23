import re
#!/usr/bin/env python3
"""Render a vertical (1080x1920) animated player-count chart for one Steam app.

Usage:
  python render/chart.py --appid 730 [--days 14] [--headline "..."] [--out out/730.mp4] [--png]

Reads data/YYYY/MM/DD.csv (ts_utc,appid,players). Game names come from the
Steam store appdetails endpoint, cached in names.json. Output: MP4 (H.264) and,
with --png, a still of the final frame for QA.
"""
import argparse
import csv
import glob
import json
import os
import urllib.request
from datetime import datetime, timedelta, timezone

import matplotlib

matplotlib.use("Agg")
import matplotlib.dates as mdates  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib import animation  # noqa: E402
from matplotlib import patheffects  # noqa: E402


def outline(fig):
    """Black stroke on all text so it reads over gameplay footage."""
    fx = [patheffects.withStroke(linewidth=5, foreground="black")]
    for t in fig.texts:
        t.set_path_effects(fx)
    for ax in fig.axes:
        for t in ax.texts + ax.get_xticklabels() + ax.get_yticklabels():
            t.set_path_effects(fx)

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NAMES = os.path.join(ROOT, "names.json")
W, H, DPI, FPS, SECONDS = 1080, 1920, 120, 24, 8
# Layout keeps text and chart clear of the Shorts UI (bottom ~20%, right action column).
BG, FG, MUTED, LINE, ACCENT = "#0d1117", "#f0f6fc", "#8b949e", "#58a6ff", "#ff6b6b"
UA = "steam-pulse/1.0 (+https://github.com/jasproj/steam-pulse)"


SHORT = {"PUBG: BATTLEGROUNDS": "PUBG", "Grand Theft Auto V Enhanced": "GTA V", "Grand Theft Auto V Legacy": "GTA V",
         "Counter-Strike 2": "Counter-Strike 2", "Tom Clancy's Rainbow Six Siege": "Rainbow Six Siege",
         "Call of Duty®": "Call of Duty", "Hollow Knight: Silksong": "Silksong"}


def clean_name(n):
    """Display name: no ™/®, known long names shortened, never cut mid-word."""
    n = re.sub(r"[™®©]", "", n).strip()
    n = SHORT.get(n, n)
    n = re.sub(r"^Tom Clancy.s ", "", n)
    if len(n) > 24:  # cut at a word boundary / before a subtitle
        n = n.split(":")[0].strip()
        if len(n) > 24:
            n = n[:24].rsplit(" ", 1)[0]
    return n


def game_name(appid):
    return clean_name(_raw_name(appid))


def _raw_name(appid):
    names = json.load(open(NAMES)) if os.path.exists(NAMES) else {}
    if str(appid) in names:
        return names[str(appid)]
    import time
    url = f"https://store.steampowered.com/api/appdetails?appids={appid}&filters=basic"
    for i in range(4):  # store API rate-limits; retry before giving up
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=20) as r:
                d = json.load(r)[str(appid)]
            if d.get("success"):
                names[str(appid)] = d["data"]["name"]
                with open(NAMES, "w") as f:
                    json.dump(names, f, indent=1, sort_keys=True)
                return names[str(appid)]
            break
        except Exception as e:  # noqa: BLE001
            print(f"WARN name lookup {appid} try {i+1}: {e}")
            time.sleep(3 * (i + 1))
    return f"App {appid}"


DATA_START = "2026-12-08"  # first full-coverage day


def day_peaks(xs, ys, min_hours=20):
    """[(date, peak)] for complete UTC days only (>= min_hours readings, not today, >= DATA_START).
    Every claim, counter and label uses these so the screen can't contradict the script."""
    from collections import defaultdict
    d, n = defaultdict(int), defaultdict(int)
    for x, y in zip(xs, ys):
        k = x.strftime("%Y-%m-%d")
        d[k] = max(d[k], y)
        n[k] += 1
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    return [(k, d[k]) for k in sorted(d) if n[k] >= min_hours and k != today and k >= DATA_START]


def last_peak(xs, ys):
    dp = day_peaks(xs, ys)
    return dp[-1][1] if dp else max(ys)


def load_series(appid, days):
    since = datetime.now(timezone.utc) - timedelta(days=days)
    pts = {}
    for path in sorted(glob.glob(os.path.join(ROOT, "data", "*", "*", "*.csv"))):
        with open(path) as f:
            for row in csv.DictReader(f):
                if row["appid"] != str(appid):
                    continue
                ts = datetime.strptime(row["ts_utc"], "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
                if ts >= since:
                    pts[ts] = int(row["players"])  # dedupes repeated hours (last wins)
    xs = sorted(pts)
    return xs, [pts[x] for x in xs]


def fmt(n):
    return f"{n/1e6:.1f}M" if n >= 1e6 else f"{n/1e3:.1f}K" if n >= 1e4 else f"{n:,}"


def render(appid, days, headline, out, png, seconds=SECONDS):
    xs, ys = load_series(appid, days)
    if len(xs) < 2:
        raise SystemExit(f"not enough data for {appid}: {len(xs)} points")
    name = game_name(appid)
    peak = max(ys)
    peak_i = ys.index(peak)
    last = last_peak(xs, ys)  # yesterday's complete-day peak (matches VO)
    change = (last - peak) / peak * 100 if peak else 0
    if not headline:
        headline = f"Down {abs(change):.0f}% from peak" if change <= -10 else f"{fmt(last)} playing right now"

    plt.rcParams["font.family"] = "DejaVu Sans"
    fig = plt.figure(figsize=(W / DPI, H / DPI), dpi=DPI, facecolor=BG)
    fig.text(0.07, 0.84, name, color=FG, fontsize=30, weight="bold", wrap=True)
    fig.text(0.07, 0.795, headline, color=ACCENT if change <= -10 else LINE, fontsize=24, weight="bold")
    counter = fig.text(0.07, 0.715, "", color=FG, fontsize=60, weight="bold")
    sub = fig.text(0.07, 0.69, "players on Steam", color=MUTED, fontsize=16)
    fig.text(0.07, 0.165, "Source: Steam concurrent players (official API), hourly, UTC",
             color=MUTED, fontsize=11)

    ax = fig.add_axes([0.10, 0.20, 0.74, 0.40], facecolor=BG)
    ax.set_xlim(xs[0], xs[-1])
    ax.set_ylim(0, peak * 1.12)
    for s in ax.spines.values():
        s.set_visible(False)
    ax.tick_params(colors=MUTED, labelsize=11, length=0)
    ax.grid(axis="y", color="#21262d", linewidth=1)
    ax.yaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: fmt(int(v))))
    ax.xaxis.set_major_locator(mdates.AutoDateLocator(maxticks=5))
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%b %d"))
    (line,) = ax.plot([], [], color=LINE, linewidth=4, solid_capstyle="round")
    dot = ax.scatter([], [], s=140, color=LINE, zorder=3)
    peak_mark = ax.annotate("", xy=(xs[peak_i], peak), xytext=(0, 18), textcoords="offset points",
                            ha="center", color=FG, fontsize=13, weight="bold")

    frames = int(FPS * seconds)
    draw_frames = int(frames * 0.5)  # draw in first half so the counter matches the VO when it states the current number

    def update(f):
        n = max(2, min(len(xs), int(len(xs) * min(1, (f + 1) / draw_frames))))
        line.set_data(xs[:n], ys[:n])
        dot.set_offsets([[mdates.date2num(xs[n - 1]), ys[n - 1]]])
        done = n >= len(xs)
        counter.set_text(fmt(last if done else ys[n - 1]))
        sub.set_text("yesterday's peak on Steam" if done else "players on Steam")
        peak_mark.set_text(f"peak {fmt(peak)}" if n > peak_i else "")
        return line, dot, counter, peak_mark, sub

    os.makedirs(os.path.dirname(out) or ".", exist_ok=True)
    outline(fig)
    anim = animation.FuncAnimation(fig, update, frames=frames, blit=False)
    anim.save(out, writer=animation.FFMpegWriter(fps=FPS, codec="libx264",
              extra_args=["-pix_fmt", "yuv420p", "-preset", "veryfast", "-crf", "20"]), dpi=DPI)
    if png:
        update(frames - 1)
        fig.savefig(out.rsplit(".", 1)[0] + ".png", dpi=DPI, facecolor=BG)
    plt.close(fig)
    print(f"{out}: {name} | {len(xs)} pts | peak {peak} | last {last} | {change:+.1f}%")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--appid", required=True, type=int)
    p.add_argument("--days", type=int, default=14)
    p.add_argument("--headline", default="")
    p.add_argument("--out", default="")
    p.add_argument("--png", action="store_true")
    p.add_argument("--seconds", type=float, default=SECONDS)
    a = p.parse_args()
    render(a.appid, a.days, a.headline, a.out or f"out/{a.appid}.mp4", a.png, a.seconds)
