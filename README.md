# GTA VI trophy rarity forecast

An entry for the make.fun bounty `gta6-trophy-rarity-forecast-01`: for the case in
`/input`, forecast each trophy's earn rate on Exophase at the case's target, and
write the five quantiles the contest scores to `/output/<id>.out`.

## Running it

The grader runs `python3 /bot/main.py` (Python 3.13, standard library only, no
network). Locally:

```
mkdir -p out
MAKEFUN_INPUT_DIR=/path/to/kit/input MAKEFUN_OUTPUT_DIR=out python3.13 main.py
```

`tools/run_local.py` does the same thing without the shell's environment
prefix, and `tools/verify.py` runs the entry twice, diffs the two runs byte for
byte and checks every forecast against the shape the rules ask for.

## The model

`model.py` holds the forecast; `main.py` only reads the cases, writes the
forecasts and falls back to a flat forecast rather than let a case go invalid.

Everything is worked out from the case file alone:

* **The page's states.** Exophase refreshes a game's counts on its own schedule,
  so many reads in a row show the same page. The reads are collapsed into the
  states they show, and the state before the launch's rebuild of the tracked
  player set is left out: that page described a handful of eager players rather
  than the population, and the tracked set multiplies by six at the rebuild.
* **The common movement.** The logit shift the population makes as a whole is
  read from the trophies that carry a signal. A trophy nobody has earned prints
  the same rate however the population moves, and says nothing about it.
* **Each trophy's own response.** A rate printed to two decimals over a
  population of a few thousand is a handful of players, so its slope is mostly
  noise. The model measures that noise and shrinks the trophy's own slope
  towards the population's accordingly.
* **The trophies at the floor.** Most of the page's trophies print 0.00% or
  0.01%, which the contest clamps: the page cannot say how far below the floor
  they lie. Their forecast is the chance they stay there and the size of the
  move if they do not.
* **The spread.** It widens with the distance travelled, with how much the
  population's own movement is uncertain and with how little the record has to
  say. A narrow forecast that turns out to be wrong is scored far worse than a
  wide one, so the spread is deliberately honest.

## The lab

`tools/` holds what the model was tuned in:

| file | what it does |
| --- | --- |
| `simulate.py` | a cohort model of a launch: players arrive, each needs hours before a trophy falls to them, the page prints the share of the population that holds each trophy |
| `backtest.py` | scores the model and the two house baselines on the simulated launches with the contest's own pinball loss |
| `sweep.py`, `sweep2.py` | sweep the model's constants over the scenario family |
| `groups.py` | splits the loss between the trophies that print a rate and the ones at the floor |
| `trajectory.py`, `shape.py`, `truth.py`, `inspect_model.py`, `debug_case.py` | read the simulator and the model's own arithmetic |
| `real_shaped.py` | a case shaped like the final one: the real launch-night reads, then a launch ending on the rates the public page printed |
| `verify.py`, `run_local.py`, `timing.py` | the checks the grader's own run makes: same bytes twice, the right shape, and inside the time cap |

The scenarios are the simulator's own, so a sharp optimum in a sweep would be a
sign of fitting the simulator rather than the game; the constants were chosen
from flat regions of the sweep and from what the mechanism says, not from the
best number a sweep happened to find.
