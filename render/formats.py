from matplotlib import patheffects
#!/usr/bin/env python3
"""Extra Short formats. Each renders a 1080x1920 H.264 mp4 of `seconds` length.

- race:  top-N games by daily peak players, animated bars over the window
- h2h:   two games' hourly lines on one chart ("X just passed Y")
- ghost: giant counter falling from peak to now, with a minimal sparkline

Palettes rotate by date so consecutive days don't look identical.
"""
import os
from collections import defaultdict
from datetime import datetime, timezone

import matplotlib

matplotlib.use("Agg")
import matplotlib.dates as mdates  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib import animation  # noqa: E402

from chart import DPI, FPS, H, W, fmt, game_name, load_series, outline  # noqa: E402

PALETTES = [  # bg, fg, muted, a, b, grid
    ("#0d1117", "#f0f6fc", "#8b949e", "#58a6ff", "#ff6b6b", "#21262d"),
    ("#14110f", "#fff7ed", "#a8a29e", "#fb923c", "#22d3ee", "#292524"),
    ("#0f0a1e", "#f5f3ff", "#a78bfa", "#c084fc", "#facc15", "#1e1b3a"),
    ("#04130f", "#ecfdf5", "#6ee7b7", "#34d399", "#f472b6", "#0b2a22"),
]


def palette(day=None):
    d = day or datetime.now(timezone.utc)
    return PALETTES[d.toordinal() % len(PALETTES)]


def _fig(pal):
    plt.rcParams["font.family"] = "DejaVu Sans"
    return plt.figure(figsize=(W / DPI, H / DPI), dpi=DPI, facecolor=pal[0])


def _save(fig, update, frames, out):
    outline(fig)
    os.makedirs(os.path.dirname(out) or ".", exist_ok=True)
    animation.FuncAnimation(fig, update, frames=frames, blit=False).save(
        out, dpi=DPI, writer=animation.FFMpegWriter(
            fps=FPS, codec="libx264", extra_args=["-pix_fmt", "yuv420p", "-preset", "veryfast", "-crf", "20"]))
    update(frames - 1)
    fig.savefig(out.rsplit(".", 1)[0] + ".png", dpi=DPI, facecolor=fig.get_facecolor())
    plt.close(fig)


def _source(fig, pal):
    fig.text(0.07, 0.165, "Source: Steam concurrent players (official API), hourly, UTC", color=pal[2], fontsize=11)


# ---------- race ----------
def daily_peaks(appids, days):
    out = {}
    for a in appids:
        xs, ys = load_series(a, days)
        by = defaultdict(int)
        for x, y in zip(xs, ys):
            k = x.date()
            by[k] = max(by[k], y)
        out[a] = by
    return out


def render_race(appids, days, card, out, seconds, top=8):
    pal = palette()
    peaks = daily_peaks(appids, days)
    dates = sorted({d for by in peaks.values() for d in by})
    if len(dates) < 2:
        raise SystemExit("race needs >= 2 days of data")
    names = {a: game_name(a) for a in appids}
    fig = _fig(pal)
    fig.text(0.07, 0.84, "Most played on Steam", color=pal[1], fontsize=30, weight="bold")
    fig.text(0.07, 0.795, card, color=pal[3], fontsize=24, weight="bold")
    day_lbl = fig.text(0.07, 0.745, "", color=pal[2], fontsize=20)
    _source(fig, pal)
    ax = fig.add_axes([0.07, 0.20, 0.75, 0.46], facecolor=pal[0])
    frames = int(FPS * seconds)
    move = int(frames * 0.75)

    def vals(t):
        i = min(len(dates) - 1.0, t * (len(dates) - 1))
        lo, hi = int(i), min(int(i) + 1, len(dates) - 1)
        f = i - lo
        return {a: peaks[a].get(dates[lo], 0) * (1 - f) + peaks[a].get(dates[hi], 0) * f for a in appids}, dates[round(i)]

    def update(fr):
        v, d = vals(min(1, fr / move))
        rank = sorted(v, key=v.get, reverse=True)[:top]
        ax.clear()
        ax.set_facecolor(pal[0])
        ax.barh(range(len(rank)), [v[a] for a in rank], color=[pal[3] if i else pal[4] for i in range(len(rank))], height=0.72)
        ax.invert_yaxis()
        mx = max(v[rank[0]], 1)
        ax.set_xlim(0, mx * 1.05)
        for i, a in enumerate(rank):
            inside = v[a] >= mx * 0.55
            x, c, ha = (mx * 0.02, pal[0], "left") if inside else (v[a] + mx * 0.02, pal[1], "left")
            ax.text(x, i - 0.12, names[a][:22], color=c, fontsize=15, weight="bold", va="center", ha=ha)
            ax.text(x, i + 0.22, fmt(int(v[a])), color=c, fontsize=12, va="center", ha=ha)
        ax.axis("off")
        day_lbl.set_text(d.strftime("%b %d"))

    _save(fig, update, frames, out)


