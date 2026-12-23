#!/usr/bin/env python3
"""Pick today's Short: format + subject, from the logged data.

Rules
- Score every candidate story; take the best one whose format != yesterday's.
- Every format must appear at least once per 7 posts (forced if overdue).
- Never repeat the same game within 3 days.
History lives in posted.json: [{"date","format","appids"}].

Usage: python script/pick.py [--days 14]  -> prints JSON plan
"""
import argparse
import json
import os
import sys
from datetime import datetime, timezone

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "render"))
from chart import load_series  # noqa: E402

HIST = os.path.join(ROOT, "posted.json")
FORMATS = ("line", "ghost", "h2h", "race")
BIG = int(os.environ.get("BIG_GAME", "50000"))  # Dec 23 reset: only games with a real fanbase
NOT_GAMES = {431960, 3419430}  # Wallpaper Engine, Bongo Cat (idle app): not games people argue about
COOLDOWN_DAYS = 7
DATA_START = "2026-12-08"  # first full-coverage day; earlier days had gaps and suspect jumps
MIN_SPAN_DAYS = float(os.environ.get("MIN_SPAN_DAYS", "3"))  # no story until a game has this much history


def history():
    return json.load(open(HIST)) if os.path.exists(HIST) else []


FANS = int(os.environ.get("MIN_REVIEWS", "150000"))
REVIEWS = os.path.join(ROOT, "reviews.json")


def fanbase(appid):
    """Total Steam reviews (cached). Our proxy for 'people know and argue about this game'.
    Dec 23: player count alone let 'Drunken Goddess Reflux' and Bongo Cat through."""
    import urllib.request
    cache = json.load(open(REVIEWS)) if os.path.exists(REVIEWS) else {}
    if str(appid) in cache:
        return cache[str(appid)]
    try:
        import time
        url = f"https://store.steampowered.com/api/appdetails?appids={appid}&filters=recommendations"
        n = None
        for i in range(3):  # same store API that names already use; rate-limited, so retry
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 steam-pulse"})
            with urllib.request.urlopen(req, timeout=20) as r:
                raw = r.read()
            if raw.strip():
                d = json.loads(raw).get(str(appid), {})
                n = (d.get("data") or {}).get("recommendations", {}).get("total", 0) if d.get("success") else 0
                break
            time.sleep(2 + 2 * i)
        if n is None:
            raise ValueError("empty response")
    except Exception as e:  # noqa: BLE001
        print(f"WARN reviews {appid}: {e}")
        return 0  # unknown = not eligible
    cache[str(appid)] = n
    json.dump(cache, open(REVIEWS, "w"), indent=1, sort_keys=True)
    return n


def daily_peaks(xs, ys, min_hours=20):
    """{date: peak} only for UTC days with >= min_hours readings (partial days made fake 3,900% surges)."""
    from collections import defaultdict
    d, n = defaultdict(int), defaultdict(int)
    for x, y in zip(xs, ys):
        k = x.strftime("%Y-%m-%d")
        d[k] = max(d[k], y)
        n[k] += 1
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    return {k: d[k] for k in sorted(d) if n[k] >= min_hours and k != today}


def candidates(days):
    tracked = json.load(open(os.path.join(ROOT, "tracked.json")))
    peaks = {}
    for k in tracked:
        if int(k) in NOT_GAMES:
            continue
        xs, ys = load_series(int(k), days)
        dp = {k: v for k, v in daily_peaks(xs, ys).items() if k >= DATA_START}
        vals = list(dp.values())
        if any(b > 3 * a or a > 3 * b for a, b in zip(vals, vals[1:])):
            continue  # 3x day-over-day jump: suspect data (Dec 5-6 showed many unrelated games x10). Skip, don't publish.
        if len(dp) >= MIN_SPAN_DAYS and max(dp.values()) >= BIG and fanbase(int(k)) >= FANS:
            peaks[int(k)] = dp
    out = []
    for a, dp in peaks.items():
        v = list(dp.values())
        first, last, peak = v[0], v[-1], max(v)
        drop = (peak - last) / peak
        rise = (last - first) / first
        if drop >= 0.6:
            out.append({"format": "ghost", "appids": [a], "score": drop * 100})
        if drop >= 0.4:
            out.append({"format": "line", "appids": [a], "score": drop * 90})
        if rise >= 0.5 and last >= BIG:
            out.append({"format": "line", "appids": [a], "score": min(rise, 3) * 40})
    # h2h: two big games whose daily-peak order flipped inside the window
    top = sorted(peaks, key=lambda a: list(peaks[a].values())[-1], reverse=True)[:30]
    for i, a in enumerate(top):
        for b in top[i + 1:]:
            common = [k for k in peaks[a] if k in peaks[b]]
            if len(common) < 3:
                continue
            a0, b0 = peaks[a][common[0]], peaks[b][common[0]]
            a1, b1 = peaks[a][common[-1]], peaks[b][common[-1]]
            if (a0 - b0) * (a1 - b1) < 0 and min(a1, b1) >= BIG and max(a1, b1) >= 1.03 * min(a1, b1):  # a pass by <3% is a tie, not a story
                lead, trail = (a, b) if a1 > b1 else (b, a)
                out.append({"format": "h2h", "appids": [lead, trail], "score": 50 + 10 * min(a1, b1) / max(a1, b1)})
    if len(top) >= 5:
        out.append({"format": "race", "appids": top[:20], "score": 35})
    return sorted(out, key=lambda c: c["score"], reverse=True)


def pick(days):
    h = history()
    cs = candidates(days)
    names = json.load(open(os.path.join(ROOT, "names.json"))) if os.path.exists(os.path.join(ROOT, "names.json")) else {}
    for c in cs[:10]:  # audit trail in the run log
        print("CANDIDATE", c["format"], [(names.get(str(a), a), fanbase(a)) for a in c["appids"][:2]], round(c["score"]))
    last_fmt = h[-1]["format"] if h else None
    cutoff = (datetime.now(timezone.utc).date().toordinal() - COOLDOWN_DAYS)
    recent_games = {a for p in h if datetime.strptime(p["date"], "%Y-%m-%d").toordinal() > cutoff for a in p["appids"]}
    window = [p["format"] for p in h[-6:]]
    overdue = [f for f in FORMATS if len(h) >= 6 and f not in window]
    for c in cs:
        if c["format"] == last_fmt:
            continue
        if overdue and c["format"] not in overdue:
            continue
        if c["format"] != "race" and recent_games & set(c["appids"]):
            continue
        return c
    raise SystemExit("no eligible story today")


def record(plan):
    h = history()
    h.append({"date": datetime.now(timezone.utc).strftime("%Y-%m-%d"), "format": plan["format"], "appids": plan["appids"]})
    with open(HIST, "w") as f:
        json.dump(h, f, indent=1)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--days", type=int, default=14)
    print(json.dumps(pick(p.parse_args().days)))
