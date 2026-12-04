# steam-pulse

Hourly log of Steam concurrent players (history since 2026-12-04 16:00 UTC), built from official Steam endpoints only.

- **Discovery:** `ISteamChartsService/GetGamesByConcurrentPlayers` + `GetMostPlayedGames`. New apps are added to `tracked.json` (cap: `MAX_TRACKED`, default 300) and stay tracked.
- **Counts:** `ISteamUserStats/GetNumberOfCurrentPlayers` per tracked app.
- **Output:** `data/YYYY/MM/DD.csv` with columns `ts_utc,appid,players`.
- **Schedule:** GitHub Actions, hourly at :07 UTC.

No SteamDB scraping. No API key required.

## Render
`python render/chart.py --appid <id> [--days 14] [--headline "..."] [--png]` → `out/<id>.mp4` (1080x1920, 8s, H.264). Game names cached in `names.json` via the Steam store appdetails endpoint. Layout keeps text clear of the Shorts UI.

## Make a Short
`python make.py --appid <id> [--days 14] [--fake-voice]` → `out/<id>/final.mp4` + `meta.json` (title, description, facts).
- `script/story.py`: template scripts (crash / surge / steady). Every number comes from the log; banned-phrase gate blocks causal or intent claims.
- `voice/tts.py`: ElevenLabs with word timestamps. Uses the shared Wander ElevenLabs key (repo secret `ELEVENLABS_API_KEY`), capped at 10K chars/month (`usage.json`), different voice from Wander. `--fake-voice` = silent test.
- Captions: 3-word pages burned in, between the counter and the chart.

## Formats + rotation
`python make.py --auto [--fake-voice]` picks today's story from the log (`script/pick.py`) and records it in `posted.json`.
- **line**: crash/surge chart · **ghost**: giant counter falling peak→now · **h2h**: "X just passed Y" · **race**: top games by daily peak.
- Never the same format two posts in a row; every format at least once per 7 posts; no game repeated within 3 posts.
- Palettes rotate daily (`render/formats.py`). Captions are placed per layout.

## YouTube (Steam Pulse, @steampulsehq)
- Google Cloud project `steam-pulse-yt` (jasondudney@), OAuth client "TVs and Limited Input", app In production.
- Sign-in: push a change to `auth/REQUEST` → code appears in `auth/CODE` → enter it at google.com/device as jasondudney@, pick Steam Pulse. Refresh token saved encrypted in `yt_token.enc` (key = `YT_CLIENT_SECRET`).
- `make.yml` uploads each day's Short as **private** for review (`yt/upload.py`), logged in `uploads.json`.