# ---------- head to head ----------
def render_h2h(a, b, days, card, out, seconds):
    pal = palette()
    (xa, ya), (xb, yb) = load_series(a, days), load_series(b, days)
    if len(xa) < 2 or len(xb) < 2:
        raise SystemExit("h2h needs data for both apps")
    na, nb = game_name(a), game_name(b)
    fig = _fig(pal)
    fig.text(0.07, 0.845, na[:30], color=pal[3], fontsize=28, weight="bold")
    fig.text(0.07, 0.815, "vs", color=pal[2], fontsize=18)
    fig.text(0.07, 0.78, nb[:30], color=pal[4], fontsize=28, weight="bold")
    fig.text(0.07, 0.735, card, color=pal[1], fontsize=22, weight="bold")
    ca = fig.text(0.07, 0.665, "", color=pal[3], fontsize=40, weight="bold")
    cb = fig.text(0.50, 0.665, "", color=pal[4], fontsize=40, weight="bold")
    _source(fig, pal)
    ax = fig.add_axes([0.10, 0.20, 0.74, 0.40], facecolor=pal[0])
    ax.set_xlim(min(xa[0], xb[0]), max(xa[-1], xb[-1]))
    ax.set_ylim(0, max(max(ya), max(yb)) * 1.12)
    for s in ax.spines.values():
        s.set_visible(False)
    ax.tick_params(colors=pal[2], labelsize=11, length=0)
    ax.grid(axis="y", color=pal[5])
    ax.yaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: fmt(int(v))))
    ax.xaxis.set_major_locator(mdates.AutoDateLocator(maxticks=5))
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%b %d"))
    (la,) = ax.plot([], [], color=pal[3], lw=4)
    (lb,) = ax.plot([], [], color=pal[4], lw=4)
    frames = int(FPS * seconds)
    draw = int(frames * 0.5)

    def update(fr):
        t = min(1, (fr + 1) / draw)
        i, j = max(2, int(len(xa) * t)), max(2, int(len(xb) * t))
        la.set_data(xa[:i], ya[:i])
        lb.set_data(xb[:j], yb[:j])
        if t >= 1:  # end on today's peaks (matches VO)
            ca.set_text(fmt(max(y for x, y in zip(xa, ya) if (xa[-1] - x).total_seconds() < 86400)))
            cb.set_text(fmt(max(y for x, y in zip(xb, yb) if (xb[-1] - x).total_seconds() < 86400)))
        else:
            ca.set_text(fmt(ya[i - 1]))
            cb.set_text(fmt(yb[j - 1]))

    _save(fig, update, frames, out)


