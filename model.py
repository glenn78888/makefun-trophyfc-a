"""Forecast the earn rate of every GTA VI trophy at a target instant.

The forecast is made for the case in hand, from the case file alone: the reads the
house made of Exophase's trophy page before the case's checkpoint. Nothing here
touches the network, and no number is fitted ahead of time.

How a trophy's rate moves
-------------------------
A trophy's rate is the percent of the players Exophase tracks who have earned it.
Two forces move it between two reads:

  * dilution - the tracked population grows, and the players who arrive later are
    further from the trophy than the ones already there, so a rate falls unless
    the trophy's holder count keeps pace with the population;
  * progression - the players who own the game keep playing and cross the
    thresholds the trophies sit behind, so the holder count grows.

Both forces work on the logit scale, and the logit of a rate is what the contest
scores, so the model works there throughout.

What the model estimates
-------------------------
Every read of the page is one state of the game: the players tracked and the rate
of every trophy, all as of Exophase's last refresh, and the page does not change
between refreshes. The model collapses the reads into those states and follows
two things:

  * the common movement - the logit shift the population as a whole makes, read
    from the trophies that carry a signal, since a trophy nobody has earned yet
    prints the same rate whatever the population does and says nothing about it;
  * each trophy's own response to that movement - its slope against the common
    path, shrunk towards the common movement when the trophy's own history is too
    short or too noisy to carry it. A rate printed to two decimals over a
    population of a few thousand is a handful of players, and its slope is mostly
    noise.

The forecast reads the fitted path at the target instant. The spread widens with
the distance travelled, with how much the population's own movement is uncertain,
and with how little the record has to say; it is deliberately honest, because a
forecast that is too narrow is scored far worse than one that is too wide.

The trophies that print as 0.00% or 0.01% are handled apart: the page cannot say
how far below the floor they are, and the contest clamps them, so their forecast
is the chance they stay there and the size of the move if they do not.
"""

import math

# The levels the contest scores, in the order each row lists them.
LEVELS = [0.05, 0.25, 0.5, 0.75, 0.95]

# The logit of a percent is taken after clamping it away from 0 and 100, as the
# scorer clamps it: a printed 0.00% and a printed 0.01% are the same number.
FLOOR = 0.01
CEIL = 99.99
LOGIT_FLOOR = math.log(FLOOR / (100 - FLOOR))
LOGIT_CEIL = -LOGIT_FLOOR

# A rate printed at or below this percent is at the floor: the page says the
# trophy has been earned by nobody, or by one player out of thousands.
CENSORED = 0.011

# The window of reads the model fits: the states of the recording, weighted by
# how recent they are. The half life is how long a state keeps half its say.
HALF_LIFE = 12.0

# How much the tracked population has to multiply by, in one refresh, for the
# states before it to be about a different population: Exophase rebuilds a
# game's tracked set when the game arrives.
REBUILD = 2.5
# How long after the release that rebuild happens, in hours.
REBUILD_WINDOW = 12.0

# How much of a fitted slope the model keeps when it extrapolates. A launch week
# slows down as the population ages, and the record of the last day says less
# about the day after it than it does about itself.
DAMPING = 0.8

# How much of the movement may yet go wrong, as a share of the movement itself:
# the trend read off the record may not keep its pace over the horizon.
TREND_DOUBT = 0.4

# How far below the floor a trophy printed as 0.00% is taken to lie. The page
# prints two decimals, so such a trophy has been earned by fewer than one player
# in two thousand.
DEPTH = 0.35

# The share of the common movement a censored trophy's forecast takes, and the
# spread it is given on top of the movement itself.
CENSOR_GAIN = 1.2

# The spread above the forecast and below it. A trophy's rate is held down by
# the players who arrive without it and pushed up by the players who go on to
# earn it, and over a launch week the second force is the larger one.
ASYMMETRY_UP = 1.15
ASYMMETRY_DOWN = 0.85


def clamp_rate(x):
    """A percent inside the range the logit is defined on."""
    return min(CEIL, max(FLOOR, x))


def logit(pct):
    """The logit of a percent, the scale the contest scores on."""
    p = clamp_rate(pct) / 100.0
    return math.log(p / (1 - p))


def inv_logit(value):
    """The percent whose logit is value."""
    if value >= LOGIT_CEIL:
        return CEIL
    if value <= LOGIT_FLOOR:
        return FLOOR
    return 100.0 / (1.0 + math.exp(-value))


