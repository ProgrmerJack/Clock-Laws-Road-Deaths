"""The six countries: one row a crash, in the same columns. Missing clock times are left empty; nothing is
estimated."""

import glob
import json
import os
import sys

import numpy as np
import pandas as pd
from pyproj import Transformer

# working folder with the downloaded originals
SOURCES = os.environ.get("CLOCK_LAWS_SOURCES", "data/raw/sources")

B = SOURCES + "/czechia_estonia_lithuania_poland_slovakia_slovenia/"
R = B + "raw/"
C = [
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


def clock(h, m):
    h = pd.to_numeric(h, errors="coerce")
    m = pd.to_numeric(m, errors="coerce")
    h = h.where(h.between(0, 23))
    return h, (h * 60 + m).where(m.between(0, 59))


def save(D, name, extra=()):
    D = (
        D[C + list(extra)]
        .sort_values(["date", "minute_of_day", "crash_id"], na_position="last")
        .reset_index(drop=True)
    )
    for c in ("hour", "minute_of_day", "killed", "badly_hurt", "on_foot"):
        D[c] = D[c].astype("Int64")
    D["lat"] = D.lat.astype(float).round(6)
    D["lon"] = D.lon.astype(float).round(6)
    assert D.date.str.match(r"^\d{4}-\d\d-\d\d$").all()
    assert not D.crash_id.duplicated().any(), name
    D.to_csv(B + name, index=False)
    print(
        name,
        len(D),
        D.date.min(),
        D.date.max(),
        "killed",
        D.killed.sum(),
        "fatal crashes",
        (D.killed > 0).sum(),
        "fatal no hour",
        ((D.killed > 0) & D.hour.isna()).sum(),
        "no minute",
        ((D.killed > 0) & D.minute_of_day.isna()).sum(),
        "fatal on foot",
        ((D.killed > 0) & (D.on_foot == 1)).sum(),
    )
    return D


def cz():
    rows = []
    for tag in ("k", "s", "kf", "sf"):
        for f in sorted(glob.glob(R + f"cz/cdv/{tag}_*.json")):
            for r in json.load(open(f))["rows"]:
                rows.append([tag] + r)
    D = pd.DataFrame(rows, columns="tag crash_id d t obec region kind cause killed badly_hurt light".split())
    foot = set(D[D.tag.isin(["kf", "sf"])].crash_id)
    D = D[D.tag.isin(["k", "s"])].drop_duplicates("crash_id").copy()
    D["date"] = pd.to_datetime(D.d.str.split(" ").str[0], format="%d.%m.%Y").dt.strftime("%Y-%m-%d")
    x = D.t.str.extract(r"^(\d{1,2}):(\d\d|\?\?)$")
    D["hour"], D["minute_of_day"] = clock(x[0], x[1])
    D["killed"] = D.killed.astype(int)
    D["badly_hurt"] = D.badly_hurt.astype(int)
    D["on_foot"] = (D.crash_id.isin(foot) | D.kind.eq("srážka s chodcem")).astype(int)
    D["municipality"] = D.obec
    D["source_url"] = "https://nehody.cdv.cz/detail.php?p1=" + D.crash_id
    P = pd.read_parquet(R + "cz/police_all.parquet")
    P["crash_id"] = P.crash_id.str.lstrip("0")
    P = P.drop_duplicates("crash_id").set_index("crash_id")
    D = D.join(
        P[["lat", "lon", "date", "t", "killed", "badly_hurt", "on_foot"]].rename(
            columns=lambda c: c if c in ("lat", "lon") else "p_" + c
        ),
        on="crash_id",
    )
    m = D[D.p_date.notna()]
    tp = (m.hour.fillna(25) * 100 + (m.minute_of_day - m.hour * 60).fillna(60)).astype(int)
    print(
        "CZ matched to police files",
        len(m),
        "date differs",
        (m.date != m.p_date).sum(),
        "time differs",
        (tp != pd.to_numeric(m.p_t)).sum(),
        "killed differs",
        (m.killed != m.p_killed).sum(),
        "severe differs",
        (m.badly_hurt != m.p_badly_hurt).sum(),
        "foot differs",
        (m.on_foot != m.p_on_foot).sum(),
    )
    print(
        "  unmatched 2016-2025",
        D[D.p_date.isna() & D.date.between("2016", "2025-12-31")].date.str[:4].value_counts().to_dict(),
        " police fatal rows not in CDV",
        (~P[(P.killed > 0)].index.isin(D.crash_id)).sum(),
    )
    return save(D, "czechia_crashes.csv", ["municipality"])


def sk():
    D = pd.read_parquet(R + "sk/all_rows.parquet")
    D["tt"] = D["02"].str.zfill(10)
    D["date"] = "20" + D.tt.str[4:6] + "-" + D.tt.str[2:4] + "-" + D.tt.str[:2]
    assert (D.date.str[:4].astype(int) == D.year).all()
    D["hour"], D["minute_of_day"] = clock(D.tt.str[6:8], D.tt.str[8:])
    D["killed"] = D["13A"].astype(int)
    D["badly_hurt"] = D["13B"].astype(int)
    D["on_foot"] = (D["06"].eq("4") | D["32"].ne("")).astype(int)
    D["lat"] = np.nan
    D["lon"] = np.nan
    D["road_km_m"] = D["38"]
    D["crash_id"] = np.where(
        D.year < 2014, D.year.astype(str) + "/" + D.region + "/" + D.road + "/" + D.id + "/" + D.tt, D.id
    )
    D = D[(D.killed > 0) | (D.badly_hurt > 0)]
    return save(D, "slovakia_main_roads_crashes.csv", ["road", "road_km_m"])


def pl():
    L = []
    for f in sorted(glob.glob(R + "pl/old_*.parquet")):
        x = pd.read_parquet(f)
        y = f[-12:-8]
        print(
            y,
            "rows dated outside the year, dropped",
            (x.date.str[:4] != y).sum(),
            "killed in the year",
            int((x.zm + x.zc)[x.date.str[:4] == y].sum()),
        )
        L.append(x[x.date.str[:4] == y])
    a = pd.read_parquet(R + "pl/sewik_rows.parquet")
    a["url"] = "http://mocniak.pl/sewik/fixed-sewik-xml-(2018-25).tar.xz"
    L.append(a)
    D = pd.concat(L, ignore_index=True)
    D["hour"], D["minute_of_day"] = clock(D.time.str[:2], D.time.str[3:5])
    D["killed"] = D.zm + D.zc
    D["badly_hurt"] = D.rc
    D["on_foot"] = D.foot
    D["killed_on_foot"] = D.foot_killed
    D["killed_at_scene"] = D.zm

    def dms(s):
        x = s.str.extract(r"^\s*(\d+)\*(\d+)'(\d+)\s*$").astype(float)
        return x[0] + np.where(
            x[2] > 599, (x[1] + x[2] / 1000) / 60, x[1] / 60 + x[2] / 10 / 3600
        )  # dd*mm'sss: tenths of a second; above 599 only possible as thousandths of a minute

    num = lambda s: pd.to_numeric(s.str.replace(",", "."), errors="coerce")
    D["lon"] = dms(D.gx).fillna(num(D.gx))
    D["lat"] = dms(D.gy).fillna(num(D.gy))
    sw = D.lon.between(48.9, 54.95) & D.lat.between(14.0, 24.2)
    D.loc[sw, ["lon", "lat"]] = D.loc[sw, ["lat", "lon"]].values
    print("axes swapped back", sw.sum())
    bad = ~(D.lat.between(48.9, 54.95) & D.lon.between(14.0, 24.2))
    D["coord_kind"] = np.where(bad, "", "police GPS")
    D.loc[bad, "lon"] = num(D.cx)[bad]
    D.loc[bad, "lat"] = num(D.cy)[bad]
    ok = D.lat.between(48.9, 54.95) & D.lon.between(14.0, 24.2)
    D.loc[bad & ok, "coord_kind"] = "centre of commune (GPS_X_GUS)"
    D.loc[~ok, ["lat", "lon"]] = np.nan
    D["region"] = D.woj.str.replace("WOJ. ", "", regex=False)
    D["district"] = D.powiat
    D["source_url"] = D.url
    D["crash_id"] = D.id
    print("PL dup ids", D.id.duplicated().sum(), D.coord_kind.value_counts().to_dict())
    D = D.drop_duplicates("id")
    return save(D, "poland_crashes.csv", ["district", "coord_kind", "killed_at_scene", "killed_on_foot"])


def ee():
    D = pd.read_parquet(R + "ee/ee.parquet")
    D["crash_id"] = D.crash_id.where(
        D.crash_id.notna() & ~D.crash_id.duplicated(),
        D.crash_id.fillna("no-id").astype(str) + "#row" + pd.Series(D.index.astype(str), index=D.index),
    )
    return save(D, "estonia_crashes.csv", ["hurt_any", "kind"])


def si():
    D = pd.read_parquet(R + "si/si_all.parquet")
    D["hour"], D["minute_of_day"] = clock(D.h, D.m)
    x = pd.to_numeric(D.gx, errors="coerce")
    y = pd.to_numeric(D.gy, errors="coerce")
    ok = x.between(25000, 200000) & y.between(370000, 630000)
    lo, la = Transformer.from_crs(3912, 4326, always_xy=True).transform(
        y.where(ok).values, x.where(ok).values
    )
    D["lat"] = np.where(ok, la, np.nan)
    D["lon"] = np.where(ok, lo, np.nan)
    D["crash_id"] = D.fy.astype(str) + "/" + D.id
    D = D[(D.killed > 0) | (D.badly_hurt > 0)]
    return save(D, "slovenia_crashes.csv")


def lv():
    d = pd.read_csv(R + "lv/cais_dati.csv", sep=";", dtype=str, encoding="utf-8-sig")
    k = "Notikuma kārtas nr"
    i = d["Dalībnieka miesas bojājumi"]
    d["K"] = i.eq("GĀJUŠI BOJĀ")
    d["H"] = i.eq("SMAGI IEVAINOTS")
    g = d.groupby(k)
    D = (
        g.agg(
            killed=("K", "sum"),
            badly_hurt=("H", "sum"),
            dd=("Datums", "first"),
            kind=("CSNg veids", "first"),
            light=("Apgaismojums", "first"),
            nov=("Notikuma vieta Novads", "first"),
            pils=("Notikuma vieta Pilsēta", "first"),
        )
        .reset_index()
        .rename(columns={k: "crash_id"})
    )
    D["date"] = D.dd.str[6:] + "-" + D.dd.str[3:5] + "-" + D.dd.str[:2]
    D["hour"] = np.nan
    D["minute_of_day"] = np.nan
    D["on_foot"] = D.kind.eq("UZBRAUKŠANA GĀJĒJAM").astype(int)
    D["region"] = D.nov.fillna(D.pils)
    D["lat"] = np.nan
    D["lon"] = np.nan
    D["source_url"] = (
        "https://data.gov.lv/dati/dataset/b6bbc7c8-849f-43e9-812d-af50030b5a54/resource/a26832fc-ad60-4aa6-aa68-2f1442732450/download/cais_dati.csv"
    )
    print(D.kind.value_counts().head(12), D.light.value_counts(dropna=False))
    D = D[(D.killed > 0) | (D.badly_hurt > 0)]
    return save(D, "latvia_crashes_date_only.csv", ["light", "kind"])


def lt():
    import lithuania_read

    return save(lithuania_read.load(), "lithuania_crashes.csv", ["hurt_any", "kind"])


if __name__ == "__main__":
    for n in sys.argv[1:]:
        globals()[n]()
