"""Norway and England: all originals on disk -> checked table (work/noen.parquet)"""

import json
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))

sys.path.insert(0, HERE)
from clock_shift import *

n = pd.read_parquet(W + "no.parquet")
n = n[
    ~(n.vol.isna() & n.duplicated(["station", "utc"], keep=False))
]  # two points give an empty twin beside the count
assert not n.duplicated(["station", "utc"]).any()
n = n[n.date.str[:4].astype(int) >= 2016]
n["g"] = n.vol.notna() & (n["cov"] >= 95)
o = (
    n.groupby(["station", "date", "hour"], sort=False)
    .agg(vehicles=("vol", "sum"), c=("vol", "count"), k=("vol", "size"), counted=("g", "all"))
    .reset_index()
)
o.loc[o.c < o.k, "vehicles"] = np.nan
o["note"] = np.where(o.k == 2, "hour lived twice, both added", "")
o["country"] = "Norway"
e = pd.read_parquet(W + "en.parquet")
J = json.load(open(B + "raw/meta/en_pairs.json"))
ids = set(e.id)
P = {}
for p in J:
    if p["a"]["id"] in ids and p["b"]["id"] in ids:
        P[p["a"]["id"]] = P[p["b"]["id"]] = p["a"]["id"] + "+" + p["b"]["id"]
assert ids == set(P)
e["station"] = e.id.map(P)
e["hour"] = e.ending.str[:2].astype(int)
e["std"] = e.ending.str[3:].isin(["14:00", "29:00", "44:00", "59:00"])
q = (
    e.groupby(["station", "date", "hour"], sort=False)
    .agg(
        vehicles=("volume", "sum"),
        c=("volume", "count"),
        k=("volume", "size"),
        std=("std", "all"),
        sites=("id", "nunique"),
    )
    .reset_index()
)
two = q.k == 16
D = pd.to_datetime(q.date)
assert set(q.date[two]) == {"2017-10-29", "2018-10-28", "2019-10-27"} and (q.hour[two] == 1).all()
q["counted"] = (q.sites == 2) & (q.c == np.where(two, 16, 8)) & (q.k == np.where(two, 16, 8)) & q["std"]
q.loc[q.c == 0, "vehicles"] = np.nan
q["note"] = np.where(two, "hour lived twice, both added", "")
q["country"] = "England"
C = ["country", "station", "date", "hour", "vehicles", "counted", "note"]
d = pd.concat([o[C], q[C]], ignore_index=True)
d.to_parquet(W + "noen.parquet")
print(d.groupby("country").agg(rows=("hour", "size"), st=("station", "nunique"), counted=("counted", "mean")))
r = test(d)
r.to_csv(W + "clock_noen.csv", index=False)
print(r.groupby(["country", "span"]).lag.describe().round(1).to_string())
b = r[(r.lag.abs() > 20) | (r.own_after.abs() > 25) | (r.own_before.abs() > 25)]
print(len(b))
print(b.to_string())
