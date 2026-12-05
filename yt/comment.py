#!/usr/bin/env python3
"""Post the debate question as the first comment on a just-uploaded Short (#14).
Usage: python yt/comment.py out/<dir> VIDEO_ID   (best effort: never fails the run)
YouTube's API can't pin comments; pin it in the app if it takes off."""
import json
import os
import sys
import urllib.error
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import CHANNEL_ID, access_token  # noqa: E402

d, vid = sys.argv[1], sys.argv[2]
vo = json.load(open(os.path.join(d, "meta.json")))["vo"]
q = vo.split(" Send this")[0].rsplit(". ", 1)[-1].strip()
text = f"{q} 👇\n\nNumbers: official Steam API, logged every hour. Want a game tracked? Name it below."
body = {"snippet": {"channelId": CHANNEL_ID, "videoId": vid,
                    "topLevelComment": {"snippet": {"textOriginal": text}}}}
req = urllib.request.Request("https://www.googleapis.com/youtube/v3/commentThreads?part=snippet",
                             data=json.dumps(body).encode(), method="POST",
                             headers={"Authorization": f"Bearer {access_token()}", "Content-Type": "application/json"})
try:
    urllib.request.urlopen(req, timeout=30)
    print(f"COMMENTED: {q}")
except urllib.error.HTTPError as e:
    print(f"COMMENT SKIPPED ({e.code}): {e.read()[:200]!r}")
