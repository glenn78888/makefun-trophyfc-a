"""What a case's reads actually contain: how rates, players tracked and trophies earned relate."""

import json
import math
import sys
from pathlib import Path

INPUT = Path("/Users/a1/makefun-trophyfc/kit/input")


def main() -> None:
    case = json.loads((INPUT / sys.argv[1]).read_text(encoding="utf-8"))
    print("release_date:", case["game"]["release_date"], " at:", case["at"], " horizon_minutes:", case["horizon_minutes"])
    print(f"{'slot':>22} {'players':>8} {'te':>8} {'sum_rate%':>10} {'sum*N/100':>10} {'sum*N':>10}")
    for h in case["history"]:
        rates = [r for r in h["rates"] if r is not None]
        s = sum(rates)
        print(
            f"{h['slot']:>22} {h['players_tracked']:>8} {h['trophies_earned']:>8} {s:>10.2f} "
            f"{s / 100 * h['players_tracked']:>10.1f} {s:>10.2f}"
        )
    last = case["history"][-1]
    rates = last["rates"]
    print("\nper-trophy rate at the last read:")
    for i, (t, r) in enumerate(zip(case["trophies"], rates)):
        lg = math.log(min(99.99, max(0.01, r)) / (100 - min(99.99, max(0.01, r))))
        print(f"  {t['id']:>3} rate={r:>7.2f}  logit={lg:>8.3f}  {t['description']}")


if __name__ == "__main__":
    main()
