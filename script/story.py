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
from chart import day_peaks, fmt, game_name, load_series  # noqa: E402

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
    # Compare daily peaks, not single hours: every game swings 40-60% between its daily high and low,
    # so hour-vs-hour comparisons would invent "crashes". first/last = peak of first/last 24h.
    now = xs[-1]
    dp = day_peaks(xs, ys)
    if len(dp) < 3:
        raise SystemExit(f"need >=3 complete days for {appid}")
    first, last = dp[0][1], dp[-1][1]
    peak = max(v for _, v in dp)
    pi = ys.index(peak)
    return {
        "appid": appid, "name": game_name(appid), "peak": peak, "last": last, "first": first,
        "low": min(ys), "peak_ts": xs[pi].strftime("%Y-%m-%dT%H:00Z"), "last_ts": now.strftime("%Y-%m-%dT%H:00Z"),
        "days_since_peak": max(1, round((now - xs[pi]).total_seconds() / 86400)),
        "now_players": ys[-1],
        "window_days": len(dp) - 1,
        "change_from_peak_pct": round((last - peak) / peak * 100, 1) if peak else 0.0,
        "change_window_pct": round((last - first) / first * 100, 1) if first else 0.0,
        "points": len(xs),
    }


def ending(question, game):
    """Debate question (comments), share prompt (#12), follow CTA (#18)."""
    return f" {question} Send this to someone who plays {game}. Follow for daily Steam numbers."


def build(f):
    n, d = f["name"], f["days_since_peak"]
    drop = abs(f["change_from_peak_pct"])
    if f["change_from_peak_pct"] <= -40:
        kind = "crash"
        hook = f"{n} lost {drop:.0f}% of its players in {d} days"
        card = f"-{drop:.0f}% in {d} days"
        vo = (f"{n} peaked at {spoken(f['peak'])} players on Steam {d} days ago. "
              f"Yesterday's peak? {spoken(f['last'])}. "
              f"That's {drop:.0f} percent gone." + ending("Comeback, or is it over?", n))
    elif f["change_window_pct"] >= 50:
        kind = "surge"
        up = f["change_window_pct"]
        hook = f"{n} is up {up:.0f}% in {f['window_days']} days"
        card = f"+{up:.0f}% in {f['window_days']} days"
        vo = (f"{f['window_days']} days ago, {n} peaked at {spoken(f['first'])} players on Steam. "
              f"Today it peaked at {spoken(f['last'])}. That's up {up:.0f} percent. "
              "" + ending("Hype, or here to stay?", n))
    else:
        kind = "steady"
        hook = f"{n}: {fmt(f['last'])} players today"
        card = f"Peak {fmt(f['peak'])} in {f['window_days']} days"
        vo = (f"{n} peaked at {spoken(f['last'])} players on Steam today. "
              f"Its peak in the last {f['window_days']} days was {spoken(f['peak'])}. "
              "" + ending("Underrated, or overrated?", n))
    _gate(hook, vo)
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


def _gate(*texts):
    import re
    for t in texts:
        if re.search(r"\bApp \d+", t):
            raise SystemExit("QA: a game name failed to load (\"App <id>\"); not making this Short")
        for w in BANNED:
            if w in t.lower():
                raise SystemExit(f"QA: banned phrase '{w}' in script")


def build_plan(plan, days):
    """Script for any format from pick.py. 'line' reuses build()."""
    fmt_, ids = plan["format"], plan["appids"]
    if fmt_ == "line":
        return build(facts(ids[0], days))
    if fmt_ == "ghost":
        f = facts(ids[0], days)
        drop = abs(f["change_from_peak_pct"])
        hook = f"{f['name']} went from {fmt(f['peak'])} to {fmt(f['last'])} players"
        card = f"{drop:.0f}% gone"
        vo = (f"{spoken(f['peak'])} players. That was {f['name']} on Steam {f['days_since_peak']} days ago. "
              f"Yesterday's peak? {spoken(f['last'])}." + ending("Dead, or just resting?", f['name']))
        F = f
    elif fmt_ == "h2h":
        a, b = facts(ids[0], days), facts(ids[1], days)
        if not (a["last"] > b["last"] and a["first"] < b["first"]):  # fact-check: claim must match the numbers
            raise SystemExit(f"h2h claim fails: {a['name']} {a['first']}->{a['last']} vs {b['name']} {b['first']}->{b['last']}")
        hook = f"{a['name']} just passed {b['name']} on Steam"
        card = f"Lead changed in {a['window_days']} days"
        vo = (f"{a['window_days']} days ago, {b['name']} had more players on Steam than {a['name']}. "
              f"Not anymore. Yesterday's peaks: {spoken(a['last']) if spoken(a['last']) != spoken(b['last']) else f'{a[chr(108)+chr(97)+chr(115)+chr(116)]:,}'} to {spoken(b['last']) if spoken(a['last']) != spoken(b['last']) else f'{b[chr(108)+chr(97)+chr(115)+chr(116)]:,}'}. "
              "" + ending("Which side are you on?", a['name'] + " or " + b['name']))
        F = {"a": a, "b": b, "appid": a["appid"], "last_ts": a["last_ts"]}
    elif fmt_ == "race":
        fs = [facts(x, days) for x in ids[:8]]
        fs.sort(key=lambda f: f["peak"], reverse=True)
        lead = fs[0]
        hook = f"The most played games on Steam this week"
        card = f"Last {lead['window_days']} days"
        vo = (f"The most played games on Steam over the last {lead['window_days']} days. "
              f"Number one: {lead['name']}, peaking at {spoken(lead['peak'])} players. "
              f"Number two: {fs[1]['name']}." + ending("Who's missing from this list?", lead['name']))
        F = {"top": [{"appid": f["appid"], "name": f["name"], "peak": f["peak"]} for f in fs], "last_ts": lead["last_ts"]}
    else:
        raise SystemExit(f"unknown format {fmt_}")
    _gate(hook, vo)
    return {"kind": fmt_, "hook": hook, "card": card, "vo": vo,
            "title": f"{hook} #shorts #steam #gaming",
            "description": ("Steam concurrent players, logged hourly from the official Steam API. "
                            f"Data through {F['last_ts']} UTC. Counts are Steam only, not other platforms."),
            "facts": F, "made": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%MZ")}


def build_snapshot(rank, counts, ts):
    from chart import game_name
    n = [game_name(a) for a in rank[:3]]
    from datetime import timedelta
    et = ts - timedelta(hours=5)  # EST (Dec: no DST)
    when = et.strftime("%b %-d, %-I%p ET").replace("AM", "am").replace("PM", "pm")
    hook = "The most played games on Steam right now"
    vo = (f"These are the most played games on Steam right now. "
          f"Number one: {n[0]}, with {spoken(counts[rank[0]])} players online. "
          f"Number two: {n[1]}, with {spoken(counts[rank[1]])}. "
          f"Number three: {n[2]}, with {spoken(counts[rank[2]])}." + ending("Who's missing from this list?", n[0]))
    _gate(hook, vo)
    return {"kind": "snapshot", "hook": hook, "card": f"Live count · {when}", "vo": vo,
            "title": f"Most played games on Steam right now ({et.strftime('%b %-d')}) #shorts #steam #gaming",
            "description": (f"Steam concurrent players at {when}, from the official Steam API. "
                            "Counts are Steam only, not other platforms."),
            "facts": {"top": [{"appid": a, "name": game_name(a), "players": counts[a]} for a in rank],
                      "last_ts": ts.strftime("%Y-%m-%dT%H:00Z")},
            "made": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%MZ")}
