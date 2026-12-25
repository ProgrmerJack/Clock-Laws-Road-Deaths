"""Czechia (yearly police files, from copies of the Internet Archive) and Estonia (Transport Administration):
one row a crash."""

import csv
import glob
import os
import re

import numpy as np
import pandas as pd
from pyproj import Transformer

# working folder with the downloaded originals
SOURCES = os.environ.get("CLOCK_LAWS_SOURCES", "data/raw/sources")

B = SOURCES + "/czechia_estonia_lithuania_poland_slovakia_slovenia/"


def num(s):
    try:
        return float(s.replace(",", "."))
    except ValueError:
        return np.nan


COL = [
    "date",
    "hour",
    "minute_of_day",
    "killed",
    "badly_hurt",
    "on_foot",
    "lat",
    "lon",
    "region",
    "source_url",
    "crash_id",
]


def cz_police():
    kraj = {
        "00": "Hlavní město Praha",
        "01": "Středočeský kraj",
        "02": "Jihočeský kraj",
        "03": "Plzeňský kraj",
        "04": "Ústecký kraj",
        "05": "Královéhradecký kraj",
        "06": "Jihomoravský kraj",
        "07": "Moravskoslezský kraj",
        "14": "Olomoucký kraj",
        "15": "Zlínský kraj",
        "16": "Kraj Vysočina",
        "17": "Pardubický kraj",
        "18": "Liberecký kraj",
        "19": "Karlovarský kraj",
    }
    W = "https://web.archive.org/web/"
    g = "/https://policie.gov.cz/soubor/"
    src = {
        2016: ("x2016", "20260210072721", g + "datagis2016-rar.aspx"),
        2017: ("x2017", "20260210074357", g + "datagis-rok-2017-rar.aspx"),
        2018: ("x2018", "20260210063150", g + "datagis-rok-2018-rar.aspx"),
        2019: ("x2019", "20260210061332", g + "datagis-rok-2019-rar.aspx"),
        2020: ("x2020p", "20260210061331", g + "data-gis11-2020-rar.aspx"),
        2021: ("x2021", "20260210062922", g + "data-web-2021-rar.aspx"),
        2022: ("x2022", "20260210062237", g + "data-gis-2022-rar.aspx"),
        2023: ("x2023", "20260210061102", g + "data-na-web-2023-rar.aspx"),
        2024: ("x2024", "20260210064658", g + "data-web-2024-rar.aspx"),
        2025: ("x2025", "20260210062424", g + "data-web-12-2025-rar.aspx"),
    }
    out = []
    chk = {}
    for y, (d, ts, u) in src.items():
        p = B + "raw/cz/" + d
        if not os.path.isdir(p):
            continue
        url = W + ts + u
        R = {}
        if y < 2023:
            foot = {
                r[0]
                for r in csv.reader(
                    open(p + "/CHODCI.csv", encoding="cp1250", errors="replace"), delimiter=";"
                )
            }
            for k in kraj:
                for r in csv.reader(open(f"{p}/{k}.csv", encoding="cp1250", errors="replace"), delimiter=";"):
                    if r[0] in R:
                        continue
                    f = num
                    R[r[0]] = (
                        r[0],
                        r[3],
                        r[5],
                        int(r[13] or 0),
                        int(r[14] or 0),
                        int(r[0] in foot or r[6] == "4"),
                        f(r[47]),
                        f(r[48]),
                        kraj[k],
                        r[6],
                    )
        else:

            def tab(n):
                t = open(
                    glob.glob(p + "/**/" + n, recursive=True)[0], encoding="cp1250", errors="replace"
                ).read()
                h = re.findall(r"<TH>(.*?)</TH>", t)
                return h, [re.findall(r"<TD>(.*?)</TD>", x) for x in re.findall(r"<TR><TD>.*?</TR>", t, re.S)]

            h, N = tab("Inehody.xls")
            i = {k: j for j, k in enumerate(h)}
            foot = {r[0] for r in tab("Ichodci.xls")[1]}
            G = {r[0]: (r[1], r[2]) for r in tab("IntGPS.xls")[1]}
            for r in N:
                a = r[i["p2a"]]
                a = f"{a[6:]}-{a[3:5]}-{a[:2]}"
                x, e = G.get(r[0], ("", ""))
                f = num
                R[r[0]] = (
                    r[0],
                    a,
                    r[i["p2b"]],
                    int(r[i["p13a"]]),
                    int(r[i["p13b"]]),
                    int(r[0] in foot or r[i["p6"]] == "4"),
                    f(x),
                    f(e),
                    kraj.get(r[i["p4a"]]),
                    r[i["p6"]],
                )
        D = pd.DataFrame(
            list(R.values()), columns="crash_id date t killed badly_hurt on_foot cx cy region p6".split()
        )
        D["source_url"] = url
        D["fy"] = y
        chk[y] = dict(
            crashes=len(D),
            killed=int(D.killed.sum()),
            severe=int(D.badly_hurt.sum()),
            years=D.date.str[:4].value_counts().to_dict(),
            maxdate=D.date.max(),
            t0000=int((D.t == "0000").sum()),
            t0001_0059=int(((D.t.str[:2] == "00") & (D.t != "0000")).sum()),
            h25=int((D.t.str[:2] == "25").sum()),
            fatal25=int(((D.t.str[:2] == "25") & (D.killed > 0)).sum()),
        )
        out.append(D)
    D = pd.concat(out)
    # S-JTSK: the larger absolute value is the southing whatever the column order
    a, b = D.cx.abs(), D.cy.abs()
    E = -np.minimum(a, b)
    N = -np.maximum(a, b)
    ok = (E < -400000) & (E > -950000) & (N < -900000) & (N > -1300000)
    lo, la = Transformer.from_crs(5514, 4326, always_xy=True).transform(
        E.where(ok).values, N.where(ok).values
    )
    D["lat"] = np.where(ok, la, np.nan)
    D["lon"] = np.where(ok, lo, np.nan)
    D["hour"] = pd.to_numeric(D.t.str[:2])
    m = pd.to_numeric(D.t.str[2:])
    D.loc[D.hour > 23, "hour"] = np.nan
    D["minute_of_day"] = np.where(D.hour.notna() & (m < 60), D.hour * 60 + m, np.nan)
    return D, chk


