"""Clock test week by week: Tue-Thu profile of a week against the week before; a jump of 45 minutes or more
marks a counter whose clock was moved at the wrong time"""

import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
# working folder with the downloaded originals
SOURCES = os.environ.get("CLOCK_LAWS_SOURCES", "data/raw/sources")

sys.path.insert(0, HERE)
import glob

from clock_shift import *

A = np.arange(24)


def shiftmat(l):
    x = (A - l) % 24
    i = np.floor(x).astype(int)
    w = x - i
    M = np.zeros((24, 24))
    M[A, i % 24] += 1 - w
    M[A, (i + 1) % 24] += w
    return M


MS = np.stack([shiftmat(l) for l in L])
out = []
for f in sorted(glob.glob(W + "chunk_*.parquet")):
    d = pd.read_parquet(f, columns=["country", "station", "date", "hour", "vehicles", "counted"])
    d = d[d.counted]
    u = pd.Series(d.date.unique())
    D = pd.to_datetime(u)
    y = D.dt.year
    sp = np.where(D.dt.month < 6, "spring", "autumn")
    k = (D - pd.to_datetime([switch(a, b) for a, b in zip(y, sp)])).dt.days
    K = pd.DataFrame(
        dict(date=u, year=y, span=sp, week=k // 7, use=D.dt.dayofweek.isin([1, 2, 3]) & ~u.isin(HOL))
    )
    d = d.merge(K[K.use], on="date")
    c = d.groupby(["country", "station", "year", "span", "week", "hour"]).vehicles.agg(["sum", "size"])
    c = (
        c["sum"]
        .unstack("hour")
        .reindex(columns=range(24))[(c["size"].unstack("hour").reindex(columns=range(24)).min(axis=1) >= 2)]
        .dropna()
    )
    c = c[c.sum(axis=1) >= 2000]
    P = c.div(c.sum(axis=1), axis=0).reset_index()
    P.columns = [c if isinstance(c, str) else f"h{c}" for c in P.columns]
    a = P.merge(
        P.assign(week=P.week + 1), on=["country", "station", "year", "span", "week"], suffixes=("", "_p")
    )
    X = a[[f"h{h}" for h in range(24)]].values.astype(float)
    Y = a[[f"h{h}_p" for h in range(24)]].values.astype(float)
    E = np.stack([((X - Y @ M.T) ** 2).sum(1) for M in MS])
    a["jump"] = np.round(L[E.argmin(0)] * 60).astype(int)
    a["gain"] = 1 - E.min(0) / E[18]
    out.append(a[["country", "station", "year", "span", "week", "jump", "gain"]])
o = pd.concat(out)
o.to_csv(W + "weeks.csv", index=False)
b = o[(o.jump.abs() >= 45) & (o.gain > 0.6)]
b.to_csv(B + "check_clock_jumps_checked.csv", index=False)
print(len(o), o.groupby("country").jump.describe(percentiles=[0.001, 0.01, 0.99, 0.999]).to_string())
print("jumps", b.groupby(["country", "year", "span", "week"]).size().to_string())
print(b.sort_values(["station", "year", "span", "week"]).to_string())
