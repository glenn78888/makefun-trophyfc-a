"""Print every trophy of a kit case: id, name, description, tier, points, secret."""

import json
import sys
from pathlib import Path

INPUT = Path("/Users/a1/makefun-trophyfc/kit/input")


def main() -> None:
    name = sys.argv[1] if len(sys.argv) > 1 else "p00.in"
    case = json.loads((INPUT / name).read_text(encoding="utf-8"))
    for t in case["trophies"]:
        print(f"{t['id']:>3} {t['tier']:<8} {t['points']:>3} secret={str(t['secret']):<5} {t['name']:<40} | {t['description']}")


if __name__ == "__main__":
    main()
