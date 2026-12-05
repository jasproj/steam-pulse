"""Pull every comment on the channel -> comments/comments.json, rebuild COMMENTS.md (the hub).
Hub = what viewers ask for. Game mentions are tallied so the most-requested games become Shorts."""
import json
import os
import re
import sys
import urllib.parse
import urllib.request
from collections import Counter
from datetime import datetime, timezone

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import CHANNEL_ID, ROOT, access_token  # noqa: E402

DB = os.path.join(ROOT, "comments", "comments.json")
HUB = os.path.join(ROOT, "COMMENTS.md")
OWN = "@steampulsehq"

# alias -> canonical game. Non-Steam games are tagged so we answer "not on Steam" instead of making a Short.
ALIASES = {
    r"rainbow six|\br6\b|siege": "Rainbow Six Siege",
    r"team fortress|\btf2\b": "Team Fortress 2",
    r"fortnite": "Fortnite (not on Steam)",
    r"valorant": "Valorant (not on Steam)",
    r"league of legends|\blol\b": "League of Legends (not on Steam)",
    r"minecraft": "Minecraft (not on Steam)",
    r"roblox": "Roblox (not on Steam)",
    r"\bcs2\b|counter.?strike|\bcs\b": "Counter-Strike 2",
    r"dota": "Dota 2",
    r"\bpubg\b": "PUBG: BATTLEGROUNDS",
    r"\bapex\b": "Apex Legends",
    r"\brust\b": "Rust",
    r"marvel rivals": "Marvel Rivals",
    r"\bgta\b": "Grand Theft Auto V",
    r"helldivers": "Helldivers 2",
    r"deadlock": "Deadlock",
    r"path of exile|\bpoe\b": "Path of Exile",
    r"warframe": "Warframe",
    r"bongo": "Bongo Cat",
}
# signals worth acting on
SIGNALS = {
    "doubt": r"wrong|fake|where.*(get|got).*numbers|source|lie|cap\b",
    "missing": r"forgot|missing|where('?s| is)|what about|no \w+\?",
    "platform": r"ubisoft|epic|xbox|playstation|console|game ?pass|battle\.net",
}


def get(url, tok):
    # Reading comments needs force-ssl via OAuth (our device-flow token lacks it) -> use a public API key.
    key = os.environ.get("YT_API_KEY")
    if key:
        url += "&key=" + key
    req = urllib.request.Request(url, headers={} if key else {"Authorization": f"Bearer {tok}"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)


def pull():
    tok = None if os.environ.get("YT_API_KEY") else access_token()
    out, page = [], None
    while True:
        q = {"part": "snippet,replies", "allThreadsRelatedToChannelId": CHANNEL_ID,
             "maxResults": 100, "textFormat": "plainText"}
        if page:
            q["pageToken"] = page
        d = get("https://www.googleapis.com/youtube/v3/commentThreads?" + urllib.parse.urlencode(q), tok)
        for t in d.get("items", []):
            top = t["snippet"]["topLevelComment"]
            vid = t["snippet"].get("videoId", "")
            reps = t.get("replies", {}).get("comments", [])
            out.append(row(top, vid, None, reps))
            out += [row(r, vid, top["id"], []) for r in reps]
        page = d.get("nextPageToken")
        if not page:
            return out


def row(c, vid, parent, reps):
    s = c["snippet"]
    return {"id": c["id"], "video": vid, "parent": parent, "author": s.get("authorDisplayName", ""),
            "text": s.get("textDisplay", ""), "likes": s.get("likeCount", 0),
            "published": s.get("publishedAt", ""),
            "answered": any(r["snippet"].get("authorDisplayName") == OWN for r in reps)}


def tag(text):
    t = text.lower()
    games = sorted({g for pat, g in ALIASES.items() if re.search(pat, t)})
    sig = sorted(k for k, pat in SIGNALS.items() if re.search(pat, t))
    return games, sig


def hub(rows):
    viewers = [r for r in rows if r["author"] != OWN]
    games, sigs = Counter(), Counter()
    for r in viewers:
        g, s = tag(r["text"])
        r["games"], r["signals"] = g, s
        games.update(g)
        sigs.update(s)
    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%MZ")
    L = [f"# Steam Pulse comment hub", f"_Auto-built {now} by yt/comments_pull.py. Do not edit by hand._", "",
         f"- Viewer comments: {len(viewers)} on {len({r['video'] for r in viewers})} videos",
         f"- Unanswered top-level: {sum(1 for r in viewers if not r['parent'] and not r['answered'])}", "",
         "## Most-asked games (make these Shorts)"]
    L += [f"- {g}: {n}" for g, n in games.most_common(20)] or ["- none yet"]
    L += ["", "## Signals"]
    L += [f"- {k}: {n}" for k, n in sigs.most_common()] or ["- none yet"]
    L += ["", "## Unanswered (newest first)"]
    un = sorted((r for r in viewers if not r["parent"] and not r["answered"]), key=lambda r: r["published"], reverse=True)
    L += [f"- [{r['video']}] {r['author']}: {r['text'][:140]!r} {r['games'] or ''} {r['signals'] or ''}" for r in un] or ["- none"]
    L += ["", "## All viewer comments (newest first)"]
    for r in sorted(viewers, key=lambda r: r["published"], reverse=True):
        kind = "reply" if r["parent"] else "top"
        L.append(f"- {r['published'][:16]} [{r['video']}] {kind} {r['author']} ({r['likes']}♥): {r['text'][:200]!r}")
    return "\n".join(L) + "\n"


def main():
    rows = pull()
    os.makedirs(os.path.dirname(DB), exist_ok=True)
    old = {r["id"]: r for r in (json.load(open(DB)) if os.path.exists(DB) else [])}
    for r in rows:  # keep deleted comments too: history is the point
        old[r["id"]] = r
    allrows = sorted(old.values(), key=lambda r: r["published"])
    md = hub(allrows)
    json.dump(allrows, open(DB, "w"), indent=1, ensure_ascii=False)
    open(HUB, "w").write(md)
    print(md[:1500])


if __name__ == "__main__":
    main()
