#!/usr/bin/env python3
"""Undervisited Radar: forecast which small games break out in 30 days.

A robust log-linear trend forecast (growth decaying toward the platform
drift, persistence scaled by favorites/session staying power) feeds a
logistic breakout model calibrated on the practice snapshots, together
with level, slope, age (new games up, >60 days almost never), and
mean-reversion terms. The week regime is read from established games
(median slope + share growing): a dead regime returns an empty list, a
hot regime returns ten picks, otherwise the count follows the expected
number of breakouts.
"""
import json, math, os, sys


def median(xs):
    s = sorted(xs)
    n = len(s)
    return s[n // 2] if n % 2 else 0.5 * (s[n // 2 - 1] + s[n // 2])


def fit_slope(days):
    """Robust weighted log-linear fit; returns (slope/day, level at last day)."""
    pts = [(i, math.log(d + 20.0)) for i, d in enumerate(days) if d > 0]
    if not pts:
        return 0.0, 0.0
    if len(pts) == 1:
        return 0.0, float(days[pts[0][0]])
    t_last = len(days) - 1
    w = [0.88 ** (t_last - t) for t, _ in pts]
    slope = level = 0.0
    for _ in range(3):  # Huber-style reweighting tames one-day spikes
        sw = sum(w)
        mt = sum(wi * t for wi, (t, _) in zip(w, pts)) / sw
        my = sum(wi * y for wi, (_, y) in zip(w, pts)) / sw
        den = sum(wi * (t - mt) ** 2 for wi, (t, _) in zip(w, pts))
        slope = (sum(wi * (t - mt) * (y - my) for wi, (t, y) in zip(w, pts)) / den
                 if den > 0 else 0.0)
        level = math.exp(my + slope * (t_last - mt)) - 20.0
        w = [wi / (1.0 + max(0.0, abs(y - (my + slope * (t - mt))) - 0.35) * 3.0)
             for wi, (t, y) in zip(w, pts)]
    return slope, max(level, 0.0)


def platform_drift(games):
    """Week regime from established games: total-volume and median slope."""
    est = [g for g in games if g["visits"] >= 25000 and len(g["daily_visits"]) >= 7]
    pool = est or games
    n = max(len(g["daily_visits"]) for g in pool)
    totals = [sum(g["daily_visits"][i] for g in pool if i < len(g["daily_visits"]))
              for i in range(n)]
    slope_total, _ = fit_slope(totals)
    slopes = [fit_slope(g["daily_visits"])[0] for g in pool
              if sum(g["daily_visits"]) > 0]
    slope_med = median(slopes) if slopes else 0.0
    return max(-0.035, min(0.035, 0.55 * slope_total + 0.45 * slope_med))


def zscores(values):
    med = median(values)
    mad = median([abs(v - med) for v in values]) or 1e-9
    return [max(-2.0, min(2.0, (v - med) / (1.4826 * mad))) for v in values]


def forecast(game, drift, stay_z):
    days_all = game["daily_visits"]
    age = game.get("days_since_release", len(days_all))
    days = days_all[-age:] if 0 < age < len(days_all) else days_all
    slope, level = fit_slope(days)
    recent = days[-3:]
    level = math.sqrt(max(level, 1.0) * max(median(recent), 1.0)) if recent else level
    # Recent slope matters most for spikes/fading; blend with the full window.
    if len(days) >= 7:
        slope_recent, _ = fit_slope(days[-7:])
        slope = 0.45 * slope + 0.55 * slope_recent
    # Shrink noisy slopes (few days, tiny volume) toward the platform drift.
    trust = min(1.0, len([d for d in days if d > 0]) / 10.0) * \
        min(1.0, (level + 50.0) / 400.0)
    slope = drift + trust * (slope - drift)
    slope = max(-0.16, min(0.28, slope))
    tau = 11.0 * math.exp(0.35 * stay_z)
    if slope > 0.12:
        tau *= 0.65  # very fast growth saturates sooner
    if age > 60:
        tau *= 0.8
    total, cur = 0.0, level
    for t in range(1, 31):
        g = drift + (slope - drift) * math.exp(-t / tau)
        cur *= math.exp(max(-0.2, min(0.3, g)))
        total += min(cur, 30000.0)
    return total


# Logistic coefficients calibrated on the 12 practice snapshots
# (leave-one-snapshot-out mean score 0.68 vs 0.19 for the v1 heuristic).
COEF = [-0.4085, 1.8961, 1.1850, 0.8615, -0.9204, 0.6100, 0.6103,
        0.5150, 0.3088, 0.6064, -1.8739, 2.4449, -0.5006, -4.1271,
        -1.4477, -0.1599]


def pick(games):
    if not games:
        return []
    drift = platform_drift(games)
    est = [g for g in games if g["visits"] >= 25000] or games
    med_est = median([fit_slope(g["daily_visits"])[0] for g in est])
    frac_grow = sum(1 for g in est
                    if sum(g["daily_visits"][-3:]) > sum(g["daily_visits"][:3])
                    ) / len(est)
    regime_idx = med_est / 0.01 + (frac_grow - 0.35) / 0.15
    if regime_idx < -2.3:
        return []  # dead week: only an empty list scores
    fav_z = zscores([g["favorites"] / max(g["visits"], 1) for g in games])
    ses_z = zscores([g.get("avg_session_min", 0.0) for g in games])
    scored = []
    for g, fz, sz in zip(games, fav_z, ses_z):
        if g["visits"] >= 25000:
            continue
        d = g["daily_visits"]
        age = g.get("days_since_release", len(d))
        stay = 0.6 * fz + 0.4 * sz
        ratio = forecast(g, drift, stay) / max(100000 - g["visits"], 1)
        slope, level = fit_slope(d)
        slope7 = fit_slope(d[-7:])[0]
        m3 = sum(d[-3:]) / max(len(d[-3:]), 1)
        early = sum(d[:7]) / max(len(d[:7]), 1)
        prev3 = sum(d[-6:-3]) / 3.0 if len(d) >= 6 else early
        feats = [math.log(max(ratio, 1e-3)), math.log1p(level),
                 slope * 5, slope7 * 5, med_est * 50, frac_grow, fz, sz,
                 math.log1p(age), g["visits"] / 25000.0,
                 1.0 if age <= 5 else 0.0,
                 math.log((m3 + 10) / (early + 10)),
                 1.0 if age > 60 else 0.0, math.log1p(m3),
                 math.log((m3 + 10) / (prev3 + 10))]
        logit = COEF[0] + sum(c * x for c, x in zip(COEF[1:], feats))
        scored.append((1.0 / (1.0 + math.exp(-max(-30.0, min(30.0, logit)))),
                       g["id"]))
    scored.sort(key=lambda x: (-x[0], x[1]))
    if not scored:
        return []
    sum_p = sum(p for p, _ in scored)
    if regime_idx > 3.5 or sum_p >= 8:
        k = 10
    else:
        k = max(3, min(7, round(sum_p) + 1))
    return [gid for _, gid in scored[:k]]

def main():
    in_dir = os.environ.get("MAKEFUN_INPUT_DIR", "/input")
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    if len(sys.argv) > 1:
        in_path = sys.argv[1]
    else:
        names = sorted(f for f in os.listdir(in_dir) if f.endswith(".in"))
        in_path = os.path.join(in_dir, names[0])
    with open(in_path, encoding="utf-8-sig") as fh:
        snapshot = json.load(fh)
    ranked = pick(snapshot.get("games", []))
    if len(sys.argv) > 2:
        out_path = sys.argv[2]
    else:
        stem = os.path.splitext(os.path.basename(in_path))[0]
        out_path = os.path.join(out_dir, stem + ".out")
    os.makedirs(os.path.dirname(out_path) or ".", exist_ok=True)
    with open(out_path, "w", encoding="utf-8") as fh:
        json.dump({"ranked": ranked}, fh)
        fh.write("\n")


if __name__ == "__main__":
    main()
