"""Writes slovenia_crashes_checked.csv (hour of 2025-2026 emptied, source value kept) and
poland_district_centres.csv (derived: median police GPS per district, 2014-2024)."""

import json
import os

import numpy as np
import pandas as pd

# working folder with the downloaded originals
SOURCES = os.environ.get("CLOCK_LAWS_SOURCES", "data/raw/sources")

B = SOURCES + "/czechia_estonia_lithuania_poland_slovakia_slovenia/"
P = pd.read_csv(B + "poland_crashes.csv", dtype={"crash_id": str}, low_memory=False)
q = P.set_index("crash_id")
P["district_name"] = (
    P.district.str.replace(r"^POWIAT\s+(M\s*\.\s*(ST\.)?\s*)?", "", regex=True)
    .str.replace(r"[\s-]+", " ", regex=True)
    .str.strip()
)
for l in open(B + "raw/check/pobr/sample.jsonl"):
    r = json.loads(l)
    s = q.loc[r["id"]]
    if pd.notna(s.lat) and (abs(s.lat - r["lat"]) > 0.02 or abs(s.lon - r["lon"]) > 0.03):
        print(
            "position differs",
            r["id"],
            s.date,
            s.district,
            s.coord_kind,
            (s.lat, s.lon),
            "POBR",
            (round(r["lat"], 4), round(r["lon"], 4)),
        )
G = P[(P.coord_kind == "police GPS") & (P.date >= "2014")]
k = ["region", "district_name"]
c = G.groupby(k)[["lat", "lon"]].median()
c["n"] = G.groupby(k).size()
j = G.join(c.rename(columns={"lat": "a", "lon": "o"}).drop(columns="n"), on=k)
d = np.hypot((j.lat - j.a) * 111.2, (j.lon - j.o) * 111.2 * np.cos(np.radians(52)))
j["d"] = d
j["dl"] = (j.lon - j.o).abs() * 4
c["km_90pct"] = j.groupby(k).d.quantile(0.9).round(1)
print(
    "districts",
    len(c),
    "smallest n",
    c.n.min(),
    "distance of crash to district centre km: 90%% %.0f, 99%% %.0f; >60 km %d of %d; error of solar time, minutes: 90%% %.1f, 99%% %.1f"
    % (d.quantile(0.9), d.quantile(0.99), (d > 60).sum(), len(d), j.dl.quantile(0.9), j.dl.quantile(0.99)),
)
O = P[P.date < "2013"]
m = ~pd.MultiIndex.from_frame(O[k]).isin(c.index)
print(
    "rows 2007-2012 in a district without centre",
    m.sum(),
    O[m].district_name.value_counts().head(8).to_dict(),
    "fatal",
    (O[m].killed > 0).sum(),
)
c.round({"lat": 4, "lon": 4}).reset_index().to_csv(B + "poland_district_centres.csv", index=False)
S = pd.read_csv(B + "slovenia_crashes.csv", dtype={"crash_id": str}, low_memory=False)
y = S.date.str[:4].astype(int)
h = y >= 2025
import io


def rd(f):
    b = open(f, "rb").read()
    try:
        t = b.decode("utf-8-sig")
    except UnicodeDecodeError:
        t = b.decode("cp1250")
    return pd.read_csv(io.StringIO(t), sep=";", dtype=str)


raw = pd.concat(
    [
        rd(B + f"raw/si/gh/pn{a}.csv")
        .rename(columns=str.strip)
        .drop_duplicates("ZaporednaStevilkaPN")
        .assign(crash_id=lambda d: f"{a}/" + d.ZaporednaStevilkaPN)[["crash_id", "UraPN"]]
        for a in (2025, 2026)
    ]
)
S = S.merge(raw, on="crash_id", how="left")
u = pd.to_numeric(S.UraPN)
print(
    "SI 2025-26 rows",
    h.sum(),
    "code found",
    u[h].notna().sum(),
    "code equals delivered hour",
    (u[h] == S.hour[h]).sum(),
    "code 24:",
    (u == 24).sum(),
)
S["hour_rounded_code"] = u
S.loc[h, "hour"] = np.nan
for x in ("hour", "minute_of_day", "killed", "badly_hurt", "on_foot", "hour_rounded_code"):
    S[x] = S[x].astype("Int64")
S.drop(columns="UraPN").to_csv(B + "slovenia_crashes_checked.csv", index=False)
print(
    "SI rows", len(S), "killed", S.killed.sum(), "fatal without hour", ((S.killed > 0) & S.hour.isna()).sum()
)
A = pd.read_csv(B + "czechia_crashes.csv", dtype=str, low_memory=False)
C = pd.read_csv(B + "czechia_crashes_checked.csv", dtype=str, low_memory=False)
print(
    "CZ other cells unchanged:",
    all((A[x].fillna("") == C[x].fillna("")).all() for x in A.columns if x not in ("lat", "lon")),
)
A = pd.read_csv(B + "slovenia_crashes.csv", dtype=str, low_memory=False)
C = pd.read_csv(B + "slovenia_crashes_checked.csv", dtype=str, low_memory=False)
print(
    "SI other cells unchanged:",
    all((A[x].fillna("") == C[x].fillna("")).all() for x in A.columns if x != "hour"),
)
