"""A simulator of a trophy page's first week, to test forecasters against.

The mechanism it models: the tracked population arrives over the launch, each
player needs some hours of play before a trophy falls to them, and the page
prints the share of the tracked population that holds each trophy, refreshed on
its own schedule. A player who arrives late holds fewer trophies than one who
arrived on day one, so the population's arrival rate alone decides how fast the
rates of the deep trophies fall.

The simulator is anchored on the rates the page actually printed on 2026-11-20
(a snapshot kept outside the repository), so the simulated page starts where the
real one stands and only its future is invented. That future is what a forecaster
has to get right.

Usage: python3.13 tools/simulate.py
"""

import math
from pathlib import Path

# The rates the public page printed on 2026-11-20, with the players tracked.
SNAPSHOT = Path("/tmp/gta6_live_2026-11-20T1420Z.tsv")

# The instant the game was released, in hours, and the case's checkpoint.
RELEASE = 0.0
CHECKPOINT = 59.5      # 2026-11-21T11:30:00Z
TARGET = 168.0         # 2026-11-26T00:00:00Z
HORIZON_MINUTES = 6510


def norm_cdf(x: float) -> float:
    return 0.5 * (1.0 + math.erf(x / math.sqrt(2.0)))


def load_snapshot():
    """The live rates, in the order the page lists them, with the population."""
    rates = []
    players = 0
    for line in SNAPSHOT.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        left, right = line.split("\t")
        if left == "PLAYERS_TRACKED":
            players = int(right)
        elif left == "TOTAL_TROPHIES":
            continue
        else:
            rates.append(float(left.rstrip("%")))
    return rates, players


class Cohort:
    """A launch: an arrival profile, and a time-to-trophy for every trophy.

    `gamma` shapes how fast the tracked population arrives (0 is a constant
    inflow, 1 a halving every unit of time), `spread` how widely the players
    differ in how long they take to earn a trophy, and `shape` picks the family
    of the time-to-trophy distribution: a lognormal, an exponential, or a
    Weibull-like curve that starts slowly.
    """

    def __init__(self, gamma=0.8, spread=0.9, shape="lognormal", seed=1, drift=0.0):
        self.gamma = gamma
        self.spread = spread
        self.shape = shape
        self.drift = drift
        self.hour = 1.0
        self.weights = []
        self.times = []
        for b in range(0, 260):
            t = b * self.hour
            w = (1.0 + t / 0.5) ** (-gamma)
            if shape == "burst" and 4 <= t <= 5:
                w *= 6.0
            if shape == "surge" and 55 <= t <= 66:
                w *= 5.0
            self.weights.append(w)
            self.times.append(t)
        self.total = sum(self.weights)
        self.medians = []

    def arrival_fraction(self, t):
        """The share of the tracked population that has arrived by t."""
        if t <= 0:
            return 0.0
        done = sum(w for s, w in zip(self.times, self.weights) if s <= t)
        return done / self.total

    def share(self, median, t):
        """The share of the population that holds a trophy with this time-to-trophy."""
        if t <= 0:
            return 0.0
        held = 0.0
        for s, w in zip(self.times, self.weights):
            if s >= t:
                break
            age = t - s
            if self.shape == "exponential":
                probability = 1.0 - math.exp(-age / median)
            elif self.shape == "weibull":
                probability = 1.0 - math.exp(-((age / median) ** 1.6))
            else:
                probability = norm_cdf((math.log(age) - math.log(median)) / self.spread)
            held += w * probability
        return held / self.total

    def median_for(self, wanted, t):
        """The time-to-trophy that makes this trophy's share equal `wanted`."""
        low, high = 0.01, 5000.0
        for _ in range(60):
            mid = math.sqrt(low * high)
            if self.share(mid, t) > wanted:
                low = mid
            else:
                high = mid
        return math.sqrt(low * high)


def calibrate(cohort, rates, players, at=CHECKPOINT):
    """Give every trophy the time-to-trophy that reproduces the observed share."""
    cohort.medians = []
    for rate in rates:
        if rate >= 99.99:
            cohort.medians.append(0.0)
            continue
        wanted = max(rate, 0.001) / 100.0
        cohort.medians.append(cohort.median_for(wanted, at))
    return cohort


def page_state(cohort, t):
    """The page as it stands at t: the rate of every trophy, to two decimals."""
    rates = []
    for median in cohort.medians:
        if median <= 0:
            rates.append(100.0)
            continue
        share = cohort.share(median, t)
        rates.append(round(min(100.0, max(0.0, share * 100.0)), 2))
    return rates


def refresh_times(start, end, every):
    """The moments the page refreshes on, and the house reads it on."""
    slots = []
    moment = start
    while moment < end:
        slots.append(moment)
        moment += every
    return slots


def make_case(cohort, checkpoint=CHECKPOINT, target=TARGET, refresh_every=6.0,
              players_now=7329, players_at=None):
    """A case file of the house's shape, and the rates the answer will be."""
    rates = page_state(cohort, checkpoint)
    population = population_series(cohort, players_now, players_at or checkpoint)

    history = []
    slot = -0.1666667  # 2026-11-18T23:50:00Z
    while slot < checkpoint:
        moment = slot + 0.0001
        seen = [s for s in refresh_times(-0.1666667, checkpoint + 1, refresh_every) if s <= moment]
        state_at = seen[-1] if seen else -0.1666667
        state_rates = page_state(cohort, state_at)
        history.append({
            "slot": stamp(slot),
            "at": stamp(moment),
            "players_tracked": population.get(state_at, players_now),
            "trophies_earned": round(sum(state_rates) / 100.0 * population.get(state_at, players_now), 0),
            "rates": state_rates,
        })
        slot += 0.5
    answer = page_state(cohort, target)
    case = {
        "schema": "makefun/gta6-trophies-case/v1",
        "id": "sim",
        "at": stamp(checkpoint),
        "horizon_minutes": int((target - checkpoint) * 60),
        "target": stamp(target),
        "levels": [0.05, 0.25, 0.5, 0.75, 0.95],
        "game": {"name": "Grand Theft Auto VI", "platform": "PS5",
                 "release_date": "2026-11-19",
                 "source": "https://www.exophase.com/game/grand-theft-auto-vi-psn/trophies/"},
        "trophies": [{"id": i + 1, "name": f"Trophy {i + 1}", "description": f"Description {i + 1}",
                      "tier": "bronze", "points": 15, "secret": True} for i in range(len(rates))],
        "history": history,
        "notes": "simulated",
    }
    return case, answer


def population_series(cohort, players_now, at):
    """The tracked population over time, scaled to the observed count at `at`."""
    series = {}
    for moment in [x / 4.0 for x in range(0, 280 * 4)]:
        series[moment] = players_now * cohort.arrival_fraction(moment) / max(cohort.arrival_fraction(at), 1e-9)
    return series


def stamp(hours):
    """Hours after the release as an ISO 8601 UTC instant."""
    from datetime import datetime, timedelta, timezone

    epoch = datetime(2026, 11, 19, tzinfo=timezone.utc)
    moment = epoch + timedelta(hours=hours)
    return moment.strftime("%Y-%m-%dT%H:%M:%SZ")
