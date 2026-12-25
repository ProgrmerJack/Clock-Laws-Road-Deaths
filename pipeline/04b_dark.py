"""The added risk in the dark, whatever the clock.

by_place   evening and morning: places where the sun has set and others where it has not, in the same week,
           under the same clock, at the same time of day -> results/darkness_by_place.json (Fig. 6b,c)
nights     22:00 to 5:00, when no law changes the light: places in the light nights of the north against
           darker ones in the same country, week, clock and half hour; the evening in the same way for
           comparison -> results/nights.json (Fig. 6d)
traffic    vehicles at Norway's permanent stations between 58 and 71 degrees north in light and in dark nights
           -> results/nights_traffic.json
darkness   the added risk as a share of all fatal crashes of the day, from the effects of the laws and of the
           nights, and from places -> results/darkness.json (Fig. 6a)
by_year    lives added by the dark, by country and year, where ten years or more are on record
           -> results/darkness_by_year.json (Fig. 6b)
same_hour  has the dark itself become more dangerous? The same hour in light and in dark over fifty years
           -> results/darkness_same_hour.json (Fig. 6c)
usage: 04b_dark.py [mode ...] (default: all; `darkness` needs the results of `by_place` and `nights`, `by_year`
those of `darkness`, `same_hour` those of `by_year`)"""

import importlib
import json
import sys
import zoneinfo
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from paths import DERIVED, RESULTS, TYPED
import clocks
import light
from crashes import COUNTRIES, HOURS, load, run, write
from estimate import average, many_places, odds_model, poisson_model, say, together

ON_FOOT = {
    "all": lambda X: np.ones(len(X), bool),
    "somebody on foot": lambda X: (X.foot > 0).values,
    "nobody on foot": lambda X: (X.foot == 0).values,
}
GROUPS = (
    "somebody on foot",
    "nobody on foot",
)  # with effects of their own; all crashes are the sum of the two
SINCE = (
    -30,
    0,
    30,
    60,
    90,
    120,
    180,
    240,
)  # minutes after sunset, or before sunrise, at which a class of darkness begins; the light before is the reference
HABITS = [
    "United States",
    "Mexico",
    "Brazil",
    "Australia",
    "Russia",
    "Kazakhstan",
]  # countries with several places; between countries habits differ as well as the light
SIDES = {"evening": (960, 1320), "morning": (300, 480)}
NIGHT = (1320, 300)
# degrees: the sun is this far below the horizon when civil twilight ends, about half an hour after sunset in
# most of the countries
LOW = -6


def _odd_years(X):
    return X[~X.d.dt.year.isin([2020, 2021])]


