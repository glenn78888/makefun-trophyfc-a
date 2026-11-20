"""Sweep the model's constants over the scenario family, with the loss split.

The scenarios are the simulator's own, so a sharp optimum here would be a sign of
fitting the simulator rather than the game. The table is read for flat regions:
a setting that is good everywhere is worth more than one that wins by a lot in a
single scenario.

Usage: python3.13 tools/sweep2.py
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

REFRESHES = (4.0, 8.0, 16.0, 24.0)


def build():
    """Every scenario's case and answer, ready to score."""
    rates, players = load_snapshot()
    built = []
    for name, params in SCENARIOS:
        cohort = calibrate(Cohort(**params), rates, players)
        for refresh in REFRESHES:
            case, answer = make_case(cohort, refresh_every=refresh)
            now = case["history"][-1]["rates"]
            visible = {i + 1 for i, r in enumerate(now) if r is not None and r > 0.011 and r < 99.99}
            floor = {i + 1 for i, r in enumerate(now) if r is not None and r <= 0.011}
            built.append((f"{name} r{refresh}", case, answer, visible, floor))
    return built


def score(built):
    """The mean loss over every scenario, and its worst case."""
    losses = []
    for name, case, answer, visible, floor in built:
        losses.append(pinball_loss(model.forecast_case(case), answer))
    return sum(losses) / len(losses), max(losses)


def main():
    built = build()
    for label, forecast_of in (("house baseline", house_baseline), ("house curve", house_curve_baseline)):
        losses = [pinball_loss(forecast_of(case), answer)
                  for name, case, answer, visible, floor in built]
        print(f"{label:<24} mean {sum(losses) / len(losses):6.3f}  worst {max(losses):6.3f}")

    def sweep(title, attribute, values, restore):
        print(f"\n{title}")
        for value in values:
            setattr(model, attribute, value)
            mean, worst = score(built)
            print(f"  {attribute} = {value:6.2f}: mean {mean:.3f} worst {worst:.3f}")
        setattr(model, attribute, restore)

    sweep("HALF_LIFE", "HALF_LIFE", (4.0, 8.0, 12.0, 18.0, 24.0, 36.0), 12.0)
    sweep("DAMPING", "DAMPING", (0.5, 0.65, 0.85, 1.0, 1.2), 0.85)
    sweep("TREND_DOUBT", "TREND_DOUBT", (0.25, 0.5, 0.75, 1.0), 0.5)
    sweep("DEPTH", "DEPTH", (0.0, 0.35, 0.7, 1.2), 0.35)
    sweep("CENSOR_GAIN", "CENSOR_GAIN", (0.8, 1.0, 1.2, 1.5), 1.2)
    sweep("ASYMMETRY_UP", "ASYMMETRY_UP", (1.0, 1.25, 1.5), 1.25)
    sweep("ASYMMETRY_DOWN", "ASYMMETRY_DOWN", (0.5, 0.75, 1.0), 0.75)

    print("\nper scenario at the chosen setting")
    for name, case, answer, visible, floor in built:
        mine = pinball_loss(model.forecast_case(case), answer)
        line = pinball_loss(house_curve_baseline(case), answer)
        flat = pinball_loss(house_baseline(case), answer)
        print(f"  {name:<22} mine {mine:6.3f}  curve {line:6.3f}  flat {flat:6.3f}")


if __name__ == "__main__":
    main()
