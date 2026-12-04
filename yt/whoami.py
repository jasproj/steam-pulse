#!/usr/bin/env python3
"""Print which channel the saved token uploads to (no secrets printed)."""
import json
import os
import sys
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import CHANNEL_ID, access_token  # noqa: E402

req = urllib.request.Request("https://www.googleapis.com/youtube/v3/channels?part=snippet&mine=true",
                             headers={"Authorization": f"Bearer {access_token()}"})
items = json.load(urllib.request.urlopen(req, timeout=30)).get("items", [])
for c in items:
    print(f"CHANNEL {c['id']} {c['snippet']['title']} {c['snippet'].get('customUrl', '')}")
ok = any(c["id"] == CHANNEL_ID for c in items)
print("MATCH: token is for Steam Pulse" if ok else "MISMATCH: token is NOT for Steam Pulse")
sys.exit(0 if ok else 1)
