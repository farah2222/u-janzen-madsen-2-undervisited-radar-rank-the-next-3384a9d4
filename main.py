#!/usr/bin/env python3
"""Undervisited Radar: rank the Roblox games most likely to pass 100k visits.

Reads one snapshot from /input/<id>.in and writes a ranked shortlist of at most
10 eligible game ids (visits < 25,000) to /output/<id>.out.

Method (fitted on the kit's 12 practice snapshots, three of each week kind):
  * For each eligible game, project its next 30 days from its recent daily
    visits. The level is the median of the last 3 days (spike-resistant) and
    the growth rate is the *sustained* log-slope: for games with a week or
    more of history, the smaller of the first-half and second-half slopes, so
    a game that only surged in the last few days (a launch burst or spike
    that fades) is not credited with that surge. New launches get their
    slope shrunk hard, because a 2-3 day slope is mostly noise.
  * Growth compounds with decay (0.95^t), and the projected total is scored
    in log space against the 100k target, plus a small quality bonus from
    the favorites share and the session length (a game's staying power).
  * Week kind is estimated from three agreeing signals — the platform-wide
    drift (all games' daily visits, second week over first), the best
    candidate's score, and the share of established games whose growth is
    still sustained: on a dead week all three are weak and the answer is
    the empty list, which is the only passing answer there. Requiring all
    three to agree keeps a quiet week whose drift dips, or a normal week
    whose best score is modest, from being wrongly emptied.
  * The list length adapts to how many games look like real breakouts:
    k = round(0.75 * #{score > -0.5}), clamped to [2, 10] — except when
    10 or more games look strong, when the list is the full 10 (a viral
    week has more than 10 breakouts, so the denominator is capped at 10
    ranks and the extra picks are nearly free). Short lists on quiet
    weeks (a wrong extra pick dilutes the nDCG-style score hard when
    only 2-3 games break out).

Deterministic: no randomness, no network, stdlib only. Runs in milliseconds.
"""

import json
import math
import os
import sys

# --- fitted constants (tuned on the 12 practice snapshots) -----------------
GROWTH_CAP = 0.20       # max sustained daily log-growth credited
GROWTH_FLOOR = -0.05    # min sustained growth credited (mature games)
NEW_GROWTH_CAP = 0.08   # max growth credited to a new launch (shrunk slope)
NEW_GROWTH_FLOOR = -0.10
GROWTH_DECAY = 0.95     # per-day decay of the credited growth rate
QUALITY_W = 0.3         # weight of the favorites/session quality bonus
SURGE_K = 5.0           # penalty weight for a recent surge that fades
SURGE_LATE = 0.30       # late-half slope above this counts as a surge
SURGE_EARLY = 0.35      # early-half slope above this counts as a surge
STRONG_SCORE = -0.5     # a game above this counts as a breakout candidate
LIST_FRAC = 0.75        # list length = LIST_FRAC * #candidates, clamped
GATE_DRIFT = 1.09       # platform drift below this + weak best => dead week
GATE_TOP = 0.25         # best candidate score below this => dead week
GATE_GROW = 0.15        # share of established games still growing; below
                        # this, with low drift and a weak best, => dead week
TARGET = 100000
ELIGIBLE_MAX = 25000
DAYS_AHEAD = 30


def log_slope(values):
    """Per-day log growth factor from a log-linear fit; 0 for < 2 points."""
    n = len(values)
    if n < 2:
        return 0.0
    ys = [math.log(v) if v > 0 else 0.0 for v in values]
    mx = (n - 1) / 2.0
    my = sum(ys) / n
    den = sum((i - mx) ** 2 for i in range(n))
    if den == 0:
        return 0.0
    return sum((i - mx) * (y - my) for i, y in enumerate(ys)) / den


def clamp(x, lo, hi):
    return lo if x < lo else hi if x > hi else x


