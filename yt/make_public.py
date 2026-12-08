#!/usr/bin/env python3
"""Flip Steam Pulse videos from private to public. Usage: python yt/make_public.py ID [ID...]"""
import json
import os
import sys
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import CHANNEL_ID, access_token  # noqa: E402

H = {"Authorization": f"Bearer {access_token()}", "Content-Type": "application/json"}
for vid in sys.argv[1:]:
    r = json.load(urllib.request.urlopen(urllib.request.Request(
        f"https://www.googleapis.com/youtube/v3/videos?part=snippet,status&id={vid}", headers=H), timeout=30))
    it = (r.get("items") or [None])[0]
    if not it or it["snippet"]["channelId"] != CHANNEL_ID:
        print(f"SKIP {vid}: not on Steam Pulse"); continue
    st = it["status"]
    body = {"id": vid, "status": {"privacyStatus": "public", "selfDeclaredMadeForKids": False,
                                  "containsSyntheticMedia": st.get("containsSyntheticMedia", True),
                                  "embeddable": st.get("embeddable", True), "license": st.get("license", "youtube"),
                                  "publicStatsViewable": st.get("publicStatsViewable", True)}}
    req = urllib.request.Request("https://www.googleapis.com/youtube/v3/videos?part=status", method="PUT",
                                 data=json.dumps(body).encode(), headers=H)
    out = json.load(urllib.request.urlopen(req, timeout=30))
    print(f"PUBLIC {vid} -> {out['status']['privacyStatus']} ({it['snippet']['title']})")
