"""Synthetic 9-day dataset for smoke tests (12 fake games). Usage: python tests/make_demo_data.py <dir>"""
import csv, json, math, os, random, sys
from datetime import datetime, timedelta, timezone
d = sys.argv[1]
os.makedirs(f"{d}/data/2026/01", exist_ok=True)
random.seed(1)
start = datetime.now(timezone.utc).replace(minute=0, second=0, microsecond=0) - timedelta(days=9)
games = {100 + i: f"Demo Game {chr(65 + i)}" for i in range(12)}
json.dump({str(k): v for k, v in games.items()}, open(f"{d}/names.json", "w"))
json.dump({str(k): {} for k in games}, open(f"{d}/tracked.json", "w"))
def val(a, h):
    i = a - 100
    b = (250000 * math.exp(-h / 50) + 10000 if i == 0 else 40000 + h * 400 if i == 1 else 90000 - h * 120 if i == 2
         else [600000, 300000, 150000, 120000, 80000, 60000, 50000, 30000, 20000][i - 3])
    return int(b * (1 + 0.2 * math.sin(h / 24 * 2 * math.pi)) * random.uniform(.97, 1.03))
w = csv.writer(open(f"{d}/data/2026/01/01.csv", "w"))
w.writerow(["ts_utc", "appid", "players"])
for h in range(9 * 24):
    t = (start + timedelta(hours=h)).strftime("%Y-%m-%dT%H:00:00Z")
    for a in games:
        w.writerow([t, a, val(a, h)])
