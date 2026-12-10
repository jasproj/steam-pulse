#!/usr/bin/env python3
"""The public call ledger (calls.json). A call is one binary, falsifiable sentence about a future
hourly Steam snapshot. Results: W / L / VOID (missing snapshot). Calls are never edited or deleted.
Record shown as "Calls: W-L" (voids listed separately). Starts at 0-0.
"""
import json
import os
from datetime import datetime, timedelta, timezone

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LEDGER = os.path.join(ROOT, "calls.json")


def load():
    return json.load(open(LEDGER)) if os.path.exists(LEDGER) else []


def save(calls):
    json.dump(calls, open(LEDGER, "w"), indent=1)


def record(calls=None):
    calls = load() if calls is None else calls
    w = sum(c["result"] == "W" for c in calls)
    l = sum(c["result"] == "L" for c in calls)
    return w, l


def record_str(calls=None):
    w, l = record(calls)
    return f"CALLS {w}-{l}"


def new(leader, trailer, deadline_utc, text, made_from):
    """Add an OPEN call: leader > trailer at the hourly snapshot `deadline_utc`. Returns the call."""
    calls = load()
    c = {"id": f"C-{len(calls) + 1:03d}", "leader": leader, "trailer": trailer,
         "deadline_utc": deadline_utc.strftime("%Y-%m-%dT%H:00Z"), "text": text,
         "made_at_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%MZ"),
         "made_from": made_from, "result": "OPEN", "actual": None, "short": None}
    calls.append(c)
    save(calls)
    return c


def attach_short(call_id, video_id):
    calls = load()
    for c in calls:
        if c["id"] == call_id and not c["short"]:
            c["short"] = video_id
    save(calls)


def resolve(snap):
    """Grade every OPEN call whose deadline snapshot has passed. Returns newly resolved calls."""
    calls, done = load(), []
    latest = max(snap) if snap else None
    for c in calls:
        if c["result"] != "OPEN":
            continue
        t = datetime.strptime(c["deadline_utc"], "%Y-%m-%dT%H:00Z").replace(tzinfo=timezone.utc)
        if latest is None or latest < t:
            continue  # not due yet
        v = snap.get(t, {})
        x, y = c["leader"], c["trailer"]
        if x not in v or y not in v:
            if latest >= t + timedelta(hours=3):  # snapshot never arrived
                c["result"], c["actual"] = "VOID", "missing snapshot"
                done.append(c)
            continue
        c["result"] = "W" if v[x] > v[y] else "L"
        c["actual"] = {str(x): v[x], str(y): v[y]}
        done.append(c)
    if done:
        save(calls)
    return done


def next_to_announce():
    """Oldest resolved call not yet announced in a published Short (read-only)."""
    return next((c for c in load() if c["result"] in ("W", "L", "VOID") and not c.get("announced")), None)


def mark_announced(call_id):
    calls = load()
    for c in calls:
        if c["id"] == call_id:
            c["announced"] = True
    save(calls)


def log_published(call, video_id):
    """Called by yt/upload.py after a successful upload: the call becomes public record."""
    calls = load()
    if any(c.get("short") == video_id for c in calls):
        return
    c = {"id": f"C-{len(calls) + 1:03d}", "leader": call["leader"], "trailer": call["trailer"],
         "deadline_utc": call["deadline"], "text": call["text"],
         "made_at_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%MZ"),
         "made_from": call.get("made_from"), "result": "OPEN", "actual": None, "short": video_id}
    if c["id"] != call["id"]:
        print(f"WARNING: call id drift {call['id']} -> {c['id']}")
    calls.append(c)
    save(calls)


def has_open(appid):
    return any(c["result"] == "OPEN" and appid in (c["leader"], c["trailer"]) for c in load())
