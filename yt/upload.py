#!/usr/bin/env python3
"""Upload a finished Short to Steam Pulse.

Usage: python yt/upload.py out/<dir> [--publish-at ISO8601Z]
Default: private (review mode). With --publish-at: private + scheduled public at that time.
Records results in uploads.json. Declares synthetic media. Category 20 (Gaming).
"""
import argparse
import json
import os
import sys
import urllib.request
from datetime import datetime, timezone

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import CHANNEL_ID, ROOT, access_token  # noqa: E402

UPLOADS = os.path.join(ROOT, "uploads.json")


def upload(d, publish_at=None, public=False):
    meta = json.load(open(os.path.join(d, "meta.json")))
    title = meta["title"]
    if len(title) > 100:
        title = meta["hook"][:90].rstrip() + " #shorts"
    status = {"privacyStatus": "public" if public else "private", "selfDeclaredMadeForKids": False, "containsSyntheticMedia": True}
    if publish_at:
        status["publishAt"] = publish_at
    body = {"snippet": {"title": title, "description": meta["description"] + "\n\n#shorts #steam #gaming",
                        "tags": ["steam", "gaming", "player count", "steam charts"], "categoryId": "20",
                        "defaultLanguage": "en"},
            "status": status}
    tok = access_token()
    video = os.path.join(d, "final.mp4")
    req = urllib.request.Request(
        "https://www.googleapis.com/upload/youtube/v3/videos?uploadType=resumable&part=snippet,status",
        data=json.dumps(body).encode(), method="POST",
        headers={"Authorization": f"Bearer {tok}", "Content-Type": "application/json; charset=UTF-8",
                 "X-Upload-Content-Type": "video/mp4", "X-Upload-Content-Length": str(os.path.getsize(video))})
    with urllib.request.urlopen(req, timeout=60) as r:
        loc = r.headers["Location"]
    with open(video, "rb") as f:
        put = urllib.request.Request(loc, data=f.read(), method="PUT", headers={"Content-Type": "video/mp4"})
    with urllib.request.urlopen(put, timeout=600) as r:
        res = json.load(r)
    ch = res.get("snippet", {}).get("channelId")
    if ch != CHANNEL_ID:
        print(f"WARNING: uploaded to channel {ch}, expected {CHANNEL_ID}")
    rec = {"id": res["id"], "url": f"https://youtube.com/shorts/{res['id']}", "title": title,
           "publishAt": publish_at, "uploaded": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%MZ"),
           "dir": os.path.basename(d), "channel": ch}
    hist = json.load(open(UPLOADS)) if os.path.exists(UPLOADS) else []
    hist.append(rec)
    with open(UPLOADS, "w") as f:
        json.dump(hist, f, indent=1)
    if meta.get("call"):  # the call is public record only once its Short is live
        sys.path.insert(0, os.path.join(ROOT, "script"))
        import calls as ledger
        ledger.log_published(meta["call"], res["id"])
        if meta.get("announces"):
            ledger.mark_announced(meta["announces"])
        print(f"CALL LOGGED: {meta['call']['id']} {meta['call']['text']}")
    import subprocess
    subprocess.run([sys.executable, os.path.join(os.path.dirname(os.path.abspath(__file__)), "comment.py"), d, res["id"]])
    print(f"UPLOADED {rec['url']} ({'PUBLIC' if public else ('scheduled ' + publish_at if publish_at else 'private, for review')})")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("dir")
    p.add_argument("--publish-at")
    p.add_argument("--public", action="store_true")
    a = p.parse_args()
    upload(a.dir, a.publish_at, a.public)
