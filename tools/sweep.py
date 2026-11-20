"""Sweep the model's constants over the scenario family.

The scenarios are the simulator's own, so a sharp optimum here would be a sign of
fitting the simulator rather than the game. The table is read for flat regions:
a setting that is good everywhere is worth more than one that wins by a lot in a
single scenario.

Usage: python3.13 tools/sweep.py
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import model  # noqa: E402
from backtest import (house_baseline, house_curve_baseline, pinball_loss)  # noqa: E402
from simulate import Cohort, calibrate, load_snapshot, make_case  # noqa: E402

SCENARIOS = [
    ("lognormal g0.8", dict(gamma=0.8, spread=0.9, shape="lognormal")),
    ("lognormal g0.3", dict(gamma=0.3, spread=0.6, shape="lognormal")),
    ("lognormal g1.3", dict(gamma=1.3, spread=1.2, shape="lognormal")),
    ("lognormal g1.8", dict(gamma=1.8, spread=0.9, shape="lognormal")),
    ("exponential", dict(gamma=0.8, spread=0.9, shape="exponential")),
    ("weibull", dict(gamma=0.8, spread=0.9, shape="weibull")),
    ("surge g0.8", dict(gamma=0.8, spread=0.9, shape="surge")),
]

REFRESHES = (4.0, 8.0)


def build():
    """Every scenario's case and answer, ready to score."""
    rates, players = load_snapshot()
    built = []
    for name, params in SCENARIOS:
        cohort = calibrate(Cohort(**params), rates, players)
        for refresh in REFRESHES:
            case, answer = make_case(cohort, refresh_every=refresh)
            built.append((f"{name} r{refresh}", case, answer))
    return built


def score(built, mine=None):
    """The mean loss of the model over every scenario, and its worst case."""
    losses = []
    for name, case, answer in built:
        forecast = mine(case) if mine else model.forecast_case(case)
        losses.append(pinball_loss(forecast, answer))
    return sum(losses) / len(losses), max(losses)


def main():
    built = build()
    base = score(built, lambda case: house_baseline(case))
    curve = score(built, house_curve_baseline)
    print(f"house baseline: mean {base[0]:.3f} worst {base[1]:.3f}")
    print(f"house curve:    mean {curve[0]:.3f} worst {curve[1]:.3f}")

    print("\nDAMPING")
    for value in (0.5, 0.65, 0.85, 1.0, 1.2, 1.5):
        model.DAMPING = value
        mean, worst = score(built)
        print(f"  {value:5.2f}: mean {mean:.3f} worst {worst:.3f}")

    print("\nWINDOW_HOURS")
    model.DAMPING = 0.85
    for value in (12.0, 24.0, 36.0, 48.0, 72.0, 10000.0):
        model.WINDOW_HOURS = value
        mean, worst = score(built)
        print(f"  {value:8.1f}: mean {mean:.3f} worst {worst:.3f}")

    print("\nDEPTH")
    model.WINDOW_HOURS = 48.0
    for value in (0.0, 0.4, 0.8, 1.5, 2.5):
        model.DEPTH = value
        mean, worst = score(built)
        print(f"  {value:5.2f}: mean {mean:.3f} worst {worst:.3f}")

    print("\nCENSOR_GAIN")
    model.DEPTH = 0.8
    for value in (0.0, 0.5, 1.0, 1.5, 2.0):
        model.CENSOR_GAIN = value
        mean, worst = score(built)
        print(f"  {value:5.2f}: mean {mean:.3f} worst {worst:.3f}")

    model.CENSOR_GAIN = 1.0
    print("\nper scenario at the chosen setting")
    for name, case, answer in built:
        mine = pinball_loss(model.forecast_case(case), answer)
        line = pinball_loss(house_curve_baseline(case), answer)
        flat = pinball_loss(house_baseline(case), answer)
        print(f"  {name:<22} mine {mine:6.3f}  curve {line:6.3f}  flat {flat:6.3f}")


if __name__ == "__main__":
    main()