# ---------- ghost town ----------
def render_ghost(appid, days, card, out, seconds):
    pal = palette()
    xs, ys = load_series(appid, days)
    if len(xs) < 2:
        raise SystemExit("ghost needs data")
    peak = max(ys)
    last = max(y for x, y in zip(xs, ys) if (xs[-1] - x).total_seconds() < 86400)  # today's peak (matches VO)
    name = game_name(appid)
    fig = _fig(pal)
    fig.text(0.5, 0.83, name[:28], color=pal[1], fontsize=30, weight="bold", ha="center")
    fig.text(0.5, 0.79, card, color=pal[4], fontsize=24, weight="bold", ha="center")
    big = fig.text(0.5, 0.60, "", color=pal[1], fontsize=110, weight="bold", ha="center")
    fig.text(0.5, 0.56, "players on Steam (today's peak)", color=pal[2], fontsize=20, ha="center")
    pk = fig.text(0.5, 0.71, f"peak {fmt(peak)}", color=pal[2], fontsize=20, ha="center")
    _source(fig, pal)
    ax = fig.add_axes([0.15, 0.24, 0.62, 0.20], facecolor=pal[0])
    ax.axis("off")
    ax.set_xlim(xs[0], xs[-1])
    ax.set_ylim(0, peak * 1.1)
    ax.fill_between(xs, ys, color=pal[2], alpha=0.25, lw=0)
    frames = int(FPS * seconds)
    fall = int(frames * 0.55)

    def update(fr):
        t = min(1, fr / fall)
        t = 1 - (1 - t) ** 3  # ease out
        big.set_text(fmt(int(peak + (last - peak) * t)))
        big.set_color(pal[1] if t < 1 else pal[4])
        pk.set_alpha(1)

    _save(fig, update, frames, out)


# ---------- snapshot (right now) ----------
def latest_counts(appids):
    """Latest logged hour's player count per app (shared timestamp)."""
    out, ts = {}, None
    for a in appids:
        xs, ys = load_series(a, 2)
        if xs:
            out[a] = ys[-1]
            ts = max(ts, xs[-1]) if ts else xs[-1]
    return out, ts


def render_snapshot(appids, card, out, seconds, top=8, reveal=None):
    pal = palette()
    counts, ts = latest_counts(appids)
    rank = sorted(counts, key=counts.get, reverse=True)[:top]
    names = {a: game_name(a) for a in rank}
    fig = _fig(pal)
    fig.text(0.07, 0.84, "Most played on Steam", color=pal[1], fontsize=30, weight="bold")
    fig.text(0.07, 0.795, card, color=pal[3], fontsize=24, weight="bold")
    _source(fig, pal)
    ax = fig.add_axes([0.07, 0.20, 0.75, 0.46], facecolor=pal[0])
    frames = int(FPS * seconds)
    mx = counts[rank[0]]
    # start time (s) per bar: #1-#3 on their spoken cue, #4+ staggered right after #3
    r = list(reveal or [])
    base = [0.6, 2.0, 3.4]
    st = [(r[i] if i < len(r) and r[i] is not None else base[i]) for i in range(3)]
    st += [st[2] + 1.4 + 0.3 * k for k in range(len(rank) - 3)]
    GROW = 0.9

    def update(fr):
        sec = fr / FPS
        ax.clear()
        ax.set_facecolor(pal[0])
        vals = []
        for i in range(len(rank)):
            t = min(1, max(0, (sec - st[i]) / GROW))
            vals.append(counts[rank[i]] * (1 - (1 - t) ** 3))
        shown = [i for i in range(len(rank)) if sec >= st[i]]
        # full-width track per row so every label sits inside a bar, like #1 and #2
        ax.barh(shown, [mx] * len(shown), color="black", alpha=0.45, height=0.72)
        ax.barh(range(len(rank)), vals, color=[pal[4] if i == 0 else pal[3] for i in range(len(rank))], height=0.72)
        ax.invert_yaxis()
        ax.set_ylim(len(rank) - 0.5, -0.5)
        ax.set_xlim(0, mx * 1.02)
        for i, a in enumerate(rank):
            if sec < st[i]:
                continue
            x, c = mx * 0.02, "white"
            fx = [patheffects.withStroke(linewidth=4, foreground="black")]
            ax.text(x, i - 0.12, f"{i+1}. {names[a][:24]}", color=c, fontsize=15, weight="bold", va="center", path_effects=fx)
            ax.text(x, i + 0.22, fmt(int(vals[i])), color=c, fontsize=12, va="center", path_effects=fx)
        ax.axis("off")

    _save(fig, update, frames, out)
    return rank, counts, ts


