#!/usr/bin/env python3
"""One-time sign-in via Google's device flow. Prints a short code; the owner enters it at
google.com/device while signed in as jasondudney@ and picks the Steam Pulse channel.
Saves the refresh token encrypted (yt_token.enc). Never prints tokens."""
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import CLIENT_ID, SCOPE, post, save_refresh_token  # noqa: E402

d = post("https://oauth2.googleapis.com/device/code", {"client_id": CLIENT_ID, "scope": SCOPE})
if "user_code" not in d:
    raise SystemExit(f"device code failed: {d}")
print(f"::notice title=YouTube sign-in::Go to {d['verification_url']} and enter code {d['user_code']}", flush=True)
print(f"CODE {d['user_code']} at {d['verification_url']}", flush=True)
# Publish the short code to the repo right away (job logs aren't readable until the job ends).
# The code alone can't be used to get a token; it only lets the signed-in owner approve this app.
import subprocess  # noqa: E402
code_file = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "auth", "CODE")
with open(code_file, "w") as f:
    f.write(f"{d['user_code']} at {d['verification_url']} (expires in ~25 min)\n")
for cmd in (["git", "config", "user.name", "steam-pulse-bot"],
            ["git", "config", "user.email", "steam-pulse-bot@users.noreply.github.com"],
            ["git", "add", code_file], ["git", "commit", "-m", "yt: sign-in code"], ["git", "push", "-q"]):
    subprocess.run(cmd, check=False)
interval, deadline = d.get("interval", 5), time.time() + min(d.get("expires_in", 1800), 1500)
while time.time() < deadline:
    time.sleep(interval)
    t = post("https://oauth2.googleapis.com/token", {
        "client_id": CLIENT_ID, "client_secret": os.environ["YT_CLIENT_SECRET"],
        "device_code": d["device_code"], "grant_type": "urn:ietf:params:oauth:grant-type:device_code"})
    if "refresh_token" in t:
        save_refresh_token(t["refresh_token"])
        print("SIGNED IN: refresh token saved (encrypted).")
        sys.exit(0)
    err = t.get("error")
    if err == "slow_down":
        interval += 5
    elif err != "authorization_pending":
        raise SystemExit(f"sign-in failed: {err}")
raise SystemExit("sign-in timed out; push auth/REQUEST again")
