"""The headline comparison: the model against the two house baselines.

Prints the contest's own loss (mean pinball loss on the logit scale) for the
house baseline, the house curve baseline and this entry, over every simulated
launch, and the coverage and the typical miss each one gets.

Usage: python3.13 tools/summary.py
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import model  # noqa: E402
from backtest import (coverage, house_baseline, house_curve_baseline, pinball_loss,  # noqa: E402
                      typical_miss)
from simulate import Cohort, calibrate, load_snapshot, make_case  # noqa: E402

SCENARIOS = [
    ("lognormal g0.8 s0.9", dict(gamma=0.8, spread=0.9, shape="lognormal")),
    ("lognormal g0.3 s0.6", dict(gamma=0.3, spread=0.6, shape="lognormal")),
    ("lognormal g1.3 s1.2", dict(gamma=1.3, spread=1.2, shape="lognormal")),
    ("lognormal g1.8 s0.9", dict(gamma=1.8, spread=0.9, shape="lognormal")),
    ("exponential", dict(gamma=0.8, spread=0.9, shape="exponential")),
    ("weibull", dict(gamma=0.8, spread=0.9, shape="weibull")),
    ("surge", dict(gamma=0.8, spread=0.9, shape="surge")),
    ("bursty", dict(gamma=0.8, spread=0.9, shape="burst")),
]


def main():
    rates, players = load_snapshot()
    results = {"house baseline": [], "house curve": [], "mine": []}
    covers = {"house baseline": [], "house curve": [], "mine": []}
    misses = {"house baseline": [], "house curve": [], "mine": []}
    for name, params in SCENARIOS:
        cohort = calibrate(Cohort(**params), rates, players)
        for refresh in (4.0, 8.0, 16.0, 24.0):
            case, answer = make_case(cohort, refresh_every=refresh)
            for label, forecast in (("house baseline", house_baseline(case)),
                                    ("house curve", house_curve_baseline(case)),
                                    ("mine", model.forecast_case(case))):
                results[label].append(pinball_loss(forecast, answer))
                covers[label].append(coverage(forecast, answer))
                misses[label].append(typical_miss(forecast, answer))
    print(f"{len(results['mine'])} simulated launches")
    print(f"{'forecast':<16} {'loss':>8} {'worst':>8} {'coverage':>9} {'miss':>7}")
    for label in ("house baseline", "house curve", "mine"):
        values = results[label]
        print(f"{label:<16} {sum(values) / len(values):8.3f} {max(values):8.3f} "
              f"{sum(covers[label]) / len(covers[label]):9.2f} "
              f"{sum(misses[label]) / len(misses[label]):7.2f}")


if __name__ == "__main__":
    main()
