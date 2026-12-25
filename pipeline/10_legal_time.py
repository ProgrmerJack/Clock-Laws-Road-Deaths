"""Do the recorded times follow the legal clock? (Supplementary Note 1)      -> results/legal_time.json

1. When the clock goes forward one hour of the night does not exist: is it empty in the records?
2. Russia: the light noted by the police by minutes from sunset, before and since the change of 2016.
3. Kazakhstan: the hour with the largest share of crashes on weekdays, before and since March 2024.
4. Mexico: share of road deaths at the scene without a stated road user, by year."""

import datetime as dt
import sys
import zoneinfo
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from paths import DERIVED
import clocks
from crashes import CONTINENT, EQUAL_DAYS, KAZAKHSTAN_WEST, RUSSIA_2016, write
from light import sun


def skipped_hour(zone, day):
    """Clock time (hour) that does not exist on a day on which the clock goes forward; None if there is none"""
    z = zoneinfo.ZoneInfo(zone)
    for h in range(24):
        t = dt.datetime(day.year, day.month, day.day, h, 30, tzinfo=z)
        if t.astimezone(dt.timezone.utc).astimezone(z).hour != h:
            return h
    return None


def empty_hour(X):
    X = X[X.m.notna() & (X.m > 0) & X.d.notna()]
    X = X.assign(d=X.d.dt.normalize())
    inside, around = 0, [0, 0, 0, 0]
    for z in X.tz.dropna().unique():
        Q = X[X.tz == z]
        o = clocks.offsets(z, Q.d.min() - pd.Timedelta(days=1), Q.d.max())
        for day in o.index[1:][np.diff(o.values) == 60]:
            h = skipped_hour(z, day)
            if h is None:
                continue
            n = lambda d: int(((Q.d == d) & (Q.m >= 60 * h) & (Q.m < 60 * h + 60)).sum())
            inside += n(day)
            around = [a + n(day + pd.Timedelta(days=k)) for a, k in zip(around, (-14, -7, 7, 14))]
    return dict(in_the_hour=inside, two_and_one_week_before_and_after=around)


if __name__ == "__main__":
    out = {}
    tables = {
        "United States": "united_states",
        "Mexico, road deaths": "mexico",
        "Mexico, crashes in cities": "mexico_cities",
        "Brazil, road deaths": "brazil",
        "Uruguay": "uruguay",
        "Australia": "australia",
        "Great Britain, all crashes": "great_britain",
        "Russia, all crashes": "russia",
    }
    tables |= {f"{name[0].upper()}{name[1:]}, all crashes": name for name in EQUAL_DAYS[CONTINENT]}
    for name, table in tables.items():
        X = pd.read_parquet(DERIVED / f"{table}.parquet", columns=["tz", "d", "m"])
        out[name] = empty_hour(X)
        print(name, out[name], flush=True)

    X = pd.read_parquet(DERIVED / "russia.parquet")
    X = X[X.area.isin(RUSSIA_2016)]
    offsets = {z: clocks.offsets(z, "2015-01-01", "2026-02-01") for z in X.tz.unique()}
    lower = X.tz.map({z: o.min() for z, o in offsets.items()}).values.astype(float)
    ahead = np.zeros(len(X))
    for z, o in offsets.items():
        q = (X.tz == z).values
        ahead[q] = (X.d[q].map(o).values - o.min()) / 60
    _, sets = sun(X.lat.values, X.lon.values, lower, X.d.dt.dayofyear.values)
    e = X.m.values - sets
    for k, name in ((0, "before the change"), (1, "since the change")):
        share = [
            (b + 10, float(X.daylight.values[(ahead == k) & (e >= b) & (e < b + 20)].mean()))
            for b in range(-80, 140, 20)
        ]
        half = next(
            x0 + (y0 - 0.5) / (y0 - y1) * (x1 - x0)
            for (x0, y0), (x1, y1) in zip(share, share[1:])
            if y0 >= 0.5 > y1
        )
        out[f"Russia, {name}"] = dict(half_noted_as_daylight_minutes_after_sunset=half, share=share)
        print(
            f"Russia, {name}: half of the crashes noted as daylight {half:+.0f} minutes from sunset by the lower clock"
        )

    K = pd.read_parquet(DERIVED / "kazakhstan_all.parquet")
    K = K[(K.m > 0) & (K.d.dt.weekday < 5)]
    for moved, name in ((True, "moved in 2024"), (False, "not moved in 2024")):
        for span, a, b in (
            ("2019 to 2023", "2019-01-01", "2024-01-01"),
            ("June 2024 on", "2024-06-01", "2027-01-01"),
        ):
            Q = K[(~K.area.isin([*KAZAKHSTAN_WEST, "KZ 1943"]) == moved) & (K.d >= a) & (K.d < b)]
            h = np.bincount((Q.m // 60).astype(int), minlength=24) / len(Q)
            out[f"Kazakhstan, {name}, {span}"] = dict(
                crashes=len(Q), hour_with_most=int(h.argmax()), share=float(h.max())
            )
            print(
                f"Kazakhstan, {name}, {span}: {len(Q):,} crashes on weekdays, most at {h.argmax()} h ({100 * h.max():.1f} %)"
            )

    M = pd.read_parquet(DERIVED / "mexico.parquet")
    M = M[
        M.scene
        & (M.d >= "2004-01-01")
        & M.tz.isin(
            ["America/" + z for z in ("Mexico_City", "Monterrey", "Merida", "Mazatlan", "Bahia_Banderas")]
        )
    ]
    out["Mexico, road user not stated"] = {
        int(y): float(v) for y, v in (M.cause.str[:2] == "V8").groupby(M.d.dt.year).mean().items()
    }
    print(
        "Mexico, road user not stated:",
        {y: round(100 * v) for y, v in out["Mexico, road user not stated"].items()},
    )
    write("legal_time", out)
