"""Where the loss comes from: the median forecast, or the spread around it.

For each scenario this prints how far the truth actually moves (in logit units),
how far the forecast's median sits from it, how wide the forecast's own spread
is, and what the loss would be if the spread were scaled by different factors.
A forecaster that is centred well but spread wrongly is a different problem
from one that is centred badly.

Usage: python3.13 tools/diagnose.py
"""

import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import model  # noqa: E402
from backtest import (LEVELS, Z, house_baseline, house_curve_baseline, inv_logit,  # noqa: E402
                      logit, pinball_loss)
from simulate import Cohort, calibrate, load_snapshot, make_case  # noqa: E402

SCENARIOS = [
    ("lognormal g0.8 s0.9", dict(gamma=0.8, spread=0.9, shape="lognormal")),
    ("lognormal g0.3 s0.6", dict(gamma=0.3, spread=0.6, shape="lognormal")),
    ("lognormal g1.3 s1.2", dict(gamma=1.3, spread=1.2, shape="lognormal")),
    ("exponential g0.8", dict(gamma=0.8, spread=0.9, shape="exponential")),
    ("weibull g0.8", dict(gamma=0.8, spread=0.9, shape="weibull")),
]


def spread_of(forecast):
    """The typical half-width of a forecast's quantiles, in logit units."""
    widths = []
    for row in forecast["trophies"]:
        widths.append((logit(row["q"][4]) - logit(row["q"][0])) / (2 * 1.645))
    return sum(widths) / max(len(widths), 1)


def rescale(forecast, factor):
    """A forecast with every quantile's distance from the median scaled."""
    rows = []
    for row in forecast["trophies"]:
        median = logit(row["q"][2])
        quantiles = [inv_logit(median + (logit(q) - median) * factor) for q in row["q"]]
        rows.append({"id": row["id"], "q": quantiles})
    return {"trophies": rows}


def median_error(forecast, answer):
    """The mean distance of the forecast's median from the truth, in logit units."""
    rows = {row["id"]: row["q"] for row in forecast["trophies"]}
    total = 0.0
    for index, value in enumerate(answer):
        row = rows.get(index + 1)
        if row:
            total += abs(logit(value) - logit(row[2]))
    return total / max(len(answer), 1)


def main():
    rates, players = load_snapshot()
    factors = [0.0, 0.5, 1.0, 1.5, 2.0, 3.0]
    print(f"{'scenario':<26} {'move':>6} {'mine med':>9} {'mine sig':>9} {'curve sig':>10} "
          + " ".join(f"{'x' + str(f):>7}" for f in factors))
    for name, params in SCENARIOS:
        cohort = calibrate(Cohort(**params), rates, players)
        case, answer = make_case(cohort, refresh_every=6.0)
        moves = [abs(logit(y) - logit(case["history"][-1]["rates"][i]))
                 for i, y in enumerate(answer)]
        move = sum(moves) / len(moves)
        mine = model.forecast_case(case)
        curve = house_curve_baseline(case)
        base = house_baseline(case)
        cells = []
        for factor in factors:
            cells.append(f"{pinball_loss(rescale(mine, factor), answer):7.3f}")
        print(f"{name:<26} {move:6.2f} {median_error(mine, answer):9.2f} {spread_of(mine):9.2f} "
              f"{spread_of(curve):10.2f} " + " ".join(cells)
              + f"   base {pinball_loss(base, answer):.3f} curve {pinball_loss(curve, answer):.3f}")


if __name__ == "__main__":
    main()
