"""A case shaped like the final one: the real launch-night page, then a launch.

The practice cases are all launch night, and the real page's later states are
not public, so this stitches the two together: the real launch-night reads from
the kit's case, then a simulated launch that ends on the rates the public page
printed on 2026-11-20. The model's forecast is then read for its reasonableness
on the shape it will really meet.

Usage: python3.13 tools/real_shaped.py
"""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import model  # noqa: E402
from simulate import Cohort, calibrate, load_snapshot, make_case  # noqa: E402

KIT_INPUT = Path("/Users/a1/makefun-trophyfc/kit/input")


def main():
    rates, players = load_snapshot()
    cohort = calibrate(Cohort(gamma=0.8, spread=0.9, shape="lognormal"), rates, players)
    case, answer = make_case(cohort, refresh_every=6.0)
    launch = json.loads((KIT_INPUT / "p00.in").read_text(encoding="utf-8"))
    # The real launch-night reads, then the simulated launch, then the real
    # rates at the end of it.
    history = list(launch["history"])
    for read in case["history"]:
        if read["at"] > "2026-11-19T00:00:00Z":
            history.append(read)
    case["history"] = history
    case["id"] = "f00"
    case["at"] = "2026-11-21T11:30:00Z"
    case["target"] = "2026-11-26T00:00:00Z"
    case["horizon_minutes"] = 6510
    for trophy, rate in zip(case["trophies"], rates):
        trophy["name"] = ""
        trophy["description"] = ""
    forecast = model.forecast_case(case)
    rows = {row["id"]: row["q"] for row in forecast["trophies"]}
    now = case["history"][-1]["rates"]
    print(f"reads: {len(case['history'])}, states: {len(model.collect_states(case['history']))}")
    print(f"{'id':>3} {'now':>8} {'q05':>9} {'q50':>9} {'q95':>9} {'truth':>8}")
    for index in range(0, 55, 5):
        row = rows[index + 1]
        print(f"{index + 1:>3} {now[index]:>8.2f} {row[0]:>9.4f} {row[2]:>9.4f} "
              f"{row[4]:>9.4f} {answer[index]:>8.2f}")
    print("\n(the truth column is the simulator's, not the game's)")


if __name__ == "__main__":
    main()
