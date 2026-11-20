"""How a simulated launch moves: the move over the fitting window and over the horizon.

The model extrapolates a window's move to the target, so the ratio between the
two decides how much of the future a window can explain.

Usage: python3.13 tools/shape.py
"""

import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from simulate import Cohort, calibrate, load_snapshot, make_case, page_state  # noqa: E402

SCENARIOS = {
    "lognormal": dict(gamma=0.8, spread=0.9, shape="lognormal"),
    "lognormal-flat": dict(gamma=0.3, spread=0.6, shape="lognormal"),
    "lognormal-sharp": dict(gamma=1.3, spread=1.2, shape="lognormal"),
    "exponential": dict(gamma=0.8, spread=0.9, shape="exponential"),
    "weibull": dict(gamma=0.8, spread=0.9, shape="weibull"),
    "fast-dilution": dict(gamma=1.8, spread=0.9, shape="lognormal"),
}


def lg(pct):
    p = min(99.99, max(0.01, pct)) / 100.0
    return math.log(p / (1 - p))


def main():
    rates, players = load_snapshot()
    print(f"{'scenario':<18} {'move48':>8} {'move108':>8} {'ratio':>7} {'move/now':>9} "
          f"{'censored':>9} {'A now':>7} {'A target':>9}")
    for name, params in SCENARIOS.items():
        cohort = calibrate(Cohort(**params), rates, players)
        case, answer = make_case(cohort, refresh_every=6.0)
        history = case["history"]
        checkpoint = case["history"][-1]["at"]
        window = [h for h in history if h["at"] >= stamp_of(59.5 - 48)]
        first = window[0]["rates"]
        now = history[-1]["rates"]
        move48 = sum(lg(b) - lg(a) for a, b in zip(first, now)) / len(now)
        move108 = sum(lg(b) - lg(a) for a, b in zip(now, answer)) / len(answer)
        censored = sum(1 for r in now if r <= 0.01)
        print(f"{name:<18} {move48:8.2f} {move108:8.2f} {move108 / max(move48, 1e-9):7.2f} "
              f"{move108:9.2f} {censored:9d} {sum(now) / 100:7.2f} {sum(answer) / 100:9.2f}")


def stamp_of(hours):
    from simulate import stamp
    return stamp(hours)


if __name__ == "__main__":
    main()
