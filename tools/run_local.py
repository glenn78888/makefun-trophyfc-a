"""Run the entry locally on the kit's practice cases.

The grader runs `python3 /bot/main.py` with MAKEFUN_INPUT_DIR and
MAKEFUN_OUTPUT_DIR set; this script sets them and runs the same file, so the
local run and the graded run take the same path.

Usage: python3.13 tools/run_local.py [input_dir] [output_dir]
"""

import os
import subprocess
import sys
from pathlib import Path

KIT_INPUT = Path("/Users/a1/makefun-trophyfc/kit/input")
REPO = Path(__file__).resolve().parent.parent


def main() -> None:
    input_dir = Path(sys.argv[1]) if len(sys.argv) > 1 else KIT_INPUT
    output_dir = Path(sys.argv[2]) if len(sys.argv) > 2 else REPO / "out"
    output_dir.mkdir(parents=True, exist_ok=True)
    environment = dict(os.environ)
    environment["MAKEFUN_INPUT_DIR"] = str(input_dir)
    environment["MAKEFUN_OUTPUT_DIR"] = str(output_dir)
    result = subprocess.run(
        [sys.executable, "-P", "-s", str(REPO / "main.py")],
        env=environment,
        cwd=str(REPO),
        check=False,
    )
    print(f"exit {result.returncode}")
    for path in sorted(output_dir.glob("*.out")):
        print(f"{path.name}: {path.stat().st_size} bytes")


if __name__ == "__main__":
    main()
