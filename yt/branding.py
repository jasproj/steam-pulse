#!/usr/bin/env python3
"""Set the channel banner via the YouTube API (browser uploads didn't persist).
Usage: python yt/branding.py brand/banner.png
Profile picture can't be set via the API; that one is done in the YouTube app/Studio."""
import json
import os
import sys
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import CHANNEL_ID, access_token  # noqa: E402

tok = access_token()
H = {"Authorization": f"Bearer {tok}"}
with open(sys.argv[1], "rb") as f:
    req = urllib.request.Request("https://www.googleapis.com/upload/youtube/v3/channelBanners/insert?uploadType=media",
                                 data=f.read(), method="POST", headers={**H, "Content-Type": "image/png"})
url = json.load(urllib.request.urlopen(req, timeout=120))["url"]
req = urllib.request.Request(f"https://www.googleapis.com/youtube/v3/channels?part=brandingSettings&id={CHANNEL_ID}", headers=H)
ch = json.load(urllib.request.urlopen(req, timeout=30))["items"][0]
bs = ch["brandingSettings"]
bs.setdefault("image", {})["bannerExternalUrl"] = url
body = json.dumps({"id": CHANNEL_ID, "brandingSettings": bs}).encode()
req = urllib.request.Request("https://www.googleapis.com/youtube/v3/channels?part=brandingSettings", data=body,
                             method="PUT", headers={**H, "Content-Type": "application/json"})
res = json.load(urllib.request.urlopen(req, timeout=30))
print("BANNER SET" if res.get("brandingSettings", {}).get("image", {}).get("bannerExternalUrl") else f"UNEXPECTED {res}")
