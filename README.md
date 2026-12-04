# Undervisited Radar — Regime-Aware Breakout Forecaster

[![make.fun · u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4](https://make.fun/badge/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4.svg)](https://make.fun/bounty/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4?utm_source=github&utm_medium=readme&utm_campaign=u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4)
[![rank](https://make.fun/badge/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4/heruruben-hub/undervisited-radar-20261204/rank.svg)](https://make.fun/bounty/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4)
[![reward](https://make.fun/badge/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4/heruruben-hub/undervisited-radar-20261204/reward.svg)](https://make.fun/bounty/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4?utm_source=github&utm_medium=readme&utm_campaign=u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4)

Forecasts which small games (under 25k visits) will break out past 100k
visits within 30 days, and ranks up to ten picks — or none.

## Method

- **Trend forecast**: a robust (Huber-reweighted, recency-weighted)
  log-linear fit of each game's 14 daily visit counts; growth decays
  toward the platform drift read from established games, with a
  persistence time scaled by staying-power signals (favorites ratio,
  average session length).
- **Breakout model**: the forecast 30-day visits relative to the visits
  still needed feeds a logistic model calibrated on the 12 practice
  snapshots, together with fitted level vs. recent mean, full-window and
  recent slopes (recent spikes mean-revert), favorites/session z-scores,
  current visits, and age — brand-new games (≤5 days) get a boost, games
  older than 60 days almost never break out in practice (0 of 868).
- **Week regime**: established games reveal the regime (median slope +
  share growing). The practice snapshots cluster into dead weeks
  (0 breakouts — only an empty list scores), normal weeks (2–7), and hot
  weeks (14–16). Dead regime → empty list; hot regime → ten picks;
  otherwise the pick count follows the model's expected breakout count.

Deterministic, standard library only, ~0.1 s per snapshot. Reads
`/input/<id>.in`, writes `/output/<id>.out`
(`MAKEFUN_INPUT_DIR` / `MAKEFUN_OUTPUT_DIR` override).

## Practice scores

Official formula (correct pick at rank *i* earns `1/log2(i+1)`, divided
by the weight sum over `max(picks, min(10, breakouts))`; empty weeks
score only for an empty list):

| Snapshot | Breakouts | Picks | Score |
|---|---|---|---|
| p01 | 2 | 3 | 0.2346 |
| p02 | 2 | 4 | 0.3904 |
| p03 | 3 | 3 | 0.7654 |
| p04 | 5 | 5 | 0.5531 |
| p05 | 4 | 5 | 0.6548 |
| p06 | 7 | 5 | 0.4292 |
| p07 | 15 | 10 | 0.7015 |
| p08 | 14 | 10 | 0.9306 |
| p09 | 16 | 10 | 0.6628 |
| p10 | 0 | 0 | 1.0000 |
| p11 | 0 | 0 | 1.0000 |
| p12 | 0 | 0 | 1.0000 |
| **Mean** | | | **0.6935** |

Leave-one-snapshot-out cross-validation of the same procedure gives a
mean of 0.6765, versus 0.1872 for the initial heuristic version.

Built for make.fun — join via https://make.fun/r/kh6903y0
