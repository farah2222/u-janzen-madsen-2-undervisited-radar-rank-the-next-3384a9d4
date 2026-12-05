# u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4
[![make.fun · u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4](https://make.fun/badge/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4.svg)](https://make.fun/bounty/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4?utm_source=github&utm_medium=readme&utm_campaign=u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4)
[![rank](https://make.fun/badge/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4/farah2222/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4/rank.svg)](https://make.fun/bounty/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4)
[![reward](https://make.fun/badge/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4/farah2222/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4/reward.svg)](https://make.fun/bounty/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4?utm_source=github&utm_medium=readme&utm_campaign=u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4)

## Undervisited Radar: Rank the Next Roblox Breakout

An offline forecaster for make.fun's **"Undervisited Radar: Rank the Next Roblox Breakout"** bounty: it reads one snapshot of Roblox game records and ranks the games under 25,000 visits most likely to pass 100,000 visits within the next 30 days.

**How it works**

- **Level:** the median of each game's last 3 daily visits (spike-resistant) against the daily rate it would need to reach 100k.
- **Sustained growth:** for games with a week or more of history, the growth rate is the smaller of the first-half and second-half log-slopes, so a game that only surged in the last few days (a launch burst or one-day spike that fades) is not credited with that surge. New launches get their slope shrunk hard, because a 2–3 day slope is mostly noise.
- **Projection:** the level compounds at the sustained growth rate, decaying day by day, over the 30 days after the snapshot, and is scored in log space against the 100k target.
- **Staying power:** a small bonus from the favorites share and the average session length, which carry the signal that a game keeps its players.
- **Dead-week gate:** the platform-wide drift (all games' daily visits, second week over first) plus the best candidate's score decide whether anything can break out at all — on a dead week the answer is the empty list, the only passing answer there.
- **Adaptive list length:** the shortlist is `round(0.75 × #{candidates})`, clamped to 2–10. Short on quiet weeks, where one wrong extra pick dilutes the score hard when only 2–3 games break out; full 10 on viral weeks, where the denominator is capped at 10 ranks and extra picks are nearly free.

**Run it**

```sh
python3 main.py   # reads /input/<id>.in, writes /output/<id>.out
```

Stdlib only, no network, deterministic, ~50 ms per snapshot — far inside the 2 s cap.

**Practice results** (kit checker, bar 0.4): 13/13 pass — ex1 1.00; quiet weeks 0.46–0.72; viral weeks 0.54–0.86; no-breakout weeks 1.00 (empty list).
