"""What a simulated launch does to each trophy between the checkpoint and the target.

Prints the rate the page shows now, the rate it shows at the target, and how far
the trophy moves on the logit scale the contest scores, so the model's behaviour
on the censored trophies (the ones printed as 0.00% or 0.01%) can be judged.

Usage: python3.13 tools/truth.py [scenario]
"""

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
}


def main():
    name = sys.argv[1] if len(sys.argv) > 1 else "lognormal"
    rates, players = load_snapshot()
    cohort = calibrate(Cohort(**SCENARIOS[name]), rates, players)
    case, answer = make_case(cohort, refresh_every=6.0)
    now = case["history"][-1]["rates"]
    print(f"scenario {name}: checkpoint rates -> target rates")
    print(f"{'now':>8} {'target':>8} {'dlogit':>8}")
    censored_now = censored_then = 0
    for index, (a, b) in enumerate(zip(now, answer)):
        d = 0.0
        if a > 0 and b > 0:
            import math
            la = math.log(min(99.99, max(0.01, a)) / (100 - min(99.99, max(0.01, a))))
            lb = math.log(min(99.99, max(0.01, b)) / (100 - min(99.99, max(0.01, b))))
            d = lb - la
        if a <= 0.01:
            censored_now += 1
            if b > 0.01:
                censored_then += 1
        print(f"{a:8.2f} {b:8.2f} {d:8.2f}")
    print(f"censored now: {censored_now}, of which above the floor at the target: {censored_then}")
    total = sum(now) / 100.0
    print(f"average trophies per player: now {total:.3f}, target {sum(answer) / 100.0:.3f}")


if __name__ == "__main__":
    main()