def ee():
    d = pd.read_csv(B + "raw/ee/lo_2011_2026_live.csv", sep=";", dtype=str, encoding="utf-8-sig")
    t = pd.to_datetime(d["Toimumisaeg"])
    x = pd.to_numeric(d["X koordinaat"].str.replace(",", "."))
    y = pd.to_numeric(d["Y koordinaat"].str.replace(",", "."))
    lo, la = Transformer.from_crs(3301, 4326, always_xy=True).transform(y.values, x.values)
    o = pd.DataFrame(
        {
            "date": t.dt.strftime("%Y-%m-%d"),
            "hour": t.dt.hour.astype(float),
            "minute_of_day": (t.dt.hour * 60 + t.dt.minute).astype(float),
            "killed": d["Hukkunuid"].astype(int),
            "badly_hurt": np.nan,
            "on_foot": pd.to_numeric(d["Jalakäija osalusel"]),
            "lat": la,
            "lon": lo,
            "region": d["Maakond"],
            "source_url": "https://pilv.transpordiamet.ee/s/Iiee4OAYFq4lT1v/download?path=%2F&files=lo_2011_2026.csv",
            "crash_id": d["Juhtumi nr"],
            "hurt_any": d["Vigastatuid"].astype(int),
            "kind": d["Liiklusõnnetuse liik"],
        }
    )
    bad = ~(o.lat.between(57, 60) & o.lon.between(21, 29))
    o.loc[bad, ["lat", "lon"]] = np.nan
    z = o.minute_of_day == 0
    o.loc[z, ["hour", "minute_of_day"]] = np.nan
    print("EE midnight set missing", z.sum(), "fatal", (z & (o.killed > 0)).sum(), "bad coords", bad.sum())
    return o


if __name__ == "__main__":
    D, c = cz_police()
    for y, v in c.items():
        print(y, v)
    D.to_parquet(B + "raw/cz/police_all.parquet")
    e = ee()
    print(
        e.groupby(e.date.str[:4]).agg(
            n=("killed", "size"),
            k=("killed", "sum"),
            foot=("on_foot", "sum"),
            nolat=("lat", lambda s: s.isna().sum()),
        )
    )
    e.to_parquet(B + "raw/ee/ee.parquet")
