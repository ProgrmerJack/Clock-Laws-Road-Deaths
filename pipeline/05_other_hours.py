"""What happens outside the two hours?

parts      hours whose light no law changed, in four parts of the day, each against the other three ->
           results/other_hours.json
numbers    the evening and the morning hour counted as numbers a week, not as odds -> results/numbers.json
totals     all fatal crashes a week, years compared with each other -> results/totals.json
midday     the same for midday and afternoon, whose light no law touches: a check of `totals` ->
           results/totals_midday.json
equal_days Great Britain and the continent: the parts of the day and the whole day by equal days of the year,
           a check of the step at the switch -> results/equal_days.json
usage: 05_other_hours.py [mode ...] (default: all)

`totals` compares the same weeks of the year between years with and without the clock ahead. The seasons of
traffic change slowly over the decades; this is allowed for in nine ways, up to a curve of the seasons of its
own for every year, with and without 2020 and 2021. The error of each estimate is at least the scatter of 21
made-up laws, for which the pattern of the clock is moved by 6 to 46 weeks while the true one stays in the
model. The step at the switch within the same year (06_total_number.py) does not need these allowances."""

import importlib
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import paths  # noqa: F401
import clocks
from crashes import COUNTRIES, EQUAL_DAYS, HOURS, load, run, write
from estimate import average, odds_model, percent, poisson_model, say, together
from light import PARTS, part_of_day, whole_day


def one_part(X, country, part):
    Z = X[X.country == country]
    return odds_model(Z, part, column="part", reference=[p for p in PARTS if p != part])


def parts():
    X = load()
    X["part"] = part_of_day(X.after_sunset, X.after_sunrise, X.window)
    X = X[X.part != ""]
    done, out = run(X, {(p, c): (one_part, c, p) for p in PARTS for c in COUNTRIES}), {}
    for p in PARTS:
        r = {c: done[(p, c)] for c in COUNTRIES}
        out[p] = r | {"together": together(list(r.values()))}
        print(
            f"{p} ({PARTS[p]}): {say(out[p]['together'])} | "
            + "; ".join(f"{c} {say(v)}" for c, v in r.items()),
            flush=True,
        )
    write("other_hours", out)


def cells(X, country, per, columns):
    """Crashes a cell of area, year and week (or month); cells without a crash count as 0"""
    Z = X[X.country == country]
    keys = ["area", "year", per, "ahead"]
    T = (
        Z.groupby([*keys, "window"])
        .size()
        .unstack(fill_value=0)
        .reindex(columns=columns, fill_value=0)
        .reset_index()
    )
    first = Z.groupby(keys)[["season", "time"]].first().reset_index()
    return T.merge(first, on=keys)


def every_day(Z):
    """All days of the records of every country without a change of the law, also those without a fatal crash,
    with the terms for equal days of the year"""
    P = []
    for (area, tz), g in Z.groupby(["area", "tz"], observed=True):
        days = pd.date_range(f"{g.d.min().year}-01-01", f"{g.d.max().year}-12-31")
        clock = clocks.offsets(tz, days[0], days[-1])
        P.append(
            pd.DataFrame(
                dict(area=area, tz=tz, d=days, ahead=(clock - clock.min()).values / 60, year=days.year)
            )
        )
    T = importlib.import_module("02_fatal_crashes").equal_days(pd.concat(P, ignore_index=True))
    return T[~T.mixed]


def _by_equal_days(X, country, part):
    Z = X[X.country == country]
    q = (
        np.ones(len(Z), bool)
        if part == "whole day"
        else np.isin(Z.day_part, part.split(" and around ") if part.startswith("around") else [part])
        if part != "all other hours"
        else ~np.isin(Z.day_part, ("around sunset", "around sunrise"))
    )
    T = (
        every_day(Z)
        .merge(
            Z[q].groupby(["area", "d"], observed=True).size().rename("n").reset_index(),
            on=["area", "d"],
            how="left",
        )
        .fillna({"n": 0})
    )
    return poisson_model(T, "n", ["season", "time", "weekdays"], clusters=("time", "year"))


def equal_days():
    X = load(list(EQUAL_DAYS))
    X["day_part"] = whole_day(X.after_sunset, X.after_sunrise)
    names, out = (
        ("around sunset and around sunrise", "all other hours", "midday and afternoon", "whole day"),
        {},
    )
    done = run(X, {(p, c): (_by_equal_days, c, p) for p in names for c in EQUAL_DAYS}, 8)
    for p in names:
        out[p] = {c: done[(p, c)] for c in EQUAL_DAYS} | {
            "together": together([done[(p, c)] for c in EQUAL_DAYS])
        }
        print(f"{p}: " + "; ".join(f"{c} {say(v)}" for c, v in out[p].items()), flush=True)
    write("equal_days", out)


def one_number(X, country, win):
    if country in EQUAL_DAYS:
        Z = X[X.country == country]
        T = (
            every_day(Z)
            .merge(
                Z[Z.window == win].groupby(["area", "d"], observed=True).size().rename("n").reset_index(),
                on=["area", "d"],
                how="left",
            )
            .fillna({"n": 0})
        )
        return poisson_model(T, "n", ["season", "time", "weekdays"], clusters=("time", "year"))
    T = cells(X, country, "month" if country in ("Russia", "Kazakhstan") else "week", ["evening", "morning"])
    return poisson_model(T, win, ["season", "time"])


