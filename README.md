# steam-pulse

Hourly log of Steam concurrent players (history since 2026-12-04 16:00 UTC), built from official Steam endpoints only.

- **Discovery:** `ISteamChartsService/GetGamesByConcurrentPlayers` + `GetMostPlayedGames`. New apps are added to `tracked.json` (cap: `MAX_TRACKED`, default 300) and stay tracked.
- **Counts:** `ISteamUserStats/GetNumberOfCurrentPlayers` per tracked app.
- **Output:** `data/YYYY/MM/DD.csv` with columns `ts_utc,appid,players`.
- **Schedule:** GitHub Actions, hourly at :07 UTC.

No SteamDB scraping. No API key required.

## Render
`python render/chart.py --appid <id> [--days 14] [--headline "..."] [--png]` → `out/<id>.mp4` (1080x1920, 8s, H.264). Game names cached in `names.json` via the Steam store appdetails endpoint. Layout keeps text clear of the Shorts UI.
