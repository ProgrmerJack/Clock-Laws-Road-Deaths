"""The common table and small helpers used by the analysis steps."""

import json
import multiprocessing as mp
from concurrent.futures import ProcessPoolExecutor

import numpy as np
import pandas as pd

from estimate import odds_model, say, together
from paths import DERIVED, RESULTS

# No change of the law in the years on record: equal days of the year are compared. The smaller countries,
# which switch together, form one unit with terms for every country
CONTINENT = "Continental Europe and Israel"
EQUAL_DAYS = {
    "Great Britain": ["great_britain"],
    CONTINENT: [
        "france",
        "poland",
        "belgium",
        "czechia",
        "portugal",
        "slovenia",
        "israel",
        "catalonia",
        "rome",
        "slovakia",
        "lithuania",
        "estonia",
        "madrid",
    ],
}
COUNTRIES = ["United States", "Mexico", "Brazil", "Uruguay", "Australia", "Russia", "Kazakhstan", *EQUAL_DAYS]
HOURS = {"evening": "evening hour, light against dark", "morning": "morning hour, dark against light"}
RUSSIA_2016 = [
    "astrakhanskaia-oblast",
    "ulianovskaia-oblast",
    "altaiskii-krai",
    "respublika-altai",
    "zabaikalskii-krai",
    "sakhalinskaia-oblast",
    "magadanskaia-oblast",
    "tomskaia-oblast",
    "novosibirskaia-oblast",
    "saratovskaia-oblast",
]  # one hour ahead for good since 2016
RUSSIA_MOVED = [*RUSSIA_2016, "volgogradskaia-oblast"]
KAZAKHSTAN_WEST = ["KZ 1915", "KZ 1923", "KZ 1927", "KZ 1947"]  # never moved in these years


def load(countries=None, switch_weeks=False):
    """The table without the weeks in which the clock was switched (countries without a change of the law:
    without the day)"""
    X = pd.read_parquet(
        DERIVED / "fatal_crashes.parquet", filters=[("country", "in", countries)] if countries else None
    )
    return X if switch_weeks else X[~X.mixed]


def all_severities(country):
    """All crashes with a casualty of a unit of EQUAL_DAYS, counted by day, part of the day and severity"""
    return pd.read_parquet(
        DERIVED / f"{'great_britain' if country == 'Great Britain' else 'continent'}_days.parquet"
    )


def write(name, content):
    json.dump(content, open(RESULTS / f"{name}.json", "w"), indent=1)


def enough(X, win, least=8, column="window"):
    """At least `least` crashes in the window with the clock ahead and as many with it not ahead"""
    return min(((X[column] == win) & (X.ahead == a)).sum() for a in (0, 1)) >= least


_shared = {}


def _job(a):
    key, function, args = a
    return key, function(_shared["X"], *args)


def run(X, jobs, workers=8):
    """jobs: key -> (function, arguments after the table); the table is shared by the processes"""
    _shared["X"] = X
    with ProcessPoolExecutor(workers, mp_context=mp.get_context("fork")) as pool:
        return dict(pool.map(_job, [(k, f, a) for k, (f, *a) in jobs.items()], chunksize=1))


def country_estimate(X, country, win, mask=None, **options):
    """One estimate; None where there are too few crashes"""
    q = (X.country == country).values
    Z = X[q if mask is None else q & mask]
    if not enough(Z, win, column=options.get("column", "window")):
        return None
    r = odds_model(Z, win, **options)
    return r if r["se"] < 1.5 else None


def by_country(X, parts, workers=8):
    """parts: name -> (window, mask or None[, options]). Estimates of the countries and all together"""
    jobs = {
        (name, c): (
            country_estimate,
            c,
            p[0],
            p[1],
        )
        if len(p) < 3
        else (_with_options, c, p[0], p[1], p[2])
        for name, p in parts.items()
        for c in COUNTRIES
    }
    done = run(X, jobs, workers)
    out = {}
    for name, p in parts.items():
        r = {c: done[(name, c)] for c in COUNTRIES if done[(name, c)] is not None}
        if r:
            out[name] = r | {"together": together(list(r.values()))}
            print(
                f"{name} | {HOURS.get(p[0], p[0])}: {say(out[name]['together'])} | "
                + "; ".join(f"{c} {say(v)}" for c, v in r.items()),
                flush=True,
            )
    return out


def _with_options(X, country, win, mask, options):
    return country_estimate(X, country, win, mask, **options)


def south(X):
    return X.country.isin(["Brazil", "Uruguay", "Australia"]).values


def months(X, north_months, south_months):
    return np.where(south(X), X.month.isin(south_months), X.month.isin(north_months))
