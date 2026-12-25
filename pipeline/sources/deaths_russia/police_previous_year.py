"""Previous year's killed by region from 'killed' and '% change on the same period of last year' (one
decimal). A value is kept only if exactly one whole number reproduces the printed percentage; otherwise lowest
and highest are stored."""

import os
from decimal import ROUND_HALF_UP, Decimal

import numpy as np
import pandas as pd

# working folder with the downloaded originals
SOURCES = os.environ.get("CLOCK_LAWS_SOURCES", "data/raw/sources")

B = SOURCES + "/deaths_russia/work/"


def r1(x):
    return float(Decimal(repr(x)).quantize(Decimal("0.1"), rounding=ROUND_HALF_UP))


def solve(k, p):
    if k is None or p is None or np.isnan(k) or np.isnan(p) or p <= -100:
        return []
    if k == 0:
        return []
    c = k / (1 + p / 100)
    lo = int(max(1, c * (1 - 0.02) - 3))
    hi = int(c * 1.02 + 4)
    # the exact rounding rule is unknown at ties: accept a distance of 0.05 plus a hair
    return [n for n in range(lo, hi) if abs(100 * (k - n) / n - p) <= 0.0500001]


if __name__ == "__main__":
    d = pd.read_csv(B + "police_region_cumulative.csv")
    d["killed"] = pd.to_numeric(d.killed, errors="coerce")
    d["killed_pct"] = pd.to_numeric(d.killed_pct, errors="coerce")
    d = d.sort_values("file").drop_duplicates(["region", "year", "to_month"], keep="last")
    out = []
    for r in d.itertuples():
        s = solve(r.killed, r.killed_pct)
        out.append(
            dict(
                region=r.region,
                year=r.year - 1,
                to_month=r.to_month,
                n=len(s),
                low=min(s) if s else np.nan,
                high=max(s) if s else np.nan,
                later=r.killed,
                pct=r.killed_pct,
                file=r.file,
            )
        )
    o = pd.DataFrame(out)
    o.to_csv(B + "police_previous_year.csv", index=False)
    print("unique share, regions:", (o[o.region != "RUSSIA"].n == 1).mean().round(3))
    # test: 2005..2013 whole years printed directly in the table of that year
    y = o[(o.to_month == 12)].merge(
        d[d.to_month == 12][["region", "year", "killed"]], on=["region", "year"], how="inner"
    )
    y = y[y.region != "RUSSIA"]
    y["hit"] = (y.killed >= y.low) & (y.killed <= y.high)
    print(
        y.groupby("year").agg(
            n=("hit", "size"),
            same=("hit", "mean"),
            printed=("killed", "sum"),
            low=("low", "sum"),
            high=("high", "sum"),
        )
    )
    J = (
        pd.read_csv(B + "js_national_cum.csv")
        .drop_duplicates(["year", "month"], keep="last")
        .set_index(["year", "month"])
        .killed
    )
    for (a, m), g in o[o.region != "RUSSIA"].groupby(["year", "to_month"]):
        g = g[~g.region.isin(["SPB+LEN"])]
        nat = o[(o.region == "RUSSIA") & (o.year == a) & (o.to_month == m)]
        print(
            a,
            m,
            "regions",
            len(g),
            "unique",
            (g.n == 1).sum(),
            "none",
            list(g[g.n == 0].region),
            "sum low",
            g.low.sum(),
            "high",
            g.high.sum(),
            "national from %",
            nat.low.values,
            nat.high.values,
            "later chart",
            J.get((a, m)),
        )
