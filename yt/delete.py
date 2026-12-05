#!/usr/bin/env python3
"""Delete a video from Steam Pulse by ID (only if it belongs to Steam Pulse). Usage: python yt/delete.py VIDEO_ID"""
import json
import os
import sys
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import CHANNEL_ID, access_token  # noqa: E402

vid = sys.argv[1]
H = {"Authorization": f"Bearer {access_token()}"}
r = json.load(urllib.request.urlopen(urllib.request.Request(
    f"https://www.googleapis.com/youtube/v3/videos?part=snippet&id={vid}", headers=H), timeout=30))
items = r.get("items", [])
if not items or items[0]["snippet"]["channelId"] != CHANNEL_ID:
    raise SystemExit(f"refusing: {vid} not found on Steam Pulse")
urllib.request.urlopen(urllib.request.Request(f"https://www.googleapis.com/youtube/v3/videos?id={vid}",
                                              method="DELETE", headers=H), timeout=30)
print(f"DELETED {vid} ({items[0]['snippet']['title']})")
