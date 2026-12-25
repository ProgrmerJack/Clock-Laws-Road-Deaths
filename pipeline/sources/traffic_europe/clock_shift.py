"""Clock test per station and span and year: Tue-Thu profile, 21 days before against 21 days after; Easter
week, All Saints/Reformation, 1 May etc. left out."""

import datetime as dt
import os

import numpy as np
import pandas as pd

# working folder with the downloaded originals
SOURCES = os.environ.get("CLOCK_LAWS_SOURCES", "data/raw/sources")
B = SOURCES + "/traffic_europe/"
W = B + "work/"


def easter(y):
    a = y % 19
    b = y // 100
    c = y % 100
    d = (19 * a + b - b // 4 - (b - (b + 8) // 25 + 1) // 3 + 15) % 30
    e = (32 + 2 * (b % 4) + 2 * (c // 4) - d - c % 4) % 7
    m = (a + 11 * d + 22 * e) // 451
    q = d + e - 7 * m + 114
    return dt.date(y, q // 31, q % 31 + 1)


def switch(y, s):
    d = dt.date(y, 3 if s == "spring" else 10, 31)
    return d - dt.timedelta((d.weekday() + 1) % 7)


HOL = set()
for y in range(2009, 2021):
    HOL |= {(easter(y) + dt.timedelta(k)).isoformat() for k in range(-6, 2)} | {
        f"{y}-10-03",
        f"{y}-10-31",
        f"{y}-11-01",
    }
L = np.arange(-90, 91, 5) / 60


def lag(a, b):
    p = np.append(a, a[0]) / a.sum()
    q = b / b.sum()
    e = [np.sum((q - np.interp((np.arange(24) - l) % 24, np.arange(25), p)) ** 2) for l in L]
    return round(L[int(np.argmin(e))] * 60)


def test(
    d,
):  # country station date hour vehicles counted -> lag per station, year, span ; and lag of each half against the station's own median profile
    d = d[d.counted]
    u = pd.Series(sorted(d.date.unique()))
    D = pd.to_datetime(u)
    y = D.dt.year
    sp = np.where(D.dt.month < 6, "spring", "autumn")
    k = (D - pd.to_datetime([switch(a, b) for a, b in zip(y, sp)])).dt.days
    K = pd.DataFrame(
        dict(
            date=u, year=y, span=sp, k=k, use=(k.abs() <= 21) & D.dt.dayofweek.isin([1, 2, 3]) & ~u.isin(HOL)
        )
    )
    K = K[K.use]
    d = d.merge(K[["date", "year", "span", "k"]], on="date")
    d["after"] = d.k > 0
    c = (
        d.groupby(["country", "station", "year", "span", "after", "hour"], observed=True)
        .vehicles.agg(["mean", "size"])
        .reset_index()
    )
    n = c["size"] >= 2
    P = (
        c[n]
        .pivot(index=["country", "station", "year", "span", "after"], columns="hour", values="mean")
        .reindex(columns=range(24))
        .dropna()
    )
    P = P[P.sum(axis=1) >= 240]
    Q = P.div(P.sum(axis=1), axis=0)
    M = Q.groupby(level=[0, 1]).median()
    rows = []
    for key, g in P.groupby(level=[0, 1, 2, 3]):
        r = dict(zip(["country", "station", "year", "span"], key))
        m = M.loc[key[:2]].values
        for a, x in zip(g.index.get_level_values("after"), g.values):
            r["own_after" if a else "own_before"] = lag(m, x)
        if len(g) == 2:
            r["lag"] = lag(g.xs(False, level="after").values[0], g.xs(True, level="after").values[0])
            r["ratio"] = (
                g.xs(True, level="after").values[0].sum() / g.xs(False, level="after").values[0].sum()
            )
        rows.append(r)
    return pd.DataFrame(rows)