def numbers():
    done, out = run(load(), {(w, c): (one_number, c, w) for w in HOURS for c in COUNTRIES}), {}
    for w in HOURS:
        r = {c: done[(w, c)] for c in COUNTRIES if done[(w, c)]["se"] < 1.5}
        out[w] = r | {"together": together(list(r.values()))}
        print(
            f"numbers, {HOURS[w]}: {say(out[w]['together'])} | "
            + "; ".join(f"{c} {say(v)}" for c, v in r.items()),
            flush=True,
        )
    write("numbers", out)


SEASONAL = ["United States", "Mexico", "Brazil", "Australia"]  # countries whose laws changed by season
# name: waves of the year, powers of time (0 = a curve of its own for every year), with 2020 and 2021
DRIFT = {
    "none": (0, 1, True),
    "one wave": (1, 1, True),
    "two waves": (2, 1, True),
    "three waves": (3, 1, True),
    "two waves, curved in time": (2, 2, True),
    "three waves, curved in time": (3, 2, True),
    "own curve every year, one wave": (1, 0, True),
    "own curve every year, two waves": (2, 0, True),
    "two waves, without 2020 and 2021": (2, 1, False),
}
SHIFTS = list(range(6, 47, 2))


def weekly(X, least=5):
    """Fatal crashes a week in areas with five or more a week (elsewhere weeks without any crash would be
    missing)"""
    P = []
    for c in SEASONAL:
        Z = X[X.country == c]
        size = Z.groupby("area").agg(n=("m", "size"), years=("year", "nunique"))
        Z = Z[Z.area.isin(size.index[size.n >= least * 52 * size.years])]
        T = Z.groupby(["area", "year", "week"]).agg(all=("m", "size"), ahead=("ahead", "first")).reset_index()
        P.append(
            T.assign(
                country=c, season=T.area + "_" + T.week.astype(str), time=T.area + "_" + T.year.astype(str)
            )
        )
    return pd.concat(P, ignore_index=True)


def one_count(T, country, drift, shift):
    waves, power, pandemic = DRIFT[drift]
    T = T[T.country == country]
    T = T if pandemic else T[~T.year.isin([2020, 2021])]
    linear, phase = [], 2 * np.pi * T.week / 52
    new = {}
    for i in range(1, waves + 1):
        for name, f in (("cos", np.cos), ("sin", np.sin)):
            if power == 0:
                for y in sorted(T.year.unique())[1:]:
                    new[f"{name}{i}_{y}"] = np.where(T.year == y, f(i * phase), 0.0)
            else:
                for p in range(1, power + 1):
                    new[f"{name}{i}_{p}"] = ((T.year - T.year.mean()) / 10.0) ** p * f(i * phase)
    linear = list(new)
    T = pd.concat([T, pd.DataFrame(new, index=T.index)], axis=1)
    if shift:  # a made-up law
        fake = (
            T[["area", "year", "week", "ahead"]]
            .assign(week=lambda q: (q.week + shift) % 52)
            .rename(columns={"ahead": "fake"})
        )
        T = T.merge(fake, on=["area", "year", "week"])
        T["true"], T["ahead"] = T.ahead, T.fake
        linear.append("true")
    return poisson_model(T, "all", ["season", "time"], linear)


def midday():
    X = load(SEASONAL)
    totals(X[whole_day(X.after_sunset, X.after_sunrise) == "midday and afternoon"], "totals_midday")


def totals(X=None, name="totals"):
    T = weekly(load() if X is None else X, 5 if X is None else 1)
    done, out = (
        run(T, {(d, c, s): (one_count, c, d, s) for d in DRIFT for c in SEASONAL for s in [0, *SHIFTS]}, 12),
        {},
    )
    for d in DRIFT:
        r = {}
        for c in SEASONAL:
            fake = np.array([done[(d, c, s)]["log"] for s in SHIFTS])
            r[c] = done[(d, c, 0)] | dict(
                made_up_scatter=float(np.sqrt((fake**2).mean())), se_model=done[(d, c, 0)]["se"]
            )
            r[c]["se"] = max(r[c]["se"], r[c]["made_up_scatter"])
        out[d] = r | {"together": together(list(r.values()))}
        print(
            f"all fatal crashes, drift of the seasons: {d}: {say(out[d]['together'])} | "
            + "; ".join(f"{c} {say(v)} [made-up {percent(v['made_up_scatter']):.1f}]" for c, v in r.items()),
            flush=True,
        )
    out["mean of the nine"] = {c: average([out[d][c] for d in DRIFT]) for c in [*SEASONAL, "together"]}
    print(
        name + ", mean of the nine:", "; ".join(f"{c} {say(v)}" for c, v in out["mean of the nine"].items())
    )
    write(name, out)


if __name__ == "__main__":
    for mode in sys.argv[1:] or ["parts", "numbers", "totals", "midday", "equal_days"]:
        globals()[mode]()
