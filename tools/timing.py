"""How long the entry takes on a case the size of the final one.

The grader gives each case eight seconds on one CPU, and runs the entry twice
per case, so the run has to be quick and repeatable.

Usage: python3.13 tools/timing.py
"""

import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from simulate import Cohort, calibrate, load_snapshot, make_case  # noqa: E402

REPO = Path(__file__).resolve().parent.parent


def main():
    rates, players = load_snapshot()
    cohort = calibrate(Cohort(gamma=0.8, spread=0.9, shape="lognormal"), rates, players)
    case, _ = make_case(cohort, refresh_every=0.16666667)
    folder = Path("/tmp/timing-case")
    folder.mkdir(exist_ok=True)
    for stale in folder.glob("*"):
        stale.unlink()
    (folder / "f00.in").write_text(__import__("json").dumps(case), encoding="utf-8")
    reads = len(case["history"])
    print(f"the case holds {reads} reads of {len(case['trophies'])} trophies")
    times = []
    for _ in range(3):
        start = time.monotonic()
        result = subprocess.run(
            [sys.executable, "-P", "-s", str(REPO / "main.py")],
            env={**__import__("os").environ,
                 "MAKEFUN_INPUT_DIR": str(folder),
                 "MAKEFUN_OUTPUT_DIR": str(folder)},
            cwd=str(REPO), capture_output=True, text=True)
        times.append(time.monotonic() - start)
        if result.returncode != 0:
            print(result.stderr)
            raise SystemExit("the entry failed")
    print(f"the run took {min(times):.3f} s at best, {max(times):.3f} s at worst")


if __name__ == "__main__":
    main()