# ---------------------------------------------------------------- evening and morning, by minutes after sunset and before sunrise
def _cells(X, side):
    """Crashes by place, week of the year, clock and half hour, with the class of darkness at the middle of
    the half hour; half hour 0 stands for 11:00 to 14:00, light everywhere"""
    start, end = SIDES[side]
    half = np.where(
        X.m.between(660, 840, inclusive="left"),
        0,
        np.where(X.m.between(start, end, inclusive="left"), 1 + (X.m - start) // 30, -1),
    ).astype(int)
    X = X.assign(
        half=half,
        week=np.minimum((X.d.dt.dayofyear - 1) // 7, 51),
        sun=(X.sunset if side == "evening" else X.sunrise) + 60 * X.ahead,
    )[half >= 0]
    keys = ["place", "week", "ahead"]
    T = (
        X.groupby(keys, observed=True)
        .sun.mean()
        .reset_index()
        .merge(pd.DataFrame(dict(half=range(1 + (end - start) // 30))), how="cross")
    )
    T = T.merge(
        X.groupby([*keys, "half"], observed=True).size().rename("n").reset_index(),
        on=[*keys, "half"],
        how="left",
    ).fillna({"n": 0})
    since = (start + 30 * T.half - 15 - T.sun) * (1 if side == "evening" else -1)
    T["dark"] = np.where(T.half == 0, 0, np.digitize(since, SINCE))
    return _terms(T)


def _terms(T):
    """Free terms: place and half hour; week, clock and half hour, so that only places under the same clock
    are compared; place, week and clock"""
    for name, columns in {
        "place_half": ["place", "half"],
        "week_half": ["week", "ahead", "half"],
        "place_week": ["place", "week", "ahead"],
    }.items():
        T[name] = T.groupby(columns).ngroup()
    return T


def _by_place(X, country, group, side):
    """Crashes in every class of darkness against daylight"""
    T = _cells(X[(X.country == country).values & ON_FOOT[group](X)], side)
    classes = [k for k in range(1, len(SINCE) + 1) if (T.dark == k).any()]
    T = T.assign(**{str(k): (T.dark == k).astype(float) for k in classes})
    r = many_places(T, "n", [str(k) for k in classes])
    return {k: r[str(k)] | dict(crashes=int(T.n[T.dark == k].sum())) for k in classes}


def by_place():
    X = _odd_years(load(HABITS, switch_weeks=True))
    states = _odd_years(importlib.import_module("02_fatal_crashes").united_states())
    X["place"] = X.area.astype(str)
    us = (X.country == "United States").values
    assert us.sum() == len(states) and np.allclose(
        X.m[us].values, states.m.values
    )  # the same crashes in the same order
    X.loc[us, "place"] = states.state.astype(int).astype(str).values
    names = [f"{a} to {b}" for a, b in zip(SINCE, SINCE[1:])] + [f"more than {SINCE[-1]}"]
    done = run(
        X[["country", "place", "d", "m", "sunset", "sunrise", "ahead", "foot"]],
        {(g, s, c): (_by_place, c, g, s) for c in HABITS for g in ON_FOOT for s in SIDES},
        12,
    )
    out = {"places": {c: int(X.place[X.country == c].nunique()) for c in HABITS}}
    for g in ON_FOOT:
        out[g] = {s: {} for s in SIDES}
        for s in SIDES:
            for k, name in enumerate(names, 1):
                r = {
                    c: done[(g, s, c)][k]
                    for c in HABITS
                    if k in done[(g, s, c)] and done[(g, s, c)][k]["crashes"] >= 50
                }
                if len(r) > 1:
                    out[g][s][name] = r | {"together": together(list(r.values()))}
            print(
                f"{g}, {s}, minutes {'after sunset' if s == 'evening' else 'before sunrise'}: "
                + "; ".join(f"{n}: {say(r['together'])}" for n, r in out[g][s].items()),
                flush=True,
            )
    write("darkness_by_place", out)


# ---------------------------------------------------------------- the night, by the height of the sun
NORTH = {
    "Russia": ("russia", None),
    "Kazakhstan": ("kazakhstan_all", (2, 4)),
    "Great Britain": ("great_britain", (1, 1.5)),
    "United States": ("united_states", None),
    "Norway": ("norway", (1, 2)),
}  # table; size of a place in degrees (None: regions or states, with Alaska, cut into bands of 2 degrees of latitude)
FINE = (0.5, 1)  # degrees: within a place the sun is computed for cells of this size
SEVERITY = {"fatal": lambda X: X.dead > 0, "with an injury": lambda X: X.dead >= 0}
PERIODS = {"evening": SIDES["evening"], "night": NIGHT}
# what counts as dark and as light: height of the sun in degrees, and the hours of the night
CHECKS = {
    "dark, sun down": dict(low=-0.833),
    "dark, sun more than 12 degrees down": dict(low=-12),
    "dark against sunlight": dict(high=-0.833),
    "dark against twilight": dict(high=-0.833, against=2),
    "evening, dark against sunlight": dict(high=-0.833, period=SIDES["evening"]),
    "evening, dark against twilight": dict(high=-0.833, against=2, period=SIDES["evening"]),
    "23:00 to 4:00 only": dict(period=(1380, 240)),
    "places twice as large": dict(coarse=2),
    **{f"light of {w} weeks later": dict(shift=w) for w in (13, 26, 39)},
}  # the last three: false light, which should do nothing


def _north(country):
    """Crashes of a country that reaches far enough north, with their places and the clock in force (minutes
    from universal time)"""
    table, size = NORTH[country]
    more = {
        "Great Britain": ["severity"],
        "Norway": ["light"],
        "Russia": ["dead", "area"],
        "United States": ["dead", "state", "county_lat"],
    }.get(country, ["dead"])
    X = pd.read_parquet(DERIVED / f"{table}.parquet", columns=["d", "m", "tz", "lat", "lon", "foot", *more])
    if country == "United States":
        X = X.assign(lat=X.county_lat, area=X.state.astype(int))
    X = _odd_years(X[X.d.notna() & (X.m > 0) & (X.m < 1440) & X.lat.notna() & X.tz.notna()]).reset_index(
        drop=True
    )
    if country == "Great Britain":
        X["dead"] = (X.severity == 1).astype(int)
    if country == "Norway":
        X["dead"] = 0  # not public; Norway is used for crashes with an injury only
    X["region"] = X.area.astype(str) if size is None else ""
    X = X.rename(columns={"tz": "zone"}).merge(_calendar(X.rename(columns={"tz": "zone"})), on=["zone", "d"])
    return X[
        [
            "d",
            "m",
            "zone",
            "lat",
            "lon",
            "foot",
            "dead",
            "region",
            "offset",
            "ahead",
            *(["light"] if country == "Norway" else []),
        ]
    ]


def _calendar(X):
    """Every day on record in every zone, with the clock in force: minutes from universal time, and hours
    ahead of the lowest clock (America, where Alaska changed its standard time as well: ahead of standard
    time)"""
    Z = []
    for zone, d in X.groupby("zone").d:
        clock = clocks.offsets(zone, d.min(), d.max())
        standard = (
            [
                (v - zoneinfo.ZoneInfo(zone).dst(day.to_pydatetime().replace(hour=12)).total_seconds() / 60)
                for day, v in clock.items()
            ]
            if zone.startswith("America/")
            else clock.min()
        )
        Z.append(
            pd.DataFrame(
                dict(zone=zone, d=clock.index, offset=clock.values, ahead=(clock.values - standard) / 60)
            )
        )
    return _odd_years(pd.concat(Z, ignore_index=True))


def _by_sun(X, period, step=30, low=LOW, high=None, shift=0, calendar=None):
    """Crashes by place, week, clock, half hour (or hour) and side, with the number of days behind each count.
    side: 0 light, 1 dark (sun below `low` at the middle of the half hour on that day), 2 between `low` and
    `high`; half hour 0: 11:00 to 14:00. The sun is that of the cell of a place in which the crash happened,
    and the days of a place are divided among its cells like its crashes. shift: weeks by which the sun is
    taken from another season. Without a calendar every row of X is one day of a place (vehicles: column n)"""
    start, length = (period[0] - 720) % 1440, (period[1] - period[0]) % 1440
    after_noon = (X.m - 720) % 1440  # so that the night does not break at midnight
    half = np.where(
        X.m.between(660, 840, inclusive="left"),
        0,
        np.where((after_noon >= start) & (after_noon < start + length), 1 + (after_noon - start) // step, -1),
    ).astype(int)
    X, half = X[half >= 0], half[half >= 0]
    X = X.assign(cell=(X.lat // FINE[0]).astype(int) * 1000 + (X.lon // FINE[1]).astype(int))
    C = (
        X.groupby(["place", "cell"])
        .agg(lat=("lat", "median"), lon=("lon", "median"), zone=("zone", "first"), crashes=("m", "size"))
        .reset_index()
    )
    place = pd.factorize(C.place)[0]
    weight = C.crashes.values / np.bincount(place, C.crashes)[place]
    A, H = np.unique((X if calendar is None else calendar).ahead), 1 + length // step
    middle = (start + step * np.arange(H) - step / 2 + 720) % 1440
    shape = (place.max() + 1, 52, len(A), H, 3)

    def where(c, day, ahead, offset, half):
        h = light.height(
            C.lat.values[c], C.lon.values[c], middle[half] - offset, (day + 7 * shift - 1) % 365 + 1
        )
        side = np.where((half == 0) | (h >= (low if high is None else high)), 0, np.where(h < low, 1, 2))
        return np.ravel_multi_index(
            (place[c], np.minimum((day - 1) // 7, 51), np.searchsorted(A, ahead), half, side), shape
        )

    own = where(
        pd.MultiIndex.from_frame(C[["place", "cell"]]).get_indexer(
            pd.MultiIndex.from_frame(X[["place", "cell"]])
        ),
        X.d.dt.dayofyear.values,
        X.ahead.values,
        X.offset.values,
        half,
    )
    n, days = np.bincount(own, X.n if "n" in X else None, np.prod(shape)), np.zeros(np.prod(shape))
    if calendar is None:
        days = np.bincount(own, minlength=np.prod(shape))
    else:
        for zone, Z in calendar.assign(day=calendar.d.dt.dayofyear).groupby("zone"):
            Z, c = (
                Z.groupby(["day", "ahead", "offset"]).size().rename("days").reset_index(),
                np.flatnonzero(C.zone == zone),
            )
            if len(c):
                cell, row = np.repeat(c, len(Z)), np.tile(np.arange(len(Z)), len(c))
                for k in range(H):
                    days += np.bincount(
                        where(
                            cell,
                            Z.day.values[row],
                            Z.ahead.values[row],
                            Z.offset.values[row],
                            np.full(len(row), k),
                        ),
                        weight[cell] * Z.days.values[row],
                        len(days),
                    )
    T = pd.DataFrame(
        dict(zip(("place", "week", "ahead", "half", "side"), np.unravel_index(np.flatnonzero(days), shape)))
        | dict(n=n[days > 0], days=days[days > 0])
    )
    return _terms(T.assign(dark=(T.side == 1).astype(float)))


def _night(X, country, severity, group, period, low=LOW, high=None, coarse=1, shift=0, against=0):
    """Crashes in the dark (sun below `low`) against those in the light; with `high`, the time between the two
    heights has a coefficient of its own, or is what the dark is set against (against=2)"""
    X, size = X[country], NORTH[country][1] or (2, 360)
    calendar = _calendar(X)
    X = X[SEVERITY[severity](X).values & ON_FOOT[group](X)]
    X = X.assign(
        place=X.zone
        + "_"
        + X.region
        + "_"
        + (X.lat // (coarse * size[0])).astype(int).astype(str)
        + "_"
        + (X.lon // (coarse * size[1])).astype(int).astype(str)
    )
    T = _by_sun(X, period, low=low, high=high, shift=shift, calendar=calendar)
    q = (T.half > 0).values
    other = (q & (T.side == 2 - against).values).astype(float)
    r = many_places(T.assign(other=other), "n", ["dark", *(["other"] if high is not None else [])], "days")[
        "dark"
    ]
    return r | dict(
        dark=int(T.n[q & (T.side == 1)].sum()),
        light=int(T.n[q & (T.side == against)].sum()),
        places=int(T.place.nunique()),
    )


def nights():
    X, out = {c: _north(c) for c in NORTH}, {}
    use = lambda c, s: (
        c != ("Norway" if s == "fatal" else "United States")
    )  # killed not public; only fatal crashes on record
    jobs = {
        (s, g, p, c): (_night, c, s, g, period)
        for c in NORTH
        for s in SEVERITY
        for g in GROUPS
        for p, period in PERIODS.items()
        if use(c, s)
    }
    checks = {
        "fatal": list(CHECKS),
        "with an injury": ["dark against twilight", "evening, dark against twilight"],
    }
    jobs |= {
        (s, g, name, c): (_check, c, s, g, name)
        for s in SEVERITY
        for name in checks[s]
        for c in NORTH
        for g in GROUPS
        if use(c, s)
    }
    done = run(X, jobs, 12)
    for s in SEVERITY:
        for g in GROUPS:
            r = {
                p: {c: done[(s, g, p, c)] for c in NORTH if use(c, s) and done[(s, g, p, c)]["se"] < 1.5}
                for p in [*PERIODS, *checks[s]]
            }
            a, b = (
                r["dark against twilight"],
                r["evening, dark against twilight"],
            )  # the same step of light at night and in the evening
            r["night minus evening"] = {
                c: dict(log=a[c]["log"] - b[c]["log"], se=float(np.hypot(a[c]["se"], b[c]["se"])))
                for c in a
                if c in b
            }
            for p in r:
                r[p]["together"] = together(list(r[p].values()))
                print(
                    f"{s}, {g}, {p}: "
                    + "; ".join(
                        f"{c} {say(v)}"
                        + (f" (dark {v['dark']:,}, light {v['light']:,})" if "dark" in v else "")
                        for c, v in r[p].items()
                    ),
                    flush=True,
                )
            out[f"{s}, {g}"] = r
    out["records"] = {
        c: dict(
            crashes=len(Z),
            on_foot=int((Z.foot > 0).sum()),
            first=int(Z.d.dt.year.min()),
            last=int(Z.d.dt.year.max()),
        )
        for c, Z in X.items()
    }
    # does the light noted by the police at the place of the crash fit the height of the sun?
    N = X["Norway"][X["Norway"].light.notna()]
    h = light.height(N.lat.values, N.lon.values, (N.m - N.offset).values, N.d.dt.dayofyear.values)
    late = ((N.m >= NIGHT[0]) | (N.m < NIGHT[1])).values
    out["light noted, Norway"] = {
        name: dict(
            crashes=int(q.sum()),
            dark=float((N.light[q] == "dark").mean()),
            twilight=float((N.light[q] == "twilight").mean()),
            daylight=float((N.light[q] == "daylight").mean()),
        )
        for name, q in {
            "sun more than 12 degrees down": h < -12,
            "sun 6 to 12 degrees down": (h >= -12) & (h < LOW),
            "sun up to 6 degrees down": (h >= LOW) & (h < -0.833),
            "sun up": h >= -0.833,
            "22:00 to 5:00, sun up": late & (h >= -0.833),
        }.items()
    }
    print(out["light noted, Norway"])
    write("nights", out)


def _check(X, country, severity, group, name):
    options = dict(CHECKS[name])
    return _night(X, country, severity, group, options.pop("period", NIGHT), **options)


def traffic():
    """Do more vehicles drive in light nights? Hourly counts at Norway's permanent stations, every second week
    of 2019 and 2023"""
    X = pd.read_parquet(DERIVED / "norway_traffic.parquet")
    X["place"], X["zone"], X["d"], X["m"], X["ahead"] = (
        X.station,
        "Europe/Oslo",
        X.time.dt.normalize(),
        X.time.dt.hour * 60,
        (X.offset - 60) / 60,
    )  # a row is an hour of a station
    out = {}
    for name, period in PERIODS.items():
        for where, q in {"all": X.lat > 0, "north of 65 degrees": X.lat >= 65}.items():
            T = _by_sun(X[q], period, 60)
            r = many_places(T, "n", ["dark"], "days")["dark"]
            out[f"{name}, {where}"] = r | dict(
                vehicles=int(T.n[T.half > 0].sum()), stations=int(T.place.nunique())
            )
            print(
                f"vehicles in the dark against light, {name}, {where}: {say(r)}; {out[f'{name}, {where}']['vehicles']:,} vehicles, {out[f'{name}, {where}']['stations']} stations",
                flush=True,
            )
    out["days"] = int(X.d.nunique())
    write("nights_traffic", out)


# ---------------------------------------------------------------- the added risk over the whole day
PARTS = {
    "evening": (720, 1320),
    "night": NIGHT,
    "morning": (300, 720),
}  # every minute in the dark belongs to one of them
DEFINITIONS = {"main": 30, "dark from sunset on": 0, "dark from 45 minutes after sunset": 45}


def _dark(X, twilight=light.TWILIGHT):
    """Crashes more than `twilight` minutes after the true sunset and before the next true sunrise, by part of
    the day; minutes since the last sunset and to the next sunrise"""
    e, r = X.after_sunset - 60 * X.ahead, X.after_sunrise - 60 * X.ahead
    morning = e + r < 0  # before the middle of the day
    since, until = e + 1440 * morning, 1440 * ~morning - r
    dark = ((since > twilight) & (until > twilight)).values
    return (
        {
            p: dark & (X.m.between(a, b, inclusive="left") if a < b else (X.m >= a) | (X.m < b)).values
            for p, (a, b) in PARTS.items()
        },
        since.values,
        until.values,
    )


def _in_number(X, country, win, group):
    return importlib.import_module("05_other_hours").one_number(X[ON_FOOT[group](X)], country, win)


def _own(r, country):
    """The effect of one country, shrunk towards the mean of all as far as its error demands"""
    mean, tau2 = r["together"], r["together"]["tau"] ** 2
    if country not in r or tau2 == 0:
        return mean["log"], float(np.hypot(mean["se"], mean["tau"]))
    a, b = 1 / r[country]["se"] ** 2, 1 / tau2
    return (r[country]["log"] * a + mean["log"] * b) / (a + b), (a + b) ** -0.5


def darkness():
    """Of all fatal crashes of the day, those in the dark, and the part of them that the dark adds. Evening:
    the fall in number of the evening hour when it is light; morning: the reverse of the rise of the morning
    hour when it is dark; night: the change found between dark and lighter places at night. By country with
    its own effects, and as the median of the countries with the common effects"""
    X, Y = load(), load(switch_weeks=True)
    N, B = json.load(open(RESULTS / "nights.json")), json.load(open(RESULTS / "darkness_by_place.json"))
    done = run(X, {(g, w, c): (_in_number, c, w, g) for g in GROUPS for w in HOURS for c in COUNTRIES}, 12)
    effect = {
        g: {w: {c: done[(g, w, c)] for c in COUNTRIES if done[(g, w, c)]["se"] < 1.5} for w in HOURS}
        for g in GROUPS
    }
    for g in GROUPS:
        for w in HOURS:
            effect[g][w]["together"] = together(list(effect[g][w].values()))
            print(f"in number, {g}, {w}: {say(effect[g][w]['together'])}", flush=True)
    draw = np.random.default_rng(1).standard_normal((len(GROUPS), len(PARTS), 20000))
    night = {g: N[f"fatal, {g}"]["night"] for g in GROUPS}
    known = (Y.foot >= 0).values
    here = {c: (Y.country == c).values for c in COUNTRIES}
    size = {
        (g, c): float((ON_FOOT[g](Y) & here[c]).sum() / (known & here[c]).sum())
        for g in GROUPS
        for c in COUNTRIES
    }
    ends = lambda v: dict(low=float(np.percentile(v, 2.5)), high=float(np.percentile(v, 97.5)))

    def added(share, evening, morning, dark, z=None, same_night=False):
        """Part of the group's crashes that the dark adds; evening, morning, dark (at night): (log effect,
        error); z: draws"""
        z = np.zeros((3, 1)) if z is None else z
        e, m = evening[0] + evening[1] * z[0], morning[0] + morning[1] * z[2]
        n = -e if same_night else dark[0] + dark[1] * z[1]
        return (
            share["evening"] * (1 - np.exp(e))
            + share["morning"] * (1 - np.exp(-m))
            + share["night"] * (1 - np.exp(-n))
        )

    def country(share, c, effects, **options):
        value = {g: float(added(share[g][c], *effects(g, c), **options)[0]) for g in GROUPS}
        drawn = {g: added(share[g][c], *effects(g, c), z=draw[i], **options) for i, g in enumerate(GROUPS)}
        for v in (value, drawn):
            v["all"] = sum(size[(g, c)] * v[g] for g in GROUPS)
        return value, drawn

    def median(pairs, g):
        return dict(share=float(np.median([v[g] for v, _ in pairs]))) | ends(
            np.median([d[g] for _, d in pairs], axis=0)
        )

    common = lambda g, c: [
        (r["together"]["log"], r["together"]["se"]) for r in (*(effect[g][w] for w in HOURS), night[g])
    ]
    own = lambda g, c: [_own(r, c) for r in (*(effect[g][w] for w in HOURS), night[g])]
    out = {"effects": effect, "night": night} | {g: {} for g in ON_FOOT}
    shares = {}
    for name, twilight in DEFINITIONS.items():
        dark, after, before = _dark(Y, twilight)
        shares[name] = {
            g: {c: {p: float(dark[p][here[c] & ON_FOOT[g](Y)].mean()) for p in PARTS} for c in COUNTRIES}
            for g in ON_FOOT
        }
        pairs = [country(shares[name], c, common) for c in COUNTRIES]
        for g in ON_FOOT:
            out[g][name] = {
                "together": median(pairs, g)
                | dict(in_the_dark=float(np.median([sum(shares[name][g][c].values()) for c in COUNTRIES])))
            }
    S = shares["main"]
    without = {g: {c: S[g][c] | {"night": 0.0} for c in COUNTRIES} for g in ON_FOOT}
    for c in COUNTRIES:
        value, drawn = country(S, c, own)
        early, _ = country(without, c, own)
        for g in ON_FOOT:
            out[g]["main"][c] = dict(
                share=value[g],
                without_night=early[g],
                in_the_dark=sum(S[g][c].values()),
                **{p: S[g][c][p] for p in PARTS},
            ) | ends(drawn[g])
    for name, share, options in (
        ("without the night", without, {}),
        ("the night like the evening", S, dict(same_night=True)),
    ):
        pairs = [country(share, c, common, **options) for c in COUNTRIES]
        for g in ON_FOOT:
            out[g][name] = {"together": median(pairs, g)}
    for g in ON_FOOT:
        out[g]["main"]["together"]["without_night"] = out[g]["without the night"]["together"]["share"]
    # from places alone: every class of time after sunset and before sunrise with its own ratio, and the night
    # as found in the north
    names = [f"{a} to {b}" for a, b in zip(SINCE, SINCE[1:])] + [f"more than {SINCE[-1]}"]
    dark, after, before = _dark(Y)
    pairs = []
    for c in COUNTRIES:
        value, drawn, late, late_drawn = {}, {}, {}, {}
        for i, g in enumerate(GROUPS):
            q = here[c] & ON_FOOT[g](Y)
            r = N[f"fatal, {g}"]["night"]["together"]
            share = float(dark["night"][q].mean())
            value[g], drawn[g] = (
                share * (1 - np.exp(-r["log"])),
                share * (1 - np.exp(-(r["log"] + r["se"] * draw[i, 1]))),
            )
            late[g], late_drawn[g] = value[g], drawn[g]
            for s, since, z in (("evening", after, draw[i, 0]), ("morning", before, draw[i, 2])):
                for k in range(SINCE.index(light.TWILIGHT), len(SINCE)):
                    v = (B[g][s].get(names[k]) or B[g][s][list(B[g][s])[-1]])[
                        "together"
                    ]  # a class too rare for an estimate takes that of the class before
                    share = float(
                        (
                            dark[s]
                            & q
                            & (since > SINCE[k])
                            & (since <= (SINCE[k + 1] if k + 1 < len(SINCE) else np.inf))
                        ).sum()
                        / q.sum()
                    )
                    value[g] += share * (1 - np.exp(-v["log"]))
                    drawn[g] = drawn[g] + share * (1 - np.exp(-(v["log"] + v["se"] * z)))
        for v in (value, drawn, late, late_drawn):
            v["all"] = sum(size[(g, c)] * v[g] for g in GROUPS)
        pairs.append(
            (
                value,
                drawn,
                {g: value[g] - late[g] for g in value},
                {g: drawn[g] - late_drawn[g] for g in drawn},
            )
        )
    for g in ON_FOOT:
        out[g]["from places, without the night"] = {"together": median([p[2:] for p in pairs], g)}
        out[g]["from places"] = {
            "together": median([p[:2] for p in pairs], g)
            | dict(
                without_night=out[g]["from places, without the night"]["together"]["share"],
                in_the_dark=out[g]["main"]["together"]["in_the_dark"],
            )
        }
        v = out[g]["main"]
        print(
            f"{g}: added by the dark {100 * v['together']['share']:.1f} % ({100 * v['together']['low']:.1f} to {100 * v['together']['high']:.1f}), in the dark {100 * v['together']['in_the_dark']:.0f} % | "
            + "; ".join(
                f"{c} {100 * v[c]['share']:.1f} ({100 * v[c]['low']:.1f} to {100 * v[c]['high']:.1f}) of {100 * v[c]['in_the_dark']:.0f}"
                for c in COUNTRIES
            )
            + " | "
            + "; ".join(
                f"{n} {100 * r['together']['share']:.1f} ({100 * r['together']['low']:.1f} to {100 * r['together']['high']:.1f})"
                for n, r in out[g].items()
            ),
            flush=True,
        )
    # people killed a year in the United States
    U = here["United States"] & Y.year.isin([*range(2015, 2020), *range(2022, 2025)]).values
    killed, number, drawn = (
        Y.dead.values,
        {},
        0.0,
    )  # people killed in crashes of each group, not people of the group
    for i, g in enumerate(GROUPS):
        q = U & ON_FOOT[g](Y)
        a_year = {p: float(killed[q & dark[p]].sum() / 8) for p in PARTS}
        number[g] = float(added(a_year, *own(g, "United States"))[0])
        drawn = drawn + added(a_year, *own(g, "United States"), z=draw[i])
    out["United States, killed a year"] = dict(
        all=float(killed[U].sum() / 8), number=sum(number.values()), on_foot=number["somebody on foot"]
    ) | ends(drawn)
    print(out["United States, killed a year"])
    write("darkness", out)


# ---------------------------------------------------------------- the years
# police records of all fatal crashes for ten years or more, whole years. Not used: Mexico (deaths with an
# unknown road user rose from 41 to 52 %), Uruguay (seven years), single regions and cities, Slovakia (main
# roads). Brazil: death certificates, which name the road user more often in later years
YEARS = {
    "United States": (1975, 2024),
    "Great Britain": (1979, 2025),
    "Australia": (1989, 2014),
    "Russia": (2015, 2025),
    "Kazakhstan": (2013, 2025),
    "France": (2005, 2025),
    "Poland": (2007, 2024),
    "Belgium": (2005, 2025),
    "Czechia": (2007, 2025),
    "Portugal": (2004, 2018),
    "Slovenia": (1995, 2024),
    "Israel": (2013, 2025),
    "Lithuania": (2013, 2023),
    "Estonia": (2011, 2025),
    "Brazil": (2006, 2024),
}
GAPS = ["moskovskaia-oblast", "kamchatskii-krai"]  # Russian regions missing from the source in some years


def by_year():
    """People killed because of the dark in every year: those killed in the dark, by group and part of the day,
    times the part that the dark adds in this country, which is held constant over the years"""
    D, N = json.load(open(RESULTS / "darkness.json")), json.load(open(RESULTS / "nights.json"))
    P = pd.read_csv(TYPED / "population.csv").set_index(["country", "year"]).people / 1e6
    Y = load(switch_weeks=True)
    Y = Y[~Y.area.isin(GAPS)]
    dark, _, _ = _dark(Y)
    year, rng = Y.d.dt.year.values, np.random.default_rng(2)
    draw, out = rng.standard_normal((len(GROUPS), len(PARTS), 20000)), {}
    for c, (first, last) in YEARS.items():
        here = (Y.country == c).values if c in COUNTRIES else (Y.area == c).values
        effects = c if c in COUNTRIES else "Continental Europe and Israel"
        years = [y for y in range(first, last + 1) if (here & (year == y)).any()]
        sums = lambda q: np.bincount(year[q] - first, Y.dead.values[q], last - first + 1)[
            np.array(years) - first
        ]
        number, drawn, on_foot, killed_dark = 0.0, 0.0, 0.0, 0.0
        for i, g in enumerate(GROUPS):
            r = [_own(v, effects) for v in (*(D["effects"][g][w] for w in HOURS), N[f"fatal, {g}"]["night"])]
            sign = (-1, 1, 1)  # the evening effect is light against dark, the others dark against light
            for p, (e, s), k, z in zip(("evening", "morning", "night"), r, sign, draw[i]):
                n = sums(here & dark[p] & ON_FOOT[g](Y))
                part, parts = 1 - np.exp(-k * e), 1 - np.exp(-k * (e + s * z))
                number, killed_dark = number + n * part, killed_dark + n
                on_foot = on_foot + n * part * (g == "somebody on foot")
                drawn = drawn + rng.poisson(n[:, None], (len(n), 20000)) * parts
        people = np.array([P.get(("United Kingdom" if c == "Great Britain" else c, y)) for y in years])
        killed, years_ = sums(here), np.array(years)

        def mean(q):
            v = drawn[q].mean(axis=0)
            return dict(
                years=[int(years_[q].min()), int(years_[q].max())],
                number=float(number[q].mean()),
                low=float(np.percentile(v, 2.5)),
                high=float(np.percentile(v, 97.5)),
                per_million=float(number[q].sum() / people[q].sum()),
                share=float(number[q].sum() / killed[q].sum()),
            )

        def change(a, b):
            v = drawn[b].mean(axis=0) / drawn[a].mean(axis=0)
            return dict(
                ratio=float(number[b].mean() / number[a].mean()),
                low=float(np.percentile(v, 2.5)),
                high=float(np.percentile(v, 97.5)),
            )

        a, b = np.isin(years_, years[:3]), np.isin(years_, years[-3:])
        out[c] = dict(
            years=years,
            added=[float(v) for v in number],
            added_on_foot=[float(v) for v in on_foot],
            killed_in_the_dark=[int(v) for v in killed_dark],
            killed=[int(v) for v in killed],
            per_million=[float(v) for v in number / people],
            first=mean(a),
            last=mean(b),
            change=change(a, b),
        )
        if (
            first <= 2008 and last >= 2022
        ):  # countries on record from the lowest years of the United States on
            out[c]["since 2008 to 2010"] = change(np.isin(years_, [2008, 2009, 2010]), b)
        if first <= 1979:
            out[c]["around 1980"] = mean(np.isin(years_, [1979, 1980, 1981]))
        k = int(np.argmin(np.convolve(number, np.ones(3), "valid")))
        q = np.isin(years_, years[k : k + 3])  # the lowest three years in a row
        out[c]["lowest"], out[c]["since the lowest"] = mean(q), change(q, b)
        r = out[c]
        print(
            f"{c}: {r['first']['number']:,.0f} a year in {r['first']['years']}, {r['last']['number']:,.0f} ({r['last']['low']:,.0f} to {r['last']['high']:,.0f}) in {r['last']['years']}, times {r['change']['ratio']:.2f} ({r['change']['low']:.2f} to {r['change']['high']:.2f}); per million {r['first']['per_million']:.1f} and {r['last']['per_million']:.1f}; lowest {r['lowest']['number']:,.0f} in {r['lowest']['years']}, since then times {r['since the lowest']['ratio']:.2f} ({r['since the lowest']['low']:.2f} to {r['since the lowest']['high']:.2f})",
            flush=True,
        )
    write("darkness_by_year", out)


PERIODS_US = [(1976, 1986), (1987, 1996), (1997, 2006), (2007, 2015), (2016, 2024)]  # by the law on the dates
AGES = {
    "16 and over": lambda W: W.age >= 16,
    "under 16": lambda W: W.age < 16,
    "16 to 64": lambda W: W.age.between(16, 64),
    "65 and over": lambda W: W.age >= 65,
    "all ages": lambda W: W.m >= 0,
}
BEFORE, SINCE_THEN = (2005, 2011), (2015, 2024)  # around the lowest years, and the latest


def _evening_step(T, period=None):
    """The step of the evening hour at all switches together, dark against light; free terms for every switch
    and for the weekdays of every decade, a line on each side of the switch in every period, the first week and
    days with unusual traffic. period None: the change of the step in ten years"""
    S = importlib.import_module("06_total_number")
    T, days = T.copy(), pd.DatetimeIndex(T.d)
    dark = np.where(T.spring, T.k < 0, T.k >= 0).astype(float)
    T["weekday"] = days.dayofweek.astype(str) + "_" + (days.year // 10).astype(str)
    linear = []
    for i, (a, b) in enumerate(PERIODS_US):
        for spring in (True, False):
            q = (T.start.dt.year.between(a, b) & (T.spring == spring)).astype(float)
            if q.any():
                T[f"slope {i}{spring}"], T[f"after {i}{spring}"] = q * T.k / 10, q * T.k.clip(lower=0) / 10
                linear += [f"slope {i}{spring}", f"after {i}{spring}"]
    for spring in (True, False):
        T[f"first week {spring}"] = (T.k.between(0, 6) & (T.spring == spring)).astype(float)
        linear.append(f"first week {spring}")
    for k, v in S.feasts(days, T.country.iloc[0]).items():
        if v.any():
            T[k] = v
            linear.append(k)
    if period is None:
        T["level"], T["ahead"] = dark, dark * (T.start.dt.year - 2000) / 10
        linear.append("level")
    else:
        q = T.start.dt.year.between(*period).values
        T["others"], T["ahead"] = dark * ~q, dark * q
        linear.append("others")
    return poisson_model(T, "n", ["switch", "weekday"], linear, clusters=("switch",))


def _switches(X, country, name, weeks):
    S = importlib.import_module("06_total_number")
    T = [S.around_switches(X, country, name, s, weeks) for s in (True, False)]
    T = pd.concat([v.assign(spring=s) for v, s in zip(T, (True, False))], ignore_index=True)
    return T.assign(country=country)


def _by_day(Q, groups):
    """For every time zone the clock of every day and the deaths or crashes of the evening hour"""
    Q, out = Q[(Q.after_sunset >= 0) & (Q.after_sunset < 60)], []
    N = pd.DataFrame({n: Q[f(Q).values].groupby(["tz", "d"]).size() for n, f in groups.items()}).fillna(0)
    for z, Z in N.groupby(level="tz"):
        clock = clocks.offsets(z, Q.d.min(), Q.d.max())
        out.append((clock, Z.droplevel("tz").reindex(clock.index, fill_value=0)))
    return out


def _growth(W, place):
    """Deaths on foot in the evening in the later years against the earlier ones, where the half hour is dark
    against where it is light: free terms for place and half hour, and for place, week and clock. Half hours
    within 30 minutes of sunset are left out; 11:00 to 14:00 is in the model as well"""
    start, end = SIDES["evening"]
    half = np.where(W.m.between(660, 840, inclusive="left"), 0, 1 + (W.m - start) // 30)
    q = (half == 0) | W.m.between(start, end, inclusive="left")
    since = start + 30 * half - 15 - (W.sunset + 60 * W.ahead)
    q &= (half == 0) | (since.abs() >= 30)
    week, year = np.minimum((W.d.dt.dayofyear - 1) // 7, 51), W.d.dt.year
    X = pd.DataFrame(
        dict(
            window=np.where(
                year.between(*SINCE_THEN), "later", np.where(year.between(*BEFORE), "unchanged", "")
            ),
            season=place + "_" + pd.Series(half, W.index).astype(int).astype(str),
            time=place + "_" + week.astype(str) + "_" + W.ahead.astype(str),
            ahead=((half > 0) & (since >= 30)).astype(float),
            area=place,
            cluster=place,
            year=place,
        )
    )[q & ~year.isin([2020, 2021])]
    return odds_model(X, "later")


def same_hour():
    U = clocks.january_offset
    W = pd.read_parquet(DERIVED / "united_states_on_foot.parquet")
    W = W[W.tz.str.contains("/", na=False) & ~W.state.isin([2, 15]) & W.d.notna()]
    W = clocks.on_lower_clock(W, "United States", {z: U(z) for z in W.tz.unique()})
    G = load(["Great Britain"], switch_weeks=True)
    X = {
        "United States": _by_day(W, AGES),
        "Great Britain": _by_day(G, {"all ages": lambda Q: Q.foot > 0}),
    }
    out = {"United States": {}, "Great Britain": {}}
    for c, names in (("United States", AGES), ("Great Britain", ["all ages"])):
        for n in names:
            T = {w: _switches(X, c, n, w) for w in (4, 6, 8)}
            r = {"in ten years": average([_evening_step(T[w]) for w in T])}
            if c == "United States":
                N = _switches(X, c, n, 5)
                N = N[N.k.between(-28, -1) | N.k.between(7, 34)]
                N["dark"] = np.where(N.spring, N.k < 0, N.k >= 0)
                r["periods"] = []
                for a, b in PERIODS_US:
                    Q = N[N.start.dt.year.between(a, b)]
                    s = Q.groupby("dark").n.sum()
                    r["periods"].append(
                        average([_evening_step(T[w], (a, b)) for w in T])
                        | dict(
                            years=[a, b],
                            switches=int(Q.switch.nunique()),
                            in_the_light=int(s[False]),
                            in_the_dark=int(s[True]),
                        )
                    )
            out[c][n] = r
            e = lambda v, sign=1: (
                f"{np.exp(v['log']):.2f} ({np.exp(v['log'] - 1.96 * v['se']):.2f} to {np.exp(v['log'] + 1.96 * v['se']):.2f})"
            )
            print(
                f"{c}, {n}: dark against light, in ten years times {e(r['in ten years'])}; "
                + "; ".join(
                    f"{v['years'][0]}-{v['years'][1]} {e(v)}, deaths a switch {v['in_the_light'] / v['switches']:.1f} light, {v['in_the_dark'] / v['switches']:.1f} dark"
                    for v in r.get("periods", [])
                ),
                flush=True,
            )
    # children, once killed mostly by day, have become rare
    y, child, known = W.d.dt.year, W.age < 16, W.age.notna()
    day = (W.after_sunrise > 60 * W.ahead) & (W.after_sunset < 60 * W.ahead)
    then, now = y.between(1975, 1979), y.between(2020, 2024)
    out["children"] = {
        "share 1975 to 1979": float(child[then & known].mean()),
        "share 2020 to 2024": float(child[now & known].mean()),
        "of them by day, 1975 to 1979": float(day[then & child].mean()),
        "of the others by day, 1975 to 1979": float(day[then & known & ~child].mean()),
    }
    # a check of `by_year` without the computed sun: people killed in crashes with somebody on foot where the
    # police noted darkness (street lamps lit or not), last against lowest or first years
    Y, out["the toll by the light that the police noted"] = (
        json.load(open(RESULTS / "darkness_by_year.json")),
        {},
    )
    for c, table, before in (
        ("United States", "united_states", "lowest"),
        ("Great Britain", "great_britain", "first"),
    ):
        X_, r = pd.read_parquet(DERIVED / f"{table}.parquet", columns=["d", "dead", "foot", "lit"]), Y[c]
        noted = X_.dead[(X_.foot > 0) & X_.lit.notna()].groupby(X_.d.dt.year).sum()
        computed = pd.Series(r["added_on_foot"], r["years"])
        out["the toll by the light that the police noted"][c] = {
            name: float(np.divide(*(n.loc[slice(*r[k]["years"])].mean() for k in ("last", before))))
            for name, n in (("noted by the police", noted), ("computed", computed))
        }
    A = W[W.age >= 16]
    cells = A.tz + (A.lon // 4).astype(int).astype(str) + "_" + (A.lat // 4).astype(int).astype(str)
    out["growth in the dark against light"] = {
        "states": _growth(A, A.state.astype(int).astype(str)),
        "cells of 4 degrees": _growth(A, cells),
    }
    m, y = A.m, A.d.dt.year
    hours = {"5:00 to 16:00": (300, 960), "16:00 to 22:00": SIDES["evening"], "22:00 to 5:00": NIGHT}
    out["deaths a year by hour"] = {
        n: [
            float(
                (h & y.between(*p) & ~y.isin([2020, 2021])).sum() / (p[1] - p[0] + 1 - 2 * (p == SINCE_THEN))
            )
            for p in (BEFORE, SINCE_THEN)
        ]
        for n, (a, b) in hours.items()
        for h in [m.between(a, b, inclusive="left") if a < b else (m >= a) | (m < b)]
    }
    dark, _, _ = _dark(A)
    light_ = {
        "by day": (A.after_sunrise > 60 * A.ahead) & (A.after_sunset < 60 * A.ahead),
        "in the dark": dark["evening"] | dark["night"] | dark["morning"],
    }
    a_year = lambda q, p: float(
        (q & y.between(*p) & ~y.isin([2020, 2021])).sum() / (p[1] - p[0] + 1 - 2 * (p == SINCE_THEN))
    )
    out["deaths a year by light"] = {
        n: [a_year(q, p) for p in (BEFORE, SINCE_THEN)] for n, q in light_.items()
    }
    # places compared with one another, with the classes of `by_place`, by decade: 30 to 60 minutes after sunset
    F = load(["United States"], switch_weeks=True)
    F["place"] = (
        importlib.import_module("02_fatal_crashes").united_states().state.astype(int).astype(str).values
    )
    F = _odd_years(F[F.foot > 0])
    parts = {(a, a + 9): F[F.d.dt.year.between(a, a + 9)] for a in range(1975, 2025, 10)}
    done = {k: _by_place(v, "United States", "somebody on foot", "evening") for k, v in parts.items()}
    k = SINCE.index(30) + 1
    out["places by decade"] = [r[k] | dict(years=list(years)) for years, r in done.items()]
    print({k: v for k, v in out.items() if k not in X}, flush=True)
    write("darkness_same_hour", out)


if __name__ == "__main__":
    for mode in sys.argv[1:] or ["by_place", "nights", "traffic", "darkness", "by_year", "same_hour"]:
        globals()[mode]()