# ---------- duel (photo finish / takeover) ----------
def render_duel(d, names, seg, call, rec, footer, out, seconds, cues):
    """Two bars at two hourly snapshots. d = hourly.story() dict. cues = {"earlier": s, "back": s, "call": s}.
    Order: latest snapshot (claim) -> earlier snapshot -> latest again -> call card. Chart-led; trailer shows behind."""
    pal = palette()
    L, T = d["leader"], d["trailer"]
    fx = [patheffects.withStroke(linewidth=5, foreground="black")]
    fig = _fig(pal)
    fig.text(0.07, 0.855, seg, color=pal[3], fontsize=22, weight="bold")
    chip = fig.text(0.93, 0.855, rec, color=pal[1], fontsize=20, weight="bold", ha="right",
                    bbox=dict(boxstyle="round,pad=0.35", fc="black", ec=pal[3], lw=2, alpha=0.75))
    when = fig.text(0.07, 0.805, "", color=pal[1], fontsize=30, weight="bold")
    gap = fig.text(0.5, 0.47, "", color=pal[4], fontsize=60, weight="bold", ha="center")
    gap_sub = fig.text(0.5, 0.435, "", color=pal[1], fontsize=20, ha="center")
    fig.text(0.07, 0.165, footer, color=pal[1], fontsize=13, weight="bold")
    ax = fig.add_axes([0.07, 0.50, 0.86, 0.13], facecolor=pal[0])
    card = [fig.text(0.5, y, "", color=c, fontsize=s, weight="bold", ha="center", path_effects=fx)
            for y, c, s in ((0.40, pal[3], 26), (0.35, pal[1], 30), (0.31, pal[1], 30), (0.26, pal[2], 20))]
    frames = int(FPS * seconds)
    mx = max(list(d["v0"].values()) + list(d["v1"].values()))
    e, b, c = cues.get("earlier", seconds * 0.35), cues.get("back", seconds * 0.6), cues.get("call", seconds * 0.78)

    def state(sec):
        if e <= sec < b:
            return d["v0"], d["t0_label"], d["gap0"], T
        return d["v1"], d["t1_label"], d["gap1"], L

    prev = {"v": None, "since": 0.0}

    def update(fr):
        sec = fr / FPS
        v, lab, g, lead = state(sec)
        if prev["v"] is not v:
            prev.update(v=v, since=sec, old=prev.get("cur", v))
        t = min(1, (sec - prev["since"]) / 0.6)
        ease = 1 - (1 - t) ** 3
        cur = {k: prev["old"][k] + (v[k] - prev["old"][k]) * ease for k in (L, T)}
        prev["cur"] = cur
        ax.clear()
        ax.set_facecolor(pal[0])
        order = [L, T]
        ax.barh([0, 1], [mx, mx], color="black", alpha=0.45, height=0.78)
        ax.barh([0, 1], [cur[L], cur[T]], color=[pal[3] if lead == L else pal[2], pal[3] if lead == T else pal[2]], height=0.78)
        ax.set_ylim(1.5, -0.5)
        ax.set_xlim(0, mx * 1.02)
        for i, k in enumerate(order):
            ax.text(mx * 0.02, i, f"{names[k][:22]}   {int(cur[k]):,}", color="white", fontsize=19,
                    weight="bold", va="center", path_effects=fx)
        ax.axis("off")
        when.set_text(lab)
        oncard = sec >= c
        gap.set_text("" if oncard else f"{g:,}")
        gap_sub.set_text("" if oncard else f"players apart · {names[lead][:18]} ahead")
        lines = [f"THE CALL · {call['id']}", call["line1"], call["line2"], "result on this channel"] if oncard else [""] * 4
        for a, s in zip(card, lines):
            a.set_text(s)
            a.set_bbox(dict(fc="black", ec="none", alpha=0.6, pad=8) if s else None)

    _save(fig, update, frames, out)
