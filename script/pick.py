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
MIN_SPAN_DAYS = float(os.environ.get("MIN_SPAN_DAYS", "3"))  # no story until a game has this much history


def history():
    return json.load(open(HIST)) if os.path.exists(HIST) else []


def candidates(days):
    tracked = json.load(open(os.path.join(ROOT, "tracked.json")))
    series = {}
    for k in tracked:
        xs, ys = load_series(int(k), days)
        if len(xs) >= 24 and max(ys) >= 2000:  # ignore tiny games
            series[int(k)] = (xs, ys)
    out = []
    def p24(xs, ys, end):
        ref = xs[-1] if end else xs[0]
        return max(y for x, y in zip(xs, ys) if abs((x - ref).total_seconds()) < 86400)

    span_ok = {a: (s[0][-1] - s[0][0]).total_seconds() >= MIN_SPAN_DAYS * 86400 for a, s in series.items()}
    series = {a: s for a, s in series.items() if span_ok[a]}
    for a, (xs, ys) in series.items():
        # daily peaks, not hours (daily cycle alone is 40-60%)
        peak, last, first = max(ys), p24(xs, ys, True), p24(xs, ys, False)
        drop = (peak - last) / peak
        rise = (last - first) / first if first else 0
        if drop >= 0.6:
            out.append({"format": "ghost", "appids": [a], "score": drop * 100})
        if drop >= 0.4:
            out.append({"format": "line", "appids": [a], "score": drop * 90})
        if rise >= 0.5:
            out.append({"format": "line", "appids": [a], "score": min(rise, 3) * 40})
    # h2h: a pair whose order flipped inside the window ("X just passed Y")
    top = sorted(series, key=lambda a: p24(*series[a], True), reverse=True)[:40]
    for i, a in enumerate(top):
        for b in top[i + 1:]:
            ya0, yb0 = p24(*series[a], False), p24(*series[b], False)
            ya1, yb1 = p24(*series[a], True), p24(*series[b], True)
            if (ya0 - yb0) * (ya1 - yb1) < 0:
                lead, trail = (a, b) if ya1 > yb1 else (b, a)
                out.append({"format": "h2h", "appids": [lead, trail], "score": 50 + 10 * min(ya1, yb1) / max(ya1, yb1)})
    if len(top) >= 5:
        out.append({"format": "race", "appids": top[:20], "score": 35})
    return sorted(out, key=lambda c: c["score"], reverse=True)


def pick(days):
    h = history()
    last_fmt = h[-1]["format"] if h else None
    recent_games = {a for p in h[-3:] for a in p["appids"]} if h else set()
    window = [p["format"] for p in h[-6:]]
    overdue = [f for f in FORMATS if len(h) >= 6 and f not in window]
    for c in candidates(days):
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
