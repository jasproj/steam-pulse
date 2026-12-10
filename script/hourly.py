#!/usr/bin/env python3
"""Hourly-snapshot stories (panel round 3). Everything is stated AT a snapshot time in ET,
never "now", never a cause, never a region.

- coverage(): hours present per UTC day (missing hours -> no daily-peak claims)
- duels(): pairs of top games that swap order between adjacent hourly snapshots
    PHOTO FINISH  : latest flip margin < 5,000 (or <1%) -> "photo finish", never a "win"
    8 AM TAKEOVER : a game takes a top-3 rank at a morning snapshot (6-9 AM ET) and loses it within 3 h
"""
import csv
import glob
import os
from collections import defaultdict
from datetime import datetime, timedelta, timezone

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.environ.get("DATA_DIR") or os.path.join(ROOT, "data")
ET = timezone(timedelta(hours=-5))  # EST (Dec-Mar). DST months would need -4.
PHOTO_GAP = 5000
MIN_PLAYERS = 50_000


def load(days=8):
    """{ts(datetime UTC): {appid:int -> players}} for the last `days` days of CSVs."""
    snap = defaultdict(dict)
    files = sorted(glob.glob(os.path.join(DATA, "*", "*", "*.csv")))[-days:]
    for f in files:
        for r in csv.DictReader(open(f)):
            try:
                ts = datetime.strptime(r["ts_utc"][:13], "%Y-%m-%dT%H").replace(tzinfo=timezone.utc)
                snap[ts][int(r["appid"])] = int(r["players"])
            except (ValueError, KeyError):
                continue
    return dict(sorted(snap.items()))


def coverage(snap):
    """{'YYYY-MM-DD' (UTC): hours_present}."""
    c = defaultdict(int)
    for ts in snap:
        c[ts.strftime("%Y-%m-%d")] += 1
    return dict(c)


def et(ts):
    return ts.astimezone(ET)


def et_label(ts):
    t = et(ts)
    return f"{t.strftime('%b')} {t.day}, {t.strftime('%I').lstrip('0')} {t.strftime('%p')} ET"


def adjacent(snap):
    """Consecutive snapshot pairs exactly 1 h apart (a gap means we don't know what happened)."""
    ts = list(snap)
    return [(a, b) for a, b in zip(ts, ts[1:]) if (b - a) == timedelta(hours=1)]


def flips(snap, x, y):
    """Every adjacent-hour lead change between x and y: [(t_before, t_after, leader_after)]."""
    out = []
    for a, b in adjacent(snap):
        if not all(k in snap[a] and k in snap[b] for k in (x, y)):
            continue
        la = x if snap[a][x] > snap[a][y] else y
        lb = x if snap[b][x] > snap[b][y] else y
        if la != lb:
            out.append((a, b, lb))
    return out


def top(snap, ts, n=12):
    return sorted(snap[ts], key=snap[ts].get, reverse=True)[:n]


def duels(snap, min_flips=4):
    """Candidate rivalries in the current top 12: pairs with >= min_flips lead changes in the window."""
    last = list(snap)[-1]
    games = [g for g in top(snap, last) if snap[last][g] >= MIN_PLAYERS]
    res = []
    for i, x in enumerate(games):
        for y in games[i + 1:]:
            fl = flips(snap, x, y)
            if len(fl) >= min_flips:
                res.append({"pair": (x, y), "flips": fl})
    return res


def habit(snap, x, y, hour_et):
    """Who led at this ET hour on each day we have it: [(date, leader, margin)]."""
    out = []
    for ts, v in snap.items():
        if et(ts).hour == hour_et and x in v and y in v:
            out.append((et(ts).date(), x if v[x] > v[y] else y, abs(v[x] - v[y])))
    return out


def story(snap, duel):
    """Latest flip of a rivalry -> facts for a Short + the call. None if nothing usable."""
    x, y = duel["pair"]
    b0, b1, leader = duel["flips"][-1]           # latest lead change: b0 (before) -> b1 (after)
    trailer = y if leader == x else x
    # the earlier snapshot to contrast with: the previous flip's "after" hour if same ET day, else b0
    prev = [f for f in duel["flips"][:-1] if et(f[1]).date() == et(b1).date()]
    t0 = prev[-1][1] if prev else b0
    v0, v1 = snap[t0], snap[b1]
    gap1 = v1[leader] - v1[trailer]
    gap0 = v0[trailer] - v0[leader]
    days = (list(snap)[-1] - list(snap)[0]).days + 1
    hist = habit(snap, x, y, et(b1).hour)
    usual = max((x, y), key=lambda g: sum(1 for _, l, _ in hist if l == g))
    usual_n = sum(1 for _, l, _ in hist if l == usual)
    kind = "photo" if gap1 < PHOTO_GAP or gap1 < 0.01 * v1[leader] else "takeover"
    return {
        "kind": kind, "leader": leader, "trailer": trailer,
        "t0": t0, "t1": b1, "v0": {leader: v0[leader], trailer: v0[trailer]},
        "v1": {leader: v1[leader], trailer: v1[trailer]}, "gap0": gap0, "gap1": gap1,
        "flips": len(duel["flips"]), "days": days,
        "call_leader": usual, "call_hour_et": et(b1).hour, "habit": f"{usual_n} of {len(hist)}",
    }


