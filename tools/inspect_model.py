"""The model's own arithmetic on a case: the window, the common path, the spread.

Usage: python3.13 tools/inspect_model.py [refresh_hours] [shape]
"""

import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import model  # noqa: E402
from simulate import Cohort, calibrate, load_snapshot, make_case  # noqa: E402

SHAPES = {
    "lognormal": dict(gamma=0.8, spread=0.9, shape="lognormal"),
    "exponential": dict(gamma=0.8, spread=0.9, shape="exponential"),
    "surge": dict(gamma=0.8, spread=0.9, shape="surge"),
}


def main():
    refresh = float(sys.argv[1]) if len(sys.argv) > 1 else 24.0
    shape = sys.argv[2] if len(sys.argv) > 2 else "lognormal"
    rates, players = load_snapshot()
    cohort = calibrate(Cohort(**SHAPES[shape]), rates, players)
    case, answer = make_case(cohort, refresh_every=refresh)
    history = case["history"]
    trophies = case["trophies"]
    states = model.after_rebuild(model.collect_states(history))
    age = states[-1].moment
    window = [s for s in states if s.moment >= age - model.WINDOW_HOURS]
    if len(window) < model.MIN_STATES:
        window = [s for s in states if s.moment >= age - model.WIDER_HOURS]
    if len(window) < model.MIN_STATES and len(states) > model.MIN_STATES:
        window = states[-model.MIN_STATES:]
    xs = [math.log(1 + max(s.moment, 0)) for s in window]
    x_last = math.log(1 + max(age, 0))
    x_target = math.log(1 + max(model.parse_moment(case["target"]), 0))
    span = xs[-1] - xs[0]
    reach = x_target - x_last
    path = model.common_path(window, trophies)
    _, slope, residual = model.fit_line(xs, path)
    shift = model.DAMPING * slope * reach
    print(f"window states: {len(window)} at t {[round(s.moment, 2) for s in window]}")
    print(f"span {span:.3f} log-hours, reach {reach:.3f} log-hours, factor {reach / span:.2f}")
    print(f"common path {[round(p, 3) for p in path]}")
    print(f"common slope {slope:.3f}/log-hour, residual {residual:.3f}, shift {shift:.3f}")
    print(f"level of a censored trophy: {model.LOGIT_FLOOR - model.DEPTH:.3f}, "
          f"middle {model.LOGIT_FLOOR - model.DEPTH + model.CENSOR_GAIN * slope * reach:.3f}")
    now = history[-1]["rates"]
    for index in (2, 36, 19):
        print(f"trophy {index + 1}: now {now[index]:.2f} truth {answer[index]:.2f}")


if __name__ == "__main__":
    main()
