#!/usr/bin/env python3
"""Voice a script with ElevenLabs and return word timings for captions.

Needs ELEVENLABS_API_KEY (this channel's own account) and ELEVEN_VOICE_ID.
--fake writes silence with evenly spaced word timings (for pipeline tests).

voice(text, out_mp3) -> list of {"w": word, "s": start_sec, "e": end_sec}
"""
import base64
import json
import os
import subprocess
import urllib.request

MODEL = os.environ.get("ELEVEN_MODEL", "eleven_multilingual_v2")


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

    key, vid = os.environ["ELEVENLABS_API_KEY"], os.environ["ELEVEN_VOICE_ID"]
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
