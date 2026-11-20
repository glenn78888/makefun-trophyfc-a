"""The entry: read every case in the input directory, write every forecast.

The grader runs this file once per case, offline, in a sandbox of its own:
`python3 -P -s /bot/main.py`. The -P keeps this file's directory off sys.path,
so the model shipped beside it is put back on the path here, first, before it is
imported. Everything the run needs is in the case file: this program reads no
network, no clock and no environment beyond the two directories the grader sets.
"""

import json
import os
import sys
from pathlib import Path

# The grader's -P leaves this directory off sys.path: put it back first, so the
# model shipped beside this file is found.
sys.path.insert(0, str(Path(__file__).resolve().parent))

from model import forecast_case  # noqa: E402

INPUT_DIR = Path(os.environ.get("MAKEFUN_INPUT_DIR", "/input"))
OUTPUT_DIR = Path(os.environ.get("MAKEFUN_OUTPUT_DIR", "/output"))


def flat_forecast(case):
    """The forecast of last resort: every quantile at the rate of the last read.

    A case whose forecast is missing or malformed is scored as if it were this,
    and takes no prize, so a program that falls back to it here keeps the case
    valid even when the model fails.
    """
    history = case.get("history") or []
    rates = history[-1]["rates"] if history else [0.0] * len(case.get("trophies", []))
    rows = []
    for index, trophy in enumerate(case.get("trophies", [])):
        rate = rates[index] if index < len(rates) else 0.0
        value = 0.0 if rate is None else round(min(99.99, max(0.0, float(rate))), 4)
        rows.append({"id": trophy["id"], "q": [value, value, value, value, value]})
    return {"trophies": rows}


def clean(forecast, case):
    """A forecast the grader will accept: one row per trophy, five ordered quantiles."""
    trophies = case.get("trophies", [])
    by_id = {}
    for row in forecast.get("trophies", []):
        if isinstance(row, dict) and "id" in row and "q" in row:
            by_id[row["id"]] = row["q"]
    rows = []
    for trophy in trophies:
        quantiles = by_id.get(trophy["id"], [])
        values = []
        previous = 0.0
        for value in list(quantiles)[:5]:
            try:
                number = float(value)
            except (TypeError, ValueError):
                number = previous
            if number != number or number in (float("inf"), float("-inf")):
                number = previous
            number = min(100.0, max(0.0, number))
            number = round(number, 4)
            if number < previous:
                number = previous
            values.append(number)
            previous = number
        while len(values) < 5:
            values.append(previous)
        rows.append({"id": trophy["id"], "q": values})
    return {"trophies": rows}


def main():
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    # Every case file, in name order, so two runs write the same bytes.
    for path in sorted(INPUT_DIR.glob("*.in")):
        case = json.loads(path.read_text(encoding="utf-8"))
        try:
            forecast = forecast_case(case)
        except Exception:
            forecast = flat_forecast(case)
        forecast = clean(forecast, case)
        text = json.dumps(forecast, separators=(",", ":"), sort_keys=False) + "\n"
        (OUTPUT_DIR / f"{path.stem}.out").write_text(text, encoding="utf-8")


if __name__ == "__main__":
    main()
