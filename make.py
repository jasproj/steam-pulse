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
from story import build, build_plan, build_snapshot, facts  # noqa: E402
from pick import pick, record  # noqa: E402
from formats import latest_counts, palette, render_ghost, render_h2h, render_race, render_snapshot  # noqa: E402
from chart import BG as LINE_BG  # noqa: E402
from footage import clip, clips_concat  # noqa: E402
from tts import voice  # noqa: E402
import calls as ledger  # noqa: E402
import hourly  # noqa: E402
from formats import render_duel  # noqa: E402

NOT_GAMES = {431960}  # Wallpaper Engine etc.: not a game, skip in rivalries

PAGE = 3  # words per caption page
CAP_Y = {"duel": 590, "line": 690, "h2h": 720, "ghost": 960, "race": 590, "snapshot": 590}  # headers start ~17% down, below YouTube's top icons  # px from top, per layout, clear of Shorts UI


def ass_time(t):
    h, m = int(t // 3600), int(t % 3600 // 60)
    return f"{h}:{m:02d}:{t % 60:05.2f}"


ROMAN = {"II": "Two", "III": "Three", "IV": "Four", "V": "Five", "VI": "Six", "VII": "Seven", "VIII": "Eight",
         "IX": "Nine", "X": "Ten", "XI": "Eleven", "XII": "Twelve", "XIV": "Fourteen", "XV": "Fifteen", "XVI": "Sixteen"}


def say(text):
    """Text the voice reads: roman numerals after a name -> words ("GTA V" was read as "veev")."""
    import re
    return re.sub(r"(?<=[A-Za-z0-9] )(XVI|XIV|XV|XII|XI|VIII|VII|VI|IV|IX|III|II|X|V)\b(?![.'-]\w)",
                  lambda m: ROMAN[m.group(1)], text)


def write_ass(words, path, y=650, hook=None, hook_s=2.6, hook_y=900):
    head = ("[Script Info]\nScriptType: v4.00+\nPlayResX: 1080\nPlayResY: 1920\n\n[V4+ Styles]\n"
            "Format: Name, Fontname, Fontsize, PrimaryColour, OutlineColour, BackColour, Bold, BorderStyle, Outline, Shadow, Alignment, MarginV\n"
            "Style: Cap,DejaVu Sans,60,&H00FFFFFF,&H00000000,&H64000000,1,1,5,0,8,0\n"
            "Style: Hook,DejaVu Sans,74,&H00FFFFFF,&H003C3CE8,&H003C3CE8,1,3,16,0,5,0\n\n"
            "[Events]\nFormat: Layer, Start, End, Style, Text\n")
    lines = []
    if hook:  # text hook (#5): big red box, first ~2.6 s; captions start after it
        txt = "\\N".join(hook)
        lines.append(f"Dialogue: 1,{ass_time(0)},{ass_time(hook_s)},Hook,{{\\pos(540,{hook_y})\\fad(0,150)}}{txt}")
        words = [w for w in words if w["s"] >= hook_s - 0.2] or words
    for i in range(0, len(words), PAGE):
        pg = words[i:i + PAGE]
        end = words[i + PAGE]["s"] if i + PAGE < len(words) else pg[-1]["e"] + 0.4
        text = " ".join(w["w"] for w in pg).upper()
        lines.append(f"Dialogue: 0,{ass_time(pg[0]['s'])},{ass_time(end)},Cap,{{\\pos(540,{y})}}{text}")
    with open(path, "w") as f:
        f.write(head + "\n".join(lines) + "\n")


def hook_lines(plan, s):
    """Two-line on-screen text hook for the first seconds."""
    f = s.get("facts", {})
    if plan["format"] == "duel":
        return s["hook"]
    if plan["format"] in ("race", "snapshot"):
        return ["MOST PLAYED", "ON STEAM RIGHT NOW"]
    if plan["format"] == "h2h":
        return [f["a"]["name"].upper(), "JUST PASSED " + f["b"]["name"].upper()]
    return [f.get("name", "").upper(), s["card"].upper()]


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--appid", type=int)
    p.add_argument("--auto", action="store_true", help="pick format+subject from data, record to posted.json")
    p.add_argument("--snapshot", action="store_true", help="'most played right now' from the latest logged hour")
    p.add_argument("--days", type=int, default=14)
    p.add_argument("--fake-voice", action="store_true")
    p.add_argument("--duel", help="force a rivalry, e.g. 440,2868840")
    a = p.parse_args()

    from chart import game_name
    snap = hourly.load()
    for c in ledger.resolve(snap):
        print(f"CALL {c['id']} resolved: {c['result']} {c['actual']}")

    def duel():
        """Best rivalry story: most lead changes, both real games, no open call on either, fresh (<36h)."""
        from datetime import datetime, timezone, timedelta
        ds = hourly.duels(snap)
        if a.duel:
            want = {int(x) for x in a.duel.split(",")}
            ds = [d for d in ds if set(d["pair"]) == want]
        else:
            ds = [d for d in ds if not (set(d["pair"]) & NOT_GAMES)
                  and not any(game_name(x).startswith("App ") for x in d["pair"])
                  and not any(ledger.has_open(x) for x in d["pair"])]
        ds.sort(key=lambda d: (len(d["flips"]), min(snap[list(snap)[-1]].get(x, 0) for x in d["pair"])), reverse=True)
        for d in ds:
            st = hourly.story(snap, d)
            if datetime.now(timezone.utc) - st["t1"] > timedelta(hours=36):
                continue  # stale flip
            prev = ledger.next_to_announce()
            opener = None
            if prev:
                verdict = {"W": "hit", "L": "miss", "VOID": "void, missing data"}[prev["result"]]
                opener = f"Last call, {prev['id'].replace('-', ' ')}: {verdict}."
            cid = f"C-{len(ledger.load()) + 1:03d}"
            b = hourly.build(snap, st, game_name, opener=opener, call_id=cid, rec=ledger.record_str())
            b["announces"] = prev["id"] if prev else None
            return {"format": "duel", "appids": list(d["pair"])}, b, st
        raise SystemExit("no qualifying rivalry")

    def snapshot():
        tracked = [int(k) for k in json.load(open(os.path.join(ROOT, "tracked.json")))]
        counts, ts = latest_counts(tracked)
        from chart import game_name
        rank = [x for x in sorted(counts, key=counts.get, reverse=True)[:20]
                if not game_name(x).startswith("App ")][:8]  # never show an unnamed game
        return {"format": "snapshot", "appids": rank}, build_snapshot(rank, counts, ts)

    st = None
    try:
        if a.duel:
            plan, s, st = duel()
        elif a.snapshot:
            plan, s = snapshot()
        else:
            try:
                if a.auto:  # Dec 23: hourly rivalries paused (15% avg viewed); big-game stories only
                    plan = pick(a.days)
                    s = build_plan(plan, a.days)
                else:
                    plan = {"format": "line", "appids": [a.appid]}
                    s = build_plan(plan, a.days)
            except SystemExit as e:
                if not a.auto:
                    raise
                print(f"no story ({e}); falling back to 'most played right now'")
                plan, s = snapshot()
    except SystemExit as e:  # not enough data: skip quietly, don't fail the run
        print(f"SKIP: {e}")
        return
    out = os.path.join(ROOT, "out", f"{plan['format']}-{plan['appids'][0]}")
    os.makedirs(out, exist_ok=True)
    words = voice(say(s["vo"]), f"{out}/vo.mp3", fake=a.fake_voice)
    dur = words[-1]["e"] + 1.2
    ids, v = plan["appids"], f"{out}/chart.mp4"
    if plan["format"] == "duel":
        def at(word, default):
            for w in words:
                if w["w"].lower().strip(".,:") == word:
                    return w["s"]
            return default
        cues = {"earlier": at("earlier", dur * 0.3), "back": at("these", dur * 0.6), "call": at("call", dur * 0.78)}
        render_duel(st, {x: game_name(x) for x in ids}, s["seg"], s["call"], ledger.record_str(), s["footer"], v, dur, cues)
    elif plan["format"] == "line":
        render(ids[0], a.days, s["card"], v, True, seconds=dur)
    elif plan["format"] == "ghost":
        render_ghost(ids[0], a.days, s["card"], v, dur)
    elif plan["format"] == "h2h":
        render_h2h(ids[0], ids[1], a.days, s["card"], v, dur)
    elif plan["format"] == "snapshot":
        # each bar "types in" when its rank is spoken; the rest roll in after #3
        cue = {}
        for i, w in enumerate(words[:-1]):
            if w["w"].lower().strip(".,:") == "number":
                k = words[i + 1]["w"].lower().strip(".,:")
                cue[{"one": 0, "two": 1, "three": 2}.get(k, -1)] = w["s"]
        reveal = [cue.get(i) for i in range(3)]
        render_snapshot(ids, s["card"], v, dur, reveal=reveal)
    else:
        render_race(ids, a.days, s["card"], v, dur)
    write_ass(words, f"{out}/caps.ass", CAP_Y[plan["format"]], hook_lines(plan, s),
              hook_y=1300 if plan["format"] == "duel" else 900)
    # Gameplay background: official Steam trailer(s) behind the chart (chart bg keyed out).
    fmap = dict(x.split(":") for x in os.environ.get("FOOTAGE_MAP", "").split(",") if ":" in x)  # samples only
    src = [int(fmap.get(str(a), a)) for a in ids]
    bg = (LINE_BG if plan["format"] == "line" else palette()[0]).lstrip("#")
    fp = f"{out}/footage.mp4"
    fp = (clips_concat(src[:2], dur, fp) if plan["format"] in ("h2h", "duel") else clip(src[0], dur, fp))
    enc = ["-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p",
           "-af", "apad", "-c:a", "aac", "-b:a", "160k", "-t", f"{dur:.2f}", f"{out}/final.mp4"]
    if fp:
        fc = (f"[1:v]colorkey=0x{bg}:0.12:0.06[ck];[0:v][ck]overlay=0:0:shortest=0[v];"
              f"[v]ass={out}/caps.ass[o]")
        cmd = ["ffmpeg", "-y", "-loglevel", "error", "-i", fp, "-i", f"{out}/chart.mp4", "-i", f"{out}/vo.mp3",
               "-filter_complex", fc, "-map", "[o]", "-map", "2:a", *enc]
    else:
        cmd = ["ffmpeg", "-y", "-loglevel", "error", "-i", f"{out}/chart.mp4", "-i", f"{out}/vo.mp3",
               "-vf", f"ass={out}/caps.ass", *enc]
    subprocess.run(cmd, check=True)
    call = s.get("call")
    if call:  # logged to calls.json by yt/upload.py only after a successful upload
        call = {**call, "deadline": call["deadline"].strftime("%Y-%m-%dT%H:00Z"), "made_from": s["facts"]["t1"]}
    with open(f"{out}/meta.json", "w") as f:
        json.dump({**{k: v for k, v in s.items() if k != "call"}, "call": call, "plan": plan, "duration_s": round(dur, 2), "synthetic_voice": True, "footage": bool(fp)}, f, indent=1)
    if a.auto or plan["format"] == "duel":
        record(plan)
    with open(os.path.join(ROOT, "out", "LATEST"), "w") as f:
        f.write(out)
    print(f"{out}/final.mp4 | {s.get('kind', plan['format'])} | {dur:.1f}s | {s['title']}")


if __name__ == "__main__":
    main()