def normal_quantile(p):
    """The standard normal's quantile at p, by Acklam's rational approximation."""
    if p <= 0.0:
        return -8.0
    if p >= 1.0:
        return 8.0
    a = [-3.969683028665376e+01, 2.209460984245205e02, -2.759285104469687e02,
         1.383577518672690e02, -3.066479806614716e01, 2.506628277459239e00]
    b = [-5.447609879822406e+01, 1.615858368580409e02, -1.556989798598866e02,
         6.680131188771972e01, -1.328068155288572e01]
    c = [-7.784894002430293e-03, -3.223964580411365e-01, -2.400758277161838e00,
         -2.549732539343734e00, 4.374664141464968e00, 2.938163982698783e00]
    d = [7.784695709041462e-03, 3.224671290700398e-01, 2.445134137142996e00,
         3.754408661907416e00]
    low = 0.02425
    if p < low:
        q = math.sqrt(-2 * math.log(p))
        return (((((c[0] * q + c[1]) * q + c[2]) * q + c[3]) * q + c[4]) * q + c[5]) / \
               ((((d[0] * q + d[1]) * q + d[2]) * q + d[3]) * q + 1)
    if p <= 1 - low:
        q = p - 0.5
        r = q * q
        return (((((a[0] * r + a[1]) * r + a[2]) * r + a[3]) * r + a[4]) * r + a[5]) * q / \
               (((((b[0] * r + b[1]) * r + b[2]) * r + b[3]) * r + b[4]) * r + 1)
    q = math.sqrt(-2 * math.log(1 - p))
    return -(((((c[0] * q + c[1]) * q + c[2]) * q + c[3]) * q + c[4]) * q + c[5]) / \
            ((((d[0] * q + d[1]) * q + d[2]) * q + d[3]) * q + 1)


def normal_cdf(x):
    """The standard normal's distribution function."""
    return 0.5 * (1.0 + math.erf(x / math.sqrt(2.0)))


def round4(x):
    """x rounded to 4 decimals, half up, so two runs write the same bytes."""
    scaled = x * 10000
    whole = math.floor(scaled)
    if scaled - whole >= 0.5:
        whole += 1
    value = whole / 10000
    return int(value) if float(value).is_integer() else value


def weighted_median(values, weights):
    """The median of values under weights: the middle of the weight."""
    pairs = sorted((v, w) for v, w in zip(values, weights) if w > 0)
    if not pairs:
        return 0.0
    half = sum(w for _, w in pairs) / 2.0
    seen = 0.0
    for value, weight in pairs:
        seen += weight
        if seen >= half:
            return value
    return pairs[-1][0]


def fit_line(xs, ys, weights=None):
    """A least squares line through (xs, ys): (intercept, slope, residual spread).

    The weights are the recency of each observation: a launch week is not the
    same game all week, and the recent states are the ones that look like the
    game the forecast is about.
    """
    n = len(xs)
    if n < 2:
        return 0.0, 0.0, 0.0
    w = list(weights) if weights is not None else [1.0] * n
    total = sum(w)
    if total <= 0:
        return 0.0, 0.0, 0.0
    mean_x = sum(wi * x for wi, x in zip(w, xs)) / total
    mean_y = sum(wi * y for wi, y in zip(w, ys)) / total
    sxx = sum(wi * (x - mean_x) ** 2 for wi, x in zip(w, xs))
    if sxx <= 0:
        return mean_y, 0.0, 0.0
    sxy = sum(wi * (x - mean_x) * (y - mean_y) for wi, x, y in zip(w, xs, ys))
    slope = sxy / sxx
    intercept = mean_y - slope * mean_x
    if n > 2:
        residual = sum(wi * (y - (intercept + slope * x)) ** 2 for wi, x, y in zip(w, xs, ys))
        spread = math.sqrt(residual / max(total - 2.0, 1e-9))
    else:
        spread = 0.0
    return intercept, slope, spread


class State:
    """One state of the trophy page: what the reads showed from a moment on."""

    def __init__(self, moment, players, rates, key):
        self.moment = moment        # hours after the release, when the page was first seen
        self.players = players      # the players Exophase tracked
        self.rates = rates          # the rate of each trophy, in the case's order
        self.key = key


def parse_moment(text):
    """An ISO 8601 UTC instant as hours since 2026-11-19T00:00:00Z."""
    from datetime import datetime, timezone

    stamp = datetime.fromisoformat(text.replace("Z", "+00:00"))
    epoch = datetime(2026, 11, 19, tzinfo=timezone.utc)
    return (stamp - epoch).total_seconds() / 3600.0


