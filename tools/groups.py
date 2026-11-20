"""The loss split by group: the trophies that print a rate and the ones at the floor.

Most of the page's trophies print 0.00% or 0.01% at this point in the launch,
so the two groups are tuned apart: the visible ones answer what the population's
movement does to a rate, the floor ones answer whether a rate anyone has earned
yet crosses the floor at all.

Usage: python3.13 tools/groups.py
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import model  # noqa: E402
from backtest import house_baseline, house_curve_baseline, pinball_loss  # noqa: E402
from simulate import Cohort, calibrate, load_snapshot, make_case  # noqa: E402

SCENARIOS = [
    ("lognormal g0.8", dict(gamma=0.8, spread=0.9, shape="lognormal")),
    ("lognormal g0.3", dict(gamma=0.3, spread=0.6, shape="lognormal")),
    ("lognormal g1.3", dict(gamma=1.3, spread=1.2, shape="lognormal")),
    ("lognormal g1.8", dict(gamma=1.8, spread=0.9, shape="lognormal")),
    ("exponential", dict(gamma=0.8, spread=0.9, shape="exponential")),
    ("weibull", dict(gamma=0.8, spread=0.9, shape="weibull")),
    ("surge", dict(gamma=0.8, spread=0.9, shape="surge")),
]


def build():
    rates, players = load_snapshot()
    built = []
    for name, params in SCENARIOS:
        cohort = calibrate(Cohort(**params), rates, players)
        for refresh in (4.0, 8.0):
            case, answer = make_case(cohort, refresh_every=refresh)
            now = case["history"][-1]["rates"]
            visible = {i + 1 for i, r in enumerate(now) if r is not None and r > 0.011 and r < 99.99}
            floor = {i + 1 for i, r in enumerate(now) if r is not None and r <= 0.011}
            built.append((f"{name} r{refresh}", case, answer, visible, floor))
    return built


def report(built, label, forecast_of):
    """The mean loss over the visible trophies and over the floor ones."""
    visible = []
    floor = []
    for name, case, answer, ids_visible, ids_floor in built:
        forecast = forecast_of(case)
        visible.append(pinball_loss(forecast, answer, ids_visible))
        floor.append(pinball_loss(forecast, answer, ids_floor))
    print(f"{label:<26} visible {sum(visible) / len(visible):6.3f}   floor {sum(floor) / len(floor):6.3f}")


def main():
    built = build()
    report(built, "house baseline", house_baseline)
    report(built, "house curve", house_curve_baseline)
    for value in (0.7, 0.85, 1.0, 1.15):
        model.DAMPING = value
        report(built, f"mine damping {value}", model.forecast_case)
    model.DAMPING = 0.85
    print()
    for depth in (0.0, 0.4, 0.8):
        for gain in (1.0, 1.5, 2.0):
            model.DEPTH = depth
            model.CENSOR_GAIN = gain
            report(built, f"mine depth {depth} gain {gain}", model.forecast_case)


if __name__ == "__main__":
    main()
