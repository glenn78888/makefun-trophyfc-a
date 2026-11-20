"""Print the shape of the kit's practice cases: reads, players tracked, rate movement."""

import json
import sys
from pathlib import Path

INPUT = Path("/Users/a1/makefun-trophyfc/kit/input")


def main() -> None:
    for path in sorted(INPUT.glob("*.in")):
        case = json.loads(path.read_text(encoding="utf-8"))
        print(f"=== {path.name} id={case['id']} at={case['at']} horizon={case['horizon_minutes']} target={case['target']}")
        print(f"    game: {case['game']}")
        print(f"    trophies: {len(case['trophies'])}  history reads: {len(case['history'])}")
        print(f"    notes: {case.get('notes')}")
        for h in case["history"]:
            rates = h["rates"]
            nz = [r for r in rates if r is not None]
            print(
                f"    {h['slot']} at={h['at']} pt={h['players_tracked']:>7} te={h['trophies_earned']:>7} "
                f"rates_nonnull={len(nz)} min={min(nz) if nz else None} max={max(nz) if nz else None}"
            )
        print("    first 8 trophies:")
        for t in case["trophies"][:8]:
            print(f"      {t['id']:>3} {t['tier']:<8} pts={t['points']:<4} secret={t['secret']!s:<5} {t['name']!r}")
            print(f"          desc: {t['description']!r}")


if __name__ == "__main__":
    sys.exit(main())