def collect_states(history):
    """The distinct page states the reads show, oldest first.

    Exophase refreshes a game's counts on its own schedule, so many reads in a
    row show the same page. Only the first read of a state says anything new
    about when the page changed, so the states are placed at the moment they
    were first seen.
    """
    states = []
    for read in history:
        rates = tuple(read["rates"])
        key = (read["players_tracked"], read["trophies_earned"], rates)
        if states and states[-1].key == key:
            continue
        states.append(State(parse_moment(read["at"]), read["players_tracked"], rates, key))
    return states


def after_rebuild(states):
    """The states that describe the population the game has now.

    Exophase rebuilds a game's tracked set when the game arrives, and the page
    it showed before that rebuild described a handful of players rather than the
    population: the tracked set multiplies by several at the rebuild, and every
    rate falls as the players who arrive bring none of the trophies with them.
    The states before such a rebuild are about a different population, so the
    model leaves them out.
    """
    for index in range(1, len(states)):
        before = states[index - 1].players
        after = states[index].players
        if states[index].moment > REBUILD_WINDOW:
            break
        if before > 0 and after / before >= REBUILD:
            if len(states) - index >= 2:
                return states[index:]
            return states
    return states


def common_path(states, trophies):
    """The movement the population as a whole makes, state by state.

    Only the trophies that carry a signal are counted: a trophy nobody has
    earned prints the same rate however the population moves, and a trophy
    everybody has prints the top of the scale. Between two states the common
    movement is the middle of the moves the signalling trophies made.
    """
    n = len(trophies)
    weights = []
    for state in states:
        row = []
        for index in range(n):
            rate = state.rates[index]
            if rate is None or rate >= 99.99 or rate <= CENSORED:
                row.append(0.0)
            else:
                row.append(min(1.0, state.players * rate / 100.0 / 30.0))
        weights.append(row)

    path = [0.0]
    for j in range(1, len(states)):
        moves = []
        row_weights = []
        for index in range(n):
            before = states[j - 1].rates[index]
            after = states[j].rates[index]
            if before is None or after is None:
                continue
            if before <= CENSORED or after <= CENSORED or after >= 99.99:
                continue
            moves.append(logit(after) - logit(before))
            row_weights.append(min(weights[j][index], weights[j - 1][index]))
        path.append(path[-1] + weighted_median(moves, row_weights))
    return path


