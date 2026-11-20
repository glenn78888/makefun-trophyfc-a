"""Compare a case's last read with a live Exophase snapshot.

Usage: python3.13 tools/compare_live.py <case.in> <snapshot.tsv>

The snapshot is a TSV of `percent<TAB>description` lines plus `PLAYERS_TRACKED<TAB>n`,
taken from the public Exophase page (kept outside the repository on purpose).
Prints, per trophy: the case's last rate, the live rate, the logit move, and the
ratio the "rate falls like 1/players" dilution rule would predict.
"""

import json
import math
import sys
from pathlib import Path

INPUT = Path("/Users/a1/makefun-trophyfc/kit/input")


def load_snapshot(path: Path) -> tuple[dict[str, float], int]:
    rates: dict[str, float] = {}
    players = 0
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        left, right = line.split("\t")
        if left == "PLAYERS_TRACKED":
            players = int(right)
        elif left == "TOTAL_TROPHIES":
            pass
        else:
            rates[right.strip()] = float(left.rstrip("%"))
    return rates, players


def logit(pct: float) -> float:
    p = min(99.99, max(0.01, pct)) / 100.0
    return math.log(p / (1 - p))


def main() -> None:
    case = json.loads((INPUT / sys.argv[1]).read_text(encoding="utf-8"))
    live, live_players = load_snapshot(Path(sys.argv[2]))
    last = case["history"][-1]
    n_case = last["players_tracked"]
    predicted = n_case / live_players  # p_new / p_old if p scales like 1/N
    print(f"case last read: {last['at']} players={n_case} te={last['trophies_earned']}")
    print(f"live snapshot : players={live_players}  dilution 1/N predicts a factor {predicted:.5f}")
    print(f"{'id':>3} {'p_case':>8} {'p_live':>8} {'dlogit':>8} {'p_live/p_case':>13} {'1/N factor':>10}  description")
    for i, t in enumerate(case["trophies"]):
        p0 = last["rates"][i]
        p1 = live.get(t["description"])
        if p1 is None:
            print(f"{t['id']:>3} {p0!s:>8} {'??':>8}  no live match: {t['description']!r}")
            continue
        if p0 is None:
            print(f"{t['id']:>3} {'None':>8} {p1:>8} {'-':>8} {'-':>13} {'-':>10}  {t['description']}")
            continue
        ratio = p1 / p0 if p0 else float("inf")
        print(
            f"{t['id']:>3} {p0:>8.2f} {p1:>8.2f} {logit(p1) - logit(p0):>8.3f} "
            f"{ratio:>13.4f} {predicted:>10.5f}  {t['description']}"
        )


if __name__ == "__main__":
    main()
