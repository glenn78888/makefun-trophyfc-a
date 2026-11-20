"""The shape of a simulated launch's common path: is the logit rate linear in log time?

The model fits a slope over a window and carries it to the target, so the ratio
between the movement over the window and the movement over the horizon is what
the damping has to get right.

Usage: python3.13 tools/trajectory.py
"""

import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import model  # noqa: E402
from simulate import Cohort, calibrate, load_snapshot, make_case  # noqa: E402

SCENARIOS = {
    "lognormal": dict(gamma=0.8, spread=0.9, shape="lognormal"),
    "lognormal-flat": dict(gamma=0.3, spread=0.6, shape="lognormal"),
    "exponential": dict(gamma=0.8, spread=0.9, shape="exponential"),
    "weibull": dict(gamma=0.8, spread=0.9, shape="weibull"),
}


def lg(pct):
    p = min(99.99, max(0.01, pct)) / 100.0
    return math.log(p / (1 - p))


def main():
    rates, players = load_snapshot()
    for name, params in SCENARIOS.items():
        cohort = calibrate(Cohort(**params), rates, players)
        case, answer = make_case(cohort, refresh_every=6.0)
        history = case["history"]
        # The common path the model sees, over its 24 hour window.
        states = model.collect_states(history)
        last = states[-1]
        window = [s for s in states if s.moment >= last.moment - 24]
        path = model.common_path(window, case["trophies"])
        xs = [math.log(1 + max(s.moment, 0)) for s in window]
        _, slope, _ = model.fit_line(xs, path)
        # The truth's own movement over the horizon, for the same trophies.
        now = history[-1]["rates"]
        moves = []
        for index, rate in enumerate(now):
            if rate is None or rate <= 0.011 or rate >= 99.99:
                continue
            moves.append(lg(answer[index]) - lg(rate))
        truth_move = sum(moves) / len(moves)
        reach = math.log(1 + 168.0) - math.log(1 + last.moment)
        span = xs[-1] - xs[0]
        print(f"{name:<16} common path over window {path[-1]:7.3f} over {span:5.2f} log-hours "
              f"= {slope:6.3f}/log-hour")
        print(f"{'':<16} truth move over horizon {truth_move:7.3f} over {reach:5.2f} log-hours "
              f"= {truth_move / reach:6.3f}/log-hour   ratio to fitted slope: "
              f"{truth_move / max(slope * reach, 1e-9):5.2f}")


if __name__ == "__main__":
    main()