def forecast_case(case):
    """The forecast for one case: a row of quantiles for each of its trophies."""
    trophies = case["trophies"]
    history = case["history"]
    levels = case.get("levels") or LEVELS
    if not history:
        raise ValueError("the case has no reads")

    states = collect_states(history)
    states = after_rebuild(states)
    last = states[-1]
    age = last.moment

    # The window: the states of the recording, weighted by how recent they are.
    # A launch is not the same game all week: the population's movement slows
    # as the players who were going to finish a trophy have finished it, so the
    # states that look like the game the forecast is about are the recent ones.
    # The launch night itself is never among them, because the page it showed
    # was about a different population.
    weights = [0.5 ** ((age - s.moment) / HALF_LIFE) for s in states]
    keep = [i for i, w in enumerate(weights) if w >= 0.1] or list(range(len(states)))
    window = [states[i] for i in keep]
    window_weights = [weights[i] for i in keep]

    xs = [math.log(1.0 + max(s.moment, 0.0)) for s in window]
    x_last = math.log(1.0 + max(age, 0.0))
    x_target = math.log(1.0 + max(parse_moment(case["target"]), 0.0))
    span = xs[-1] - xs[0] if len(xs) > 1 else 0.0
    reach = x_target - x_last

    n = len(trophies)

    # The population's movement, and the rate of it over the window.
    path = common_path(window, trophies)
    if span > 0:
        _, common_slope, common_residual = fit_line(xs, path, window_weights)
    else:
        common_slope, common_residual = 0.0, 0.0

    # Each trophy's own slope over the window, and how much of it to believe.
    own_slope = []
    own_variance = []
    own_spread = []
    for index in range(n):
        us = []
        ys = []
        ws = []
        for state, x, w in zip(window, xs, window_weights):
            rate = state.rates[index]
            if rate is None:
                continue
            us.append(x)
            ys.append(logit(rate))
            ws.append(w)
        if len(us) < 2:
            own_slope.append(common_slope)
            own_variance.append(1.0)
            own_spread.append(0.0)
            continue
        _, slope, residual = fit_line(us, ys, ws)
        total = sum(ws)
        mean_u = sum(w * u for w, u in zip(ws, us)) / total if total else 0.0
        sxx = sum(w * (u - mean_u) ** 2 for w, u in zip(ws, us))
        # A rate is a share of a population, so a trophy few players hold has a
        # rate that wanders on its own: the page prints it to two decimals and
        # the tracked set is a sample of the players who own the game.
        holders = last.players * (last.rates[index] or 0.0) / 100.0
        noise = min(1.5, 1.0 / math.sqrt(max(holders, 1.0)))
        variance = ((residual * residual + noise * noise) / sxx) if sxx > 0 else 1.0
        own_slope.append(slope)
        own_variance.append(max(variance, 1e-6))
        own_spread.append(math.sqrt(residual * residual + noise * noise))

    # The common slope's own uncertainty: how far the trophies' slopes sit from
    # each other says how little any one of them can be trusted.
    deviations = []
    for index in range(n):
        if last.rates[index] is None or last.rates[index] <= CENSORED:
            continue
        deviations.append(abs(own_slope[index] - common_slope))
    if deviations:
        spread_of_slopes = weighted_median(deviations, [1.0] * len(deviations))
    else:
        spread_of_slopes = 0.3
    common_variance = max(spread_of_slopes * spread_of_slopes / max(span, 1e-6), 1e-9)

    # How far the movement may yet go wrong: the movement is read off a window
    # of log time and carried over the rest of the horizon, and a launch week
    # does not keep the pace of its own first days.
    shift = DAMPING * common_slope * reach
    shift_uncertainty = math.sqrt(
        (math.sqrt(common_variance) * reach) ** 2 + (TREND_DOUBT * abs(shift)) ** 2
    )

    rows = []
    for index, trophy in enumerate(trophies):
        rate = last.rates[index]
        if rate is None:
            rate = 0.0
        if rate >= 99.99:
            # Everybody who is tracked has it, and nobody else ever will.
            rows.append({"id": trophy["id"], "q": [100.0, 100.0, 100.0, 100.0, 100.0]})
            continue

        censored = rate <= CENSORED
        if censored:
            # The page cannot say how far below the floor this trophy is, so
            # the movement is applied to where it probably lies, and the
            # forecast says so in the shape of its quantiles.
            level = LOGIT_FLOOR - DEPTH
            slope = common_slope
            spread_extra = 0.0
        else:
            # The forecast starts from the last thing the page said about this
            # trophy's rate, and carries the movement from there.
            level = logit(rate)
            # The trophy's own slope, shrunk towards the population's when its
            # own history is too short or too noisy to carry it alone.
            trust = common_variance / (own_variance[index] + common_variance)
            slope = trust * own_slope[index] + (1.0 - trust) * common_slope
            spread_extra = own_spread[index] * math.sqrt(max(reach, 0.0) / max(span, 1e-6))

        middle = level + (CENSOR_GAIN if censored else 1.0) * slope * reach
        sigma = math.sqrt(shift_uncertainty ** 2 + spread_extra ** 2)
        if span <= 0:
            # Nothing in the record says which way the rate is going, so the
            # only honest spread is the one the horizon alone allows.
            sigma = max(sigma, 0.5 * math.sqrt(max(reach, 0.0)) + 0.5)
        sigma = min(sigma, 3.5)
        up = sigma * ASYMMETRY_UP
        down = sigma * ASYMMETRY_DOWN

        # The quantiles of a normal move, and, for a trophy at the floor, the
        # chance that it stays there: the contest clamps the rate, so a trophy
        # that does not move is a trophy whose answer is the floor. The mass at
        # the floor is measured with the downside spread, because that is the
        # tail that reaches the floor.
        quantiles = []
        below = 0.0
        if censored:
            below = normal_cdf((LOGIT_FLOOR - middle) / down) if down > 0 else 1.0
        for level_p in levels:
            z = normal_quantile(level_p)
            if censored:
                if level_p <= below:
                    value = LOGIT_FLOOR
                else:
                    spread = up if z >= 0 else down
                    shifted = (normal_quantile((level_p - below) / max(1e-9, 1.0 - below))
                               * spread + middle)
                    value = max(LOGIT_FLOOR, shifted)
            else:
                value = middle + z * (up if z >= 0 else down)
            value = min(LOGIT_CEIL, max(LOGIT_FLOOR, value))
            quantiles.append(round4(inv_logit(value)))
        rows.append({"id": trophy["id"], "q": quantiles})

    return {"trophies": rows}
