"""Score forecasters on simulated launches, against the two house baselines.

The scorer's rule, from the rules: every trophy and every level is one item, its
loss is 2 x max(tau x d, (tau - 1) x d) with d = logit(y) - logit(q), and a
forecast's loss is the mean of its items. Lower is better.

Usage: python3.13 tools/backtest.py
"""

import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import model  # noqa: E402
from simulate import CHECKPOINT, TARGET, Cohort, calibrate, load_snapshot, make_case  # noqa: E402

LEVELS = [0.05, 0.25, 0.5, 0.75, 0.95]
Z = [-1.645, -0.674, 0.0, 0.674, 1.645]
SIGMA = 0.5  # the house baseline's spread, in logit units per square root day


def logit(pct):
    p = min(99.99, max(0.01, pct)) / 100.0
    return math.log(p / (1 - p))


def inv_logit(value):
    if value >= 9.210340371976182:
        return 99.99
    if value <= -9.210340371976182:
        return 0.01
    return 100.0 / (1.0 + math.exp(-value))


def pinball_loss(forecast, answer, subset=None):
    """The mean loss over every trophy and level.

    `subset` is a set of trophy ids to count; None counts them all.
    """
    rows = {row["id"]: row["q"] for row in forecast["trophies"]}
    total = 0.0
    count = 0
    for index, value in enumerate(answer):
        row = rows.get(index + 1)
        if row is None:
            continue
        if subset is not None and (index + 1) not in subset:
            continue
        y = logit(value)
        for level, q in zip(LEVELS, row):
            d = y - logit(q)
            total += 2 * max(level * d, (level - 1) * d)
            count += 1
    return total / max(count, 1)


def house_baseline(case):
    """The house baseline: the rate stays where the last read put it."""
    last = case["history"][-1]
    spread = SIGMA * math.sqrt(case["horizon_minutes"] / 1440.0)
    rows = []
    for index, trophy in enumerate(case["trophies"]):
        rate = last["rates"][index]
        value = logit(rate) if rate is not None else logit(0)
        rows.append({"id": trophy["id"], "q": [inv_logit(value + z * spread) for z in Z]})
    return {"trophies": rows}


def house_curve_baseline(case):
    """The house curve baseline: a line through the logit rate over the last day."""
    last = case["history"][-1]
    age = model.parse_moment(last["at"])
    window = [h for h in case["history"] if h["at"] >= stamp(age - 24)]
    if len(window) < 3:
        return house_baseline(case)
    spread = SIGMA * math.sqrt(case["horizon_minutes"] / 1440.0)
    target_x = math.log(1 + max(model.parse_moment(case["target"]), 0))
    rows = []
    for index, trophy in enumerate(case["trophies"]):
        xs, ys = [], []
        for read in window:
            rate = read["rates"][index]
            if rate is None:
                continue
            xs.append(math.log(1 + max(model.parse_moment(read["at"]), 0)))
            ys.append(logit(rate))
        if len(xs) < 3:
            rows.append({"id": trophy["id"], "q": [last["rates"][index]] * 5})
            continue
        intercept, slope, residual = model.fit_line(xs, ys)
        value = intercept + slope * target_x
        sigma = math.sqrt(spread * spread + residual * residual)
        rows.append({"id": trophy["id"], "q": [inv_logit(value + z * sigma) for z in Z]})
    return {"trophies": rows}


def stamp(hours):
    from simulate import stamp as s
    return s(hours)


def my_model(case):
    return model.forecast_case(case)


def coverage(forecast, answer):
    """The share of trophies whose 5% to 95% band holds the rate."""
    rows = {row["id"]: row["q"] for row in forecast["trophies"]}
    hits = 0
    for index, value in enumerate(answer):
        row = rows.get(index + 1)
        if row and logit(row[0]) <= logit(value) <= logit(row[4]):
            hits += 1
    return hits / max(len(answer), 1)


def typical_miss(forecast, answer):
    """The mean distance between the median forecast and the rate, in points."""
    rows = {row["id"]: row["q"] for row in forecast["trophies"]}
    total = 0.0
    for index, value in enumerate(answer):
        row = rows.get(index + 1)
        if row:
            total += abs(row[2] - value)
    return total / max(len(answer), 1)


SCENARIOS = [
    ("lognormal g0.8 s0.9", dict(gamma=0.8, spread=0.9, shape="lognormal")),
    ("lognormal g0.3 s0.6", dict(gamma=0.3, spread=0.6, shape="lognormal")),
    ("lognormal g1.3 s1.2", dict(gamma=1.3, spread=1.2, shape="lognormal")),
    ("exponential g0.8", dict(gamma=0.8, spread=0.9, shape="exponential")),
    ("weibull g0.8", dict(gamma=0.8, spread=0.9, shape="weibull")),
    ("bursty g0.8", dict(gamma=0.8, spread=0.9, shape="burst")),
]


def main():
    rates, players = load_snapshot()
    results = {}
    for name, params in SCENARIOS:
        cohort = calibrate(Cohort(**params), rates, players)
        for refresh in (4.0, 8.0):
            case, answer = make_case(cohort, refresh_every=refresh)
            key = f"{name} refresh {refresh}h"
            for label, forecast in (
                ("house baseline", house_baseline(case)),
                ("house curve", house_curve_baseline(case)),
                ("mine", my_model(case)),
            ):
                results.setdefault(key, {})[label] = (
                    pinball_loss(forecast, answer),
                    coverage(forecast, answer),
                    typical_miss(forecast, answer),
                )
    header = f"{'scenario':<32} {'baseline':>18} {'house curve':>18} {'mine':>18}"
    print(header)
    print("-" * len(header))
    totals = {}
    for key, row in results.items():
        cells = []
        for label in ("house baseline", "house curve", "mine"):
            loss, cov, miss = row[label]
            totals.setdefault(label, []).append(loss)
            cells.append(f"{loss:8.3f} c{cov:.2f} m{miss:4.1f}")
        print(f"{key:<32} " + " ".join(f"{c:>18}" for c in cells))
    print("-" * len(header))
    cells = []
    for label in ("house baseline", "house curve", "mine"):
        values = totals[label]
        cells.append(f"{sum(values) / len(values):8.3f}")
    print(f"{'MEAN':<32} " + " ".join(f"{c:>18}" for c in cells))


if __name__ == "__main__":
    main()
