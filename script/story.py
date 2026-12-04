#!/usr/bin/env python3
"""Turn logged numbers into a Short script. Template-based on purpose: every
number spoken comes straight from the data, and no sentence claims a cause.

Usage: python script/story.py --appid 730 [--days 14]  -> prints JSON
"""
import argparse
import json
import os
import sys
from datetime import datetime, timezone

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "render"))
from chart import fmt, game_name, load_series  # noqa: E402

BANNED = ("scam", "lied", "fraud", "dead game", "because")  # QA gate: no intent/causal claims


def spoken(n):
    if n >= 1_000_000:
        return f"{n/1e6:.1f} million".replace(".0 ", " ")
    if n >= 10_000:
        return f"{round(n/1000):,} thousand"
    return f"{n:,}"


def facts(appid, days):
    xs, ys = load_series(appid, days)
    if len(xs) < 24:
        raise SystemExit(f"need >=24 hourly points for {appid}, have {len(xs)}")
    peak = max(ys)
    pi = ys.index(peak)
    first, last = ys[0], ys[-1]
    now = xs[-1]
    return {
        "appid": appid, "name": game_name(appid), "peak": peak, "last": last, "first": first,
        "low": min(ys), "peak_ts": xs[pi].strftime("%Y-%m-%dT%H:00Z"), "last_ts": now.strftime("%Y-%m-%dT%H:00Z"),
        "days_since_peak": max(1, round((now - xs[pi]).total_seconds() / 86400)),
        "window_days": max(1, round((now - xs[0]).total_seconds() / 86400)),
        "change_from_peak_pct": round((last - peak) / peak * 100, 1) if peak else 0.0,
        "change_window_pct": round((last - first) / first * 100, 1) if first else 0.0,
        "points": len(xs),
    }


def build(f):
    n, d = f["name"], f["days_since_peak"]
    drop = abs(f["change_from_peak_pct"])
    if f["change_from_peak_pct"] <= -40:
        kind = "crash"
        hook = f"{n} lost {drop:.0f}% of its players in {d} days"
        card = f"-{drop:.0f}% in {d} days"
        vo = (f"{n} peaked at {spoken(f['peak'])} players on Steam {d} days ago. "
              f"Right now? {spoken(f['last'])}. That's {drop:.0f} percent gone. "
              f"Comeback, or is this the new normal? Tell me below.")
    elif f["change_window_pct"] >= 50:
        kind = "surge"
        up = f["change_window_pct"]
        hook = f"{n} is up {up:.0f}% in {f['window_days']} days"
        card = f"+{up:.0f}% in {f['window_days']} days"
        vo = (f"{f['window_days']} days ago, {n} had {spoken(f['first'])} players on Steam. "
              f"Now it has {spoken(f['last'])}. That's up {up:.0f} percent. "
              f"Are you playing it? Tell me below.")
    else:
        kind = "steady"
        hook = f"{n}: {fmt(f['last'])} playing right now"
        card = f"Peak {fmt(f['peak'])} in {f['window_days']} days"
        vo = (f"{n} has {spoken(f['last'])} players on Steam right now. "
              f"Its peak in the last {f['window_days']} days was {spoken(f['peak'])}. "
              f"Is it holding up? Tell me below.")
    for w in BANNED:
        if w in vo.lower() or w in hook.lower():
            raise SystemExit(f"QA: banned phrase '{w}' in script")
    return {
        "kind": kind, "hook": hook, "card": card, "vo": vo,
        "title": f"{hook} #shorts #steam #gaming",
        "description": (f"Steam concurrent players for {n} (app {f['appid']}), logged hourly from the official "
                        f"Steam API. Data through {f['last_ts']} UTC. Counts are Steam only, not other platforms."),
        "facts": f,
        "made": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%MZ"),
    }


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--appid", required=True, type=int)
    p.add_argument("--days", type=int, default=14)
    a = p.parse_args()
    print(json.dumps(build(facts(a.appid, a.days)), indent=1))
