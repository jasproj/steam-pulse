#!/usr/bin/env python3
"""Voice a script with ElevenLabs and return word timings for captions.

Needs ELEVENLABS_API_KEY (shared Wander account, capped by ELEVEN_MONTHLY_CHAR_CAP). ELEVEN_VOICE_ID optional.
--fake writes silence with evenly spaced word timings (for pipeline tests).

voice(text, out_mp3) -> list of {"w": word, "s": start_sec, "e": end_sec}
"""
import base64
import json
import os
import subprocess
import urllib.request

MODEL = os.environ.get("ELEVEN_MODEL", "eleven_multilingual_v2")
# Shared ElevenLabs account (Wander's). Hard monthly cap so this channel can't starve Wander's Shorts.
CAP = int(os.environ.get("ELEVEN_MONTHLY_CHAR_CAP", "10000"))
DEFAULT_VOICE = "pNInz6obpgDQGcFmaJgB"  # "Adam" premade; deliberately NOT Wander's voice (Serena)
USAGE = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "usage.json")


def _check_cap(text):
    from datetime import datetime, timezone
    month = datetime.now(timezone.utc).strftime("%Y-%m")
    u = json.load(open(USAGE)) if os.path.exists(USAGE) else {}
    used = u.get(month, 0)
    if used + len(text) > CAP:
        raise SystemExit(f"ElevenLabs cap: {used}+{len(text)} chars > {CAP} for {month}. Not voicing.")
    u[month] = used + len(text)
    with open(USAGE, "w") as f:
        json.dump(u, f, indent=1, sort_keys=True)


def _words_from_chars(chars, starts, ends):
    words, cur, s = [], "", None
    for c, cs, ce in zip(chars, starts, ends):
        if c.isspace():
            if cur:
                words.append({"w": cur, "s": s, "e": prev_e})
            cur, s = "", None
            continue
        if s is None:
            s = cs
        cur += c
        prev_e = ce
    if cur:
        words.append({"w": cur, "s": s, "e": prev_e})
    return words


def voice(text, out_mp3, fake=False):
    os.makedirs(os.path.dirname(out_mp3) or ".", exist_ok=True)
    if fake:
        toks = text.split()
        dur = len(toks) * 0.36
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i", "anullsrc=r=44100:cl=mono",
                        "-t", f"{dur:.2f}", "-q:a", "4", out_mp3], check=True)
        return [{"w": w, "s": i * 0.36, "e": i * 0.36 + 0.32} for i, w in enumerate(toks)]

    _check_cap(text)
    key, vid = os.environ["ELEVENLABS_API_KEY"], os.environ.get("ELEVEN_VOICE_ID") or DEFAULT_VOICE
    body = json.dumps({"text": text, "model_id": MODEL,
                       "voice_settings": {"stability": 0.45, "similarity_boost": 0.75}}).encode()
    req = urllib.request.Request(
        f"https://api.elevenlabs.io/v1/text-to-speech/{vid}/with-timestamps",
        data=body, headers={"xi-api-key": key, "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=120) as r:
        d = json.load(r)
    with open(out_mp3, "wb") as f:
        f.write(base64.b64decode(d["audio_base64"]))
    a = d["alignment"]
    return _words_from_chars(a["characters"], a["character_start_times_seconds"], a["character_end_times_seconds"])
