"""What the model sees and says on a simulated case, step by step.

Usage: python3.13 tools/debug_case.py [refresh_hours] [shape]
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
    states = model.collect_states(case["history"])
    print(f"states: {len(states)}")
    for state in states:
        print(f"   t={state.moment:8.3f} players={state.players:9.0f} "
              f"first three rates={state.rates[:3]}")
    kept = model.after_rebuild(states)
    print(f"after rebuild: {len(kept)} states, first at t={kept[0].moment:.3f}")
    forecast = model.forecast_case(case)
    rows = {row["id"]: row["q"] for row in forecast["trophies"]}
    now = case["history"][-1]["rates"]
    print(f"{'id':>3} {'now':>8} {'truth':>8} {'q50':>8} {'q05':>8} {'q95':>8}")
    for index in range(0, 55, 6):
        row = rows[index + 1]
        print(f"{index + 1:>3} {now[index]:>8.2f} {answer[index]:>8.2f} {row[2]:>8.3f} "
              f"{row[0]:>8.3f} {row[4]:>8.3f}")


if __name__ == "__main__":
    main()
