"""Reads every downloaded file of the three services into one table a country. usage: read_originals.py
no|en|de"""

import glob
import gzip
import json
import os
import re
import sys
import zipfile

import pandas as pd

# working folder with the downloaded originals
SOURCES = os.environ.get("CLOCK_LAWS_SOURCES", "data/raw/sources")

B = SOURCES + "/traffic_europe/"
W = B + "work/"
os.makedirs(W, exist_ok=True)
what = sys.argv[1]
if what == "no":
    rec = []
    for f in sorted(glob.glob(B + "raw/no/*.json.gz")):
        p, y = os.path.basename(f)[:-8].rsplit("_", 1)
        d = json.load(gzip.open(f))
        if d.get("errors"):
            print("ERR", f)
        v = d["data"]["trafficData"]["volume"]
        for w in v.values():
            for e in w["edges"]:
                n = e["node"]
                tt = n["total"]
                rec.append(
                    (
                        p,
                        n["from"],
                        (tt["volumeNumbers"] or {}).get("volume"),
                        (tt["coverage"] or {}).get("percentage"),
                    )
                )
    d = pd.DataFrame(rec, columns=["station", "iso", "vol", "cov"])
    d["utc"] = pd.to_datetime(d.iso, utc=True)
    d["loc"] = d.utc.dt.tz_convert("Europe/Oslo")
    # the written clock must equal the zoneinfo clock
    w = d.iso.str[:19]
    z = d["loc"].dt.strftime("%Y-%m-%dT%H:%M:%S")
    print(
        "rows",
        len(d),
        "written clock differs from zoneinfo",
        (w != z).sum(),
        "duplicates",
        d.duplicated(["station", "utc"]).sum(),
    )
    d["date"] = d.iso.str[:10]
    d["hour"] = d.iso.str[11:13].astype(int)
    d["off"] = d.iso.str[-6:]
    d.drop(columns=["loc"]).to_parquet(W + "no.parquet")
if what == "en":
    fr = []
    for f in sorted(glob.glob(B + "raw/en/*.csv.gz")):
        i = os.path.basename(f).split("_")[0]
        x = pd.read_csv(f, dtype=str)
        x["id"] = i
        x["file"] = os.path.basename(f)
        fr.append(x)
    d = pd.concat(fr, ignore_index=True)
    d["volume"] = pd.to_numeric(d.volume)
    print(len(d), d.id.nunique(), d.ending.value_counts().describe())
    print(d.ending.unique()[:8])
    d.to_parquet(W + "en.parquet")
if what == "de":
    fr = []
    for f in sorted(glob.glob(B + "raw/de/*.zip")):
        z = zipfile.ZipFile(f)
        x = z.read(z.namelist()[0]).decode("latin-1").splitlines()
        h = [c.strip() for c in x[0].split(";")]
        ix = {c: k for k, c in enumerate(h)}
        s, y = re.search(r"zst(\d+)_(\d+)", f).groups()
        for l in x[1:]:
            c = [q.strip() for q in l.split(";")]
            if len(c) < 13:
                continue
            assert c[ix["Zst"]] == s and c[ix["Datum"]][:2] == y[2:]
            fr.append(
                (
                    s,
                    c[ix["Land"]],
                    c[ix["Strklas"]] + c[ix["Strnum"]],
                    "20" + c[ix["Datum"]],
                    c[ix["Wotag"]],
                    c[ix["Fahrtzw"]],
                    int(c[ix["Stunde"]]),
                    int(c[ix["KFZ_R1"]]),
                    c[ix["K_KFZ_R1"]],
                    int(c[ix["KFZ_R2"]]),
                    c[ix["K_KFZ_R2"]],
                )
            )
    d = pd.DataFrame(fr, columns="station land road ymd wotag typ stunde r1 k1 r2 k2".split())
    print(len(d), d.groupby("station").size().to_dict())
    print(pd.crosstab(d.k1, d.k2))
    d.to_parquet(W + "de.parquet")
