"""Shared YouTube OAuth bits. Client ID is public; secret + refresh token come from env/encrypted file."""
import json
import os
import subprocess
import urllib.parse
import urllib.request

CLIENT_ID = "1087641202717-cvvn34m9igrj5bed261mdb1mo41smfk0.apps.googleusercontent.com"
CHANNEL_ID = "UC7-vJ0p5NCBoGMBNnS6mftw"  # Steam Pulse, @steampulsehq (Brand Account under jasondudney@)
SCOPE = "https://www.googleapis.com/auth/youtube"  # device flow allows this scope (analytics scope is NOT allowed in device flow); includes upload
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TOKEN_ENC = os.path.join(ROOT, "yt_token.enc")


def post(url, data):
    req = urllib.request.Request(url, data=urllib.parse.urlencode(data).encode())
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        return json.loads(e.read() or b"{}")


def _ossl(args, inp):
    pw = os.environ["YT_CLIENT_SECRET"]
    return subprocess.run(["openssl", "enc", "-aes-256-cbc", "-pbkdf2", "-iter", "200000", "-a", "-A", *args,
                           "-pass", "env:YT_CLIENT_SECRET"], input=inp, capture_output=True, check=True,
                          env={**os.environ, "YT_CLIENT_SECRET": pw}).stdout


def save_refresh_token(tok):
    with open(TOKEN_ENC, "wb") as f:
        f.write(_ossl([], tok.encode()))


def access_token():
    with open(TOKEN_ENC, "rb") as f:
        refresh = _ossl(["-d"], f.read()).decode()
    d = post("https://oauth2.googleapis.com/token", {
        "client_id": CLIENT_ID, "client_secret": os.environ["YT_CLIENT_SECRET"],
        "refresh_token": refresh, "grant_type": "refresh_token"})
    if "access_token" not in d:
        raise SystemExit(f"token refresh failed: {d.get('error')}")
    return d["access_token"]
