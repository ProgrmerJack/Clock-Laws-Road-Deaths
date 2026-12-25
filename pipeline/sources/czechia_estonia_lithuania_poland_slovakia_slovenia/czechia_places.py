"""czechia_crashes.csv with the positions from the public CDV map (2007-2015, 2026, gaps). Writes
czechia_crashes_checked.csv; no other cell is changed."""

import glob
import json
import os

import numpy as np
import pandas as pd

# working folder with the downloaded originals
SOURCES = os.environ.get("CLOCK_LAWS_SOURCES", "data/raw/sources")

B = SOURCES + "/czechia_estonia_lithuania_poland_slovakia_slovenia/"
D = pd.read_csv(B + "czechia_crashes.csv", dtype={"crash_id": str}, low_memory=False)
G = {}
for f in glob.glob(B + "raw/check/cdvmap/*.json"):
    j = json.load(open(f))
    assert j["count"] == len(j["data"]), f
    for r in j["data"]:
        G[str(r["p1"])] = (float(r["lat"] or "nan"), float(r["lng"] or "nan"))
m = pd.DataFrame.from_dict(G, orient="index", columns=["mlat", "mlon"])
D = D.join(m, on="crash_id")
y = D.date.str[:4].astype(int)
ok = D.mlat.between(48.5, 51.1) & D.mlon.between(12.0, 18.9)
print(
    "map points", len(m), "in file", D.mlat.notna().sum(), "outside the country", (D.mlat.notna() & ~ok).sum()
)
a = D.lat.notna() & ok
k = np.hypot((D.lat - D.mlat) * 111.2, (D.lon - D.mlon) * 111.2 * np.cos(np.radians(49.8)))[a]
print(
    "both sources",
    a.sum(),
    "km median",
    round(k.median(), 3),
    "99%",
    round(k.quantile(0.99), 3),
    ">1 km",
    (k > 1).sum(),
    ">10 km",
    (k > 10).sum(),
)
D["coord_source"] = np.where(D.lat.notna(), "police file", "")
f = D.lat.isna() & ok
D.loc[f, "lat"] = D.mlat[f]
D.loc[f, "lon"] = D.mlon[f]
D.loc[f, "coord_source"] = "CDV map (handlers/loadMap.php)"
# region against position: distance to the median position of the region
reg = D[D.coord_source == "police file"].groupby("region")[["lat", "lon"]].median()
q = D.join(reg.rename(columns=lambda c: "r" + c), on="region")
d = np.hypot((q.lat - q.rlat) * 111.2, (q.lon - q.rlon) * 71.8)
print(
    "filled",
    f.sum(),
    "farther than 130 km from the middle of the own region:",
    (d > 130)[f].sum(),
    "(filled)",
    (d > 130)[~f].sum(),
    "(police file)",
)
for c in ("hour", "minute_of_day", "killed", "badly_hurt", "on_foot"):
    D[c] = D[c].astype("Int64")
t = pd.DataFrame(
    {
        "fatal": (D.killed > 0).groupby(y).sum(),
        "fatal without position": ((D.killed > 0) & D.lat.isna()).groupby(y).sum(),
        "rows": D.groupby(y).size(),
        "rows without position": D.lat.isna().groupby(y).sum(),
    }
)
print(t.to_string())
print(
    "same point used by several fatal crashes, per year",
    (D[D.killed > 0].duplicated(["lat", "lon"], keep=False) & D[D.killed > 0].lat.notna())
    .groupby(y)
    .sum()
    .to_dict(),
)
D.drop(columns=["mlat", "mlon"]).to_csv(B + "czechia_crashes_checked.csv", index=False)
