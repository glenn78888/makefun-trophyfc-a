"""Check the entry the way the grader will: twice, byte for byte, and in shape.

The grader runs the program once per case in a sandbox of its own and requires
the two runs of a case to agree byte for byte. This script runs it twice, diffs
the outputs, and checks every row of every forecast against the shape the
rules ask for: one row per trophy, each id once, five finite quantiles from 0
to 100 in percent, non-decreasing, and a file inside the size cap.

Usage: python3.13 tools/verify.py [input_dir]
"""

import json
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
KIT_INPUT = Path("/Users/a1/makefun-trophyfc/kit/input")


def run(input_dir, output_dir):
    """Run the entry the way the grader does: the same file, the two directories set."""
    output_dir.mkdir(parents=True, exist_ok=True)
    environment = dict(__import__("os").environ)
    environment["MAKEFUN_INPUT_DIR"] = str(input_dir)
    environment["MAKEFUN_OUTPUT_DIR"] = str(output_dir)
    result = subprocess.run(
        [sys.executable, "-P", "-s", str(REPO / "main.py")],
        env=environment, cwd=str(REPO), capture_output=True, text=True)
    if result.returncode != 0:
        print(result.stdout)
        print(result.stderr)
        raise SystemExit(f"the entry failed with {result.returncode}")
    return result


def check_shape(case_path, out_path):
    """Everything the rules ask of a forecast file."""
    case = json.loads(case_path.read_text(encoding="utf-8"))
    problems = []
    text = out_path.read_text(encoding="utf-8")
    if len(text.encode("utf-8")) > 65536:
        problems.append(f"the file is {len(text.encode('utf-8'))} bytes, over the cap")
    try:
        forecast = json.loads(text)
    except ValueError as error:
        return [f"the file is not JSON: {error}"]
    if set(forecast) != {"trophies"}:
        problems.append(f"the top level keys are {sorted(forecast)}, not ['trophies']")
    rows = forecast.get("trophies", [])
    wanted = [trophy["id"] for trophy in case["trophies"]]
    seen = [row.get("id") for row in rows]
    if sorted(seen) != sorted(wanted):
        problems.append(f"the ids are {sorted(seen)}, not the case's {sorted(wanted)}")
    for row in rows:
        if set(row) != {"id", "q"}:
            problems.append(f"row {row.get('id')} has the keys {sorted(row)}")
            continue
        quantiles = row["q"]
        if len(quantiles) != 5:
            problems.append(f"row {row['id']} has {len(quantiles)} quantiles, not 5")
            continue
        previous = None
        for value in quantiles:
            if not isinstance(value, (int, float)) or value != value:
                problems.append(f"row {row['id']} has the quantile {value}")
                break
            if value < 0 or value > 100:
                problems.append(f"row {row['id']} has the quantile {value}, outside 0 to 100")
                break
            if previous is not None and value < previous:
                problems.append(f"row {row['id']} is not ordered: {quantiles}")
                break
            previous = value
    return problems


def main():
    input_dir = Path(sys.argv[1]) if len(sys.argv) > 1 else KIT_INPUT
    first = REPO / "out" / "first"
    second = REPO / "out" / "second"
    for folder in (first, second):
        for stale in folder.glob("*"):
            stale.unlink()
    run(input_dir, first)
    run(input_dir, second)
    failures = 0
    for case_path in sorted(input_dir.glob("*.in")):
        one = first / f"{case_path.stem}.out"
        two = second / f"{case_path.stem}.out"
        if not one.exists():
            print(f"{case_path.name}: NO OUTPUT")
            failures += 1
            continue
        if one.read_bytes() != two.read_bytes():
            print(f"{case_path.name}: the two runs differ")
            failures += 1
        problems = check_shape(case_path, one)
        if problems:
            for problem in problems:
                print(f"{case_path.name}: {problem}")
            failures += 1
        else:
            print(f"{case_path.name}: ok, {one.stat().st_size} bytes, identical in both runs")
    print("FAILURES:", failures)
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