def game_score(game):
    """Projected log(total / 100k) plus quality bonus, minus surge penalty."""
    daily = game["daily_visits"]
    n = len(daily)
    nz = sum(1 for v in daily if v > 0)
    visits = game["visits"]
    need = (TARGET - visits) / float(DAYS_AHEAD)

    # Spike-resistant level: median of the last 3 days (mean if all zero).
    last3 = sorted(daily[-3:])
    level = float(last3[1])
    if level <= 0:
        level = sum(daily[-3:]) / 3.0

    # Sustained growth rate.
    half = max(1, n // 2)
    early = log_slope(daily[:half])
    late = log_slope(daily[half:])
    if nz >= 7:
        growth = clamp(min(early, late), GROWTH_FLOOR, GROWTH_CAP)
        surge = max(0.0, late - SURGE_LATE) + max(0.0, early - SURGE_EARLY)
    else:
        nz_days = [v for v in daily if v > 0]
        slope = log_slope(nz_days)
        growth = clamp(slope * (nz / 7.0), NEW_GROWTH_FLOOR, NEW_GROWTH_CAP)
        surge = 0.0

    # Project 30 days ahead with decaying growth.
    total = 0.0
    prod = 1.0
    for t in range(1, DAYS_AHEAD + 1):
        prod *= math.exp(growth * (GROWTH_DECAY ** t))
        total += level * prod
    proj = math.log(max(1.0, total + visits)) - math.log(float(TARGET))

    # Quality: favorites share and session length vs typical values.
    fav = game["favorites"] / float(max(1, visits))
    sess = float(game["avg_session_min"])
    quality = QUALITY_W * (
        math.log(max(1e-4, fav) / 0.05)
        + 0.5 * math.log(max(0.1, sess) / 13.0)
    )

    score = proj + quality - SURGE_K * surge
    last3_mean = sum(daily[-3:]) / 3.0
    spike = (max(daily[-7:]) / last3_mean) if last3_mean > 0 else 1.0
    if spike > 2.0:
        score -= 0.5 * math.log(spike / 2.0)
    return score


def rank_snapshot(snapshot):
    games = snapshot.get("games", [])

    # Platform-wide drift: all games' daily visits, second half over first.
    first = second = 0
    for g in games:
        d = g.get("daily_visits") or []
        h = max(1, len(d) // 2)
        first += sum(d[:h])
        second += sum(d[h:])
    drift = (second / first) if first > 0 else 1.0

    scored = []
    growing = 0
    established = 0
    for g in games:
        if g.get("visits", ELIGIBLE_MAX) >= ELIGIBLE_MAX:
            continue
        scored.append((game_score(g), g["id"]))
        # Third gate signal: how many established games are still growing.
        # A dead week is weak across the board, not just low on drift.
        d = g.get("daily_visits") or []
        if sum(1 for v in d if v > 0) >= 7:
            established += 1
            h = max(1, len(d) // 2)
            if min(log_slope(d[:h]), log_slope(d[h:])) > 0.02:
                growing += 1
    if not scored:
        return []
    # Highest score first; id breaks ties deterministically.
    scored.sort(key=lambda t: (-t[0], t[1]))

    top = scored[0][0]
    grow_share = (growing / established) if established else 0.0
    # Dead week only when ALL THREE signals agree it is dead: low platform
    # drift, a weak best candidate, and almost no established game growing.
    # Any one signal holding out keeps the week alive, so a quiet week
    # whose drift dips, or a normal week whose best score is modest, is
    # not wrongly emptied.
    if drift < GATE_DRIFT and top < GATE_TOP and grow_share < GATE_GROW:
        return []  # dead week: nothing broke out, empty list only passes

    strong = sum(1 for s, _ in scored if s > STRONG_SCORE)
    k = int(round(LIST_FRAC * strong))
    if strong >= 10:
        # A viral week has more than 10 breakouts, so the score denominator
        # is capped at 10 ranks: take the full list, extra picks are free.
        k = 10
    k = max(2, min(10, k))
    return [gid for _, gid in scored[:k]]


def main():
    in_dir = os.environ.get("MAKEFUN_INPUT_DIR", "/input")
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    try:
        names = sorted(
            f for f in os.listdir(in_dir) if f.endswith(".in")
        )
    except OSError:
        names = []
    case_id = names[0][:-3] if names else "case"
    ranked = []
    try:
        with open(os.path.join(in_dir, names[0]), "r", encoding="utf-8") as fh:
            snapshot = json.load(fh)
        ranked = rank_snapshot(snapshot)
    except Exception:
        ranked = []
    os.makedirs(out_dir, exist_ok=True)
    out_path = os.path.join(out_dir, case_id + ".out")
    with open(out_path, "w", encoding="utf-8") as fh:
        fh.write(json.dumps({"ranked": ranked}) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
