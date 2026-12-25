"""One whole-country BASt file -> spans only, KFZ of both directions; prints checks; file name = argument"""

import os
import sys
import zipfile

import pandas as pd

# working folder with the downloaded originals
SOURCES = os.environ.get("CLOCK_LAWS_SOURCES", "data/raw/sources")

B = SOURCES + "/traffic_europe/"
W = B + "work/"
f = sys.argv[1]
z = zipfile.ZipFile(B + f"raw/de_all/{f}.zip")
nm = z.namelist()[0]
print(f, z.namelist(), flush=True)
use = [
    "Zst",
    "Land",
    "Strklas",
    "Strnum",
    "Datum",
    "Fahrtzw",
    "Stunde",
    "KFZ_R1",
    "K_KFZ_R1",
    "KFZ_R2",
    "K_KFZ_R2",
]
out = []
year = []
with z.open(nm) as h:
    head = [c.strip() for c in h.readline().decode("latin-1").split(";")]
print(head[:14])
cols = [head.index(c) for c in use]
for c in pd.read_csv(
    z.open(nm),
    sep=";",
    dtype=str,
    encoding="latin-1",
    header=0,
    names=head,
    usecols=use,
    chunksize=400000,
    index_col=False,
):
    for k in c:
        c[k] = c[k].str.strip()
    d = c.Datum.str.zfill(6)
    md = d.str[2:].astype(int)
    c["date"] = "20" + d.str[:2] + "-" + d.str[2:4] + "-" + d.str[4:]
    c["r1"] = pd.to_numeric(c.KFZ_R1, errors="coerce").astype("float32")
    c["r2"] = pd.to_numeric(c.KFZ_R2, errors="coerce").astype("float32")
    c["hour"] = (c.Stunde.astype(int) - 1).astype("int8")
    year.append(
        c.assign(m=c.K_KFZ_R1.isin(list("-uz")) & c.K_KFZ_R2.isin(list("-uz")), v=c.r1 + c.r2)
        .groupby("Zst")
        .agg(rows=("v", "size"), n=("v", "count"), s=("v", "sum"), m=("m", "sum"))
    )
    c = c[((md >= 215) & (md <= 430)) | ((md >= 1001) & (md <= 1220))]
    c["road"] = c.Strklas + c.Strnum
    out.append(
        c[["Zst", "Land", "road", "date", "Fahrtzw", "hour", "r1", "K_KFZ_R1", "r2", "K_KFZ_R2"]].rename(
            columns={"Zst": "station", "Land": "land", "Fahrtzw": "typ", "K_KFZ_R1": "k1", "K_KFZ_R2": "k2"}
        )
    )
d = pd.concat(out, ignore_index=True)
for k in ("station", "land", "road", "date", "typ", "k1", "k2"):
    d[k] = d[k].astype("category")
y = pd.concat(year).groupby(level=0).sum()
y.to_csv(W + f"deyear_{f}.csv")
d.to_parquet(W + f"debulk_{f}.parquet", compression="zstd")
print(
    "rows in spans",
    len(d),
    "stations",
    d.station.nunique(),
    "dates",
    d.date.nunique(),
    "dup",
    d.duplicated(["station", "date", "hour"]).sum(),
    "measured share",
    round(y.m.sum() / y["rows"].sum(), 3),
)
print(pd.crosstab(d.k1, d.k2).to_string())
