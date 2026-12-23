# Steam Pulse: lessons (what went wrong → rule now enforced)

Read this before changing anything visual or scripted. Each line came from a real miss.

| # | What went wrong | Rule (and where it's enforced) |
|---|---|---|
| 1 | Shorts were boring: stock narrator, chart on a flat background, report-style script | Gameplay behind every Short (render/footage.py). Voice must have personality (Jason's clone, pending). Scripts react, not report. |
| 2 | Generic stock voice ("Adam") | Use Jason's cloned voice once recorded; never a bland stock narrator. |
| 3 | Hour-vs-hour comparisons would invent "crashes" (daily cycle swings 40–60%) | Compare daily peaks only (script/pick.py, story.py). |
| 4 | Counter showed a different number than the voice said | On-screen end value = the number spoken ("today's peak"). |
| 5 | Text unreadable over footage | Footage darkened + black stroke on all text (chart.outline). |
| 6 | Trailers opened on logos/age-rating cards | Skip first 18 s of every trailer (TRAILER_SKIP_S). |
| 7 | Title sat under YouTube's top icons (search/menu) | Nothing important above ~17% from top; headers start at 0.84 of height; captions start ≥ 590 px. |
| 8 | Captions overlapped charts | Caption Y set per layout (make.py CAP_Y); check a frame of every format after any layout change. |
| 9 | Chart labels hidden inside short bars | Labels go outside the bar when the bar is < 55% of max. |
| 10 | ChatGPT branding art was weak | Render brand art in code (brand/), matching the Shorts' palette. |
| 11 | Browser "uploads" of banner/avatar looked published but didn't save | Verify on the live channel after any upload; banner via YouTube API (yt/branding.py). |
| 12 | GitHub cron never fired | Self-dispatching loop.yml does hourly logging + daily make; don't rely on schedule: alone. |
| 13 | First samples had fake numbers with random real trailers | Real Shorts: footage always from the exact game discussed (Steam app ID). |

## Pre-publish checklist (every new format or visual change)
- [ ] Frame at 2 s, mid, end: nothing under the top ~17% or the right action column
- [ ] Every number spoken = number on screen = number in data
- [ ] Gameplay is the game named in the video
- [ ] Hook in the first 2 seconds
- [ ] Watch it on a phone before calling it done

## Growth checklist adopted (from the "100K follower checklist")
- Text + spoken + visual hook in the first 2.6 s (red hook box; captions start after it).
- Every Short ends: debate question → "send this to someone who plays X" → "follow for daily Steam numbers".
- Debate question as first comment: NOT possible via our sign-in (needs a scope device flow refuses). Post/pin manually if a Short takes off.
- Next: repost winners (4× channel avg) with fresh numbers; weekly Studio numbers review; outlier research via YCI.
| 14 | Store name lookup failed → voice said "App 730"; a bar showed "App 3240220" | Retry lookups, cache names.json, QA gate refuses "App <id>" in scripts, and games without a loaded name are dropped from charts. |

## 15. Comment replies posted from the wrong account (Dec 5)
- Studio replies post as the browser's active YouTube identity, not the channel that owns the video.
- Two replies went out as @jasond9467 (personal) instead of @steampulsehq.
- Fix: before any reply, switch account to Steam Pulse (avatar menu > Switch account), then confirm the reply shows @steampulsehq.

## 16. Bars didn't sync with the voice; #3 had no number (Dec 7)
- All 8 bars grew at once; VO said #1 and #2 counts but not #3.
- Fix: each bar reveals on its "Number one/two/three" word timing; #4-8 roll in after; VO reads #3's count.

## 17. Trailer text/HUD fought our headers and small labels (Dec 7)
- CS2 trailer's "FIRST HALF / Starting as Terrorists" sat behind our title; small counts were hard to read on bright footage.
- Fix: extra black@0.42 band behind the header+chart zone (y 230-1650); footage stays bright top and bottom.

## 18. Short bars put their label outside the bar (Dec 8)
- #1/#2 had text inside the bar; #3+ text floated to the right. Looked broken.
- Fix: full-width dark track on every row; label always inside at left, white with black stroke.

## 19. Review mode hid every new Short (Dec 8)
- Daily Shorts uploaded PRIVATE; Jason saw only 2 public videos for 3 days.
- Fix: daily make now uploads PUBLIC (approved Dec 8). Guard: max one auto Short per ET day (cron fires late, loop also dispatches).

## 20. Same Short posted twice (Dec 9)
- Two make runs queued; the 2nd checked out the commit from before the 1st recorded its upload, so the one-per-day guard passed.
- Fix: git pull right before the guard.

## 21. Panel round 3 build (Dec 10)
- New: hourly rivalries (PHOTO FINISH / 8 AM TAKEOVER) from adjacent-hour lead changes; times always "at X ET".
- Calls ledger (calls.json): call logged only after upload; graded W/L/VOID on the deadline snapshot; record starts 0-0.
- Gap < 5,000 = "photo finish, not a win". No causes, no regions.

## 22. Rivalry format failed; ran 2 weeks unchecked (Dec 10-23)
- Hourly rivalries: 12-472 views, 15% avg viewed, 0 subs. Obscure games (Bongo Cat, ROB RUN), same pairs, tiny gaps, 4 AM calls, "A M" in captions, cut-off names, dark footage.
- Worse: nobody checked stats daily. Fix: daily stats check + auto-pause rule (<35% avg viewed 2 days running).
- Data trap: Dec 5-6 showed many unrelated games jumping 10x (PoE 2 14K->570K). Stories now use complete days from Dec 8 on, and skip any game with a 3x day-over-day jump.
- Reset: big games only (50K+ peak), 7-day cooldown per game, no non-games, clean names, brighter footage.
- Dec 23 sample caught a contradiction: claim "Palworld passed CoD" (yesterday's complete-day peaks) vs on-screen counters from a partial today (CoD ahead). Now every claim, counter and label uses yesterday's complete-day peaks, and h2h aborts if the numbers don't back the claim.