def rank_of(snap, ts, appid):
    return top(snap, ts, 300).index(appid) + 1


def build(snap, st, name, opener=None, call_id="C-001", rec="CALLS 0-0", now=None):
    """Script + metadata for a duel Short. Every number is from a snapshot; no causes; times in ET."""
    L, T = st["leader"], st["trailer"]
    nL, nT = name(L), name(T)
    st["t0_label"], st["t1_label"] = et_label(st["t0"]), et_label(st["t1"])
    h1, h0 = et(st["t1"]).strftime("%I").lstrip("0"), et(st["t0"]).strftime("%I").lstrip("0")
    ap = " ".join(et(st["t1"]).strftime("%p"))  # "A M" so the voice says it right
    hrs = round((st["t1"] - st["t0"]).total_seconds() / 3600)
    rL = rank_of(snap, st["t1"], L)
    for_rank = f" for number {rL} on Steam" if rL <= 3 else ""
    # the call: tomorrow at the same ET hour, the usual leader at that hour stays ahead
    now = now or datetime.now(timezone.utc)
    day = (now.astimezone(ET) + timedelta(days=1)).date()
    dl_et = datetime(day.year, day.month, day.day, st["call_hour_et"], tzinfo=ET)
    CL = st["call_leader"]
    CT = T if CL == L else L
    call_text = f"{name(CL)} leads {name(CT)} at {dl_et.strftime('%I %p').lstrip('0')} ET on {dl_et.strftime('%b')} {dl_et.day}"
    vo = []
    if opener:
        vo.append(opener)
    if st["kind"] == "photo":
        vo.append(f"{st['gap1']:,} players. At {h1} {ap} Eastern, {nL} led {nT}{for_rank}, {st['v1'][L]:,} to {st['v1'][T]:,}.")
        vo.append(f"{hrs} hours earlier, {nT} was ahead by {st['gap0']:,}.")
        vo.append("That's a photo finish, not a win.")
    else:
        vo.append(f"{nL} took back the lead{for_rank}. At {h1} {ap} Eastern: {st['v1'][L]:,} to {st['v1'][T]:,}.")
        vo.append(f"{hrs} hour{'s' if hrs > 1 else ''} earlier, {nT} was ahead by {st['gap0']:,}.")
        vo.append("Hourly snapshots, not daily peaks.")
    vo.append(f"These two swapped the lead {st['flips']} times in {st['days']} days.")
    vo.append(f"My call: {name(CL)} leads at {dl_et.strftime('%I').lstrip('0')} {" ".join(dl_et.strftime('%p'))} Eastern tomorrow. Subscribe for the result.")
    vo = " ".join(vo)
    for bad in ("because", "now ", "dead", "crash", "asia", "europe", "region"):
        assert bad not in vo.lower(), f"QA gate: '{bad}' in script"
    seg = "PHOTO FINISH" if st["kind"] == "photo" else "8 AM TAKEOVER"
    if st["kind"] == "photo":
        title = f"{nL} led {nT} by {st['gap1']:,} players on Steam"
        hook = [f"{st['gap1']:,} PLAYERS", "APART"]
    else:
        title = f"{nL} took the lead back from {nT} in {hrs} hour{'s' if hrs > 1 else ''}"
        hook = [nL[:18].upper(), "TOOK IT BACK"]
    if len(title) > 70:
        title = f"{nL[:20]} vs {nT[:20]}: {st['gap1']:,} players apart"
    window = f"{et(st['t0']).strftime('%b')} {et(st['t0']).day} · {h0}–{h1} {et(st['t1']).strftime('%p')} ET"
    footer = f"STEAM ONLY · concurrent players · hourly snapshots · {window}"
    desc = (f"Steam concurrent players, hourly snapshots (Steam only).\n"
            f"{st['t0_label']}: {nT} {st['v0'][T]:,} vs {nL} {st['v0'][L]:,}\n"
            f"{st['t1_label']}: {nL} {st['v1'][L]:,} vs {nT} {st['v1'][T]:,}\n"
            f"Lead changes in our data: {st['flips']} in {st['days']} days. At {h1} {et(st['t1']).strftime('%p')} ET, "
            f"{name(CL)} led on {st['habit']} days.\n\n"
            f"{call_id}: {call_text}. Graded on that hourly snapshot. Missing data = void. Record: {rec}.\n\n"
            "Narration: AI voice. Charts and calls: Steam Pulse. Footage: official Steam store trailers. Not affiliated with Valve.")
    pinned = (f"{call_id}: {call_text}. Graded on that hourly Steam snapshot; missing data = void. "
              f"Record: {rec}. Your pick: {name(CL)} or {name(CT)}?")
    return {"vo": vo, "card": seg, "title": title[:95], "description": desc, "hook": hook, "seg": seg,
            "footer": footer, "pinned": pinned,
            "call": {"id": call_id, "leader": CL, "trailer": CT, "deadline": dl_et.astimezone(timezone.utc),
                     "text": call_text, "line1": f"{name(CL)[:22]}", "line2": f"leads {dl_et.strftime('%b')} {dl_et.day} · {dl_et.strftime('%I %p').lstrip('0')} ET"},
            "facts": {k: (v.isoformat() if isinstance(v, datetime) else v) for k, v in st.items() if k not in ("v0", "v1")}}
