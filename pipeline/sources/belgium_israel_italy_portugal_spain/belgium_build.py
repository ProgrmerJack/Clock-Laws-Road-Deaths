"""Belgium: one row a crash with a death (30 days) or a severe injury, 2005-2025, from the two yearly Statbel
files. Crash file: hour 1..24 = the hour that ENDS then (-1 unknown). Victim file: hour 0..23 = the hour that
begins then (99 unknown)."""

import os
import zipfile

import numpy as np
import pandas as pd

# working folder with the downloaded originals
SOURCES = os.environ.get("CLOCK_LAWS_SOURCES", "data/raw/sources")

R = SOURCES + "/belgium_israel_italy_portugal_spain/raw/be/"
O = SOURCES + "/belgium_israel_italy_portugal_spain/"
U = "https://statbel.fgov.be/sites/default/files/files/opendata/Verkeersongevallen/TF_ACCIDENTS_%d.zip"
K = [
    "DT_DAY",
    "h",
    "CD_MUNTY_REFNIS",
]  # the other columns of place and light are not always coded alike in the two files


def rd(f):
    if f.endswith("accidents_2015b.zip"):
        f2 = R + "TF_ACCIDENTS_2015.txt"
        return pd.read_csv(
            f2, sep="|", dtype=str, encoding="utf-8-sig", keep_default_na=False
        )  # Python's zip reader rejects this one file, unzip reads it without error
    z = zipfile.ZipFile(f)
    return pd.read_csv(
        z.open(z.namelist()[0]), sep="|", dtype=str, encoding="utf-8-sig", keep_default_na=False
    )


out = []
chk = []
for y in range(2005, 2026):
    a = rd(R + f"accidents_{y}{'b' if y == 2015 else ''}.zip")
    v = rd(R + f"casualties_{y}.zip")
    a["h"] = a.DT_HOUR.astype(int)
    a["h"] = np.where(a.h >= 1, a.h - 1, -1)
    v["h"] = v.DT_HOUR.astype(int)
    v["h"] = np.where(v.h <= 23, v.h, -1)
    for c in a.columns[a.columns.str.startswith("MS_")]:
        a[c] = pd.to_numeric(a[c], errors="coerce").fillna(0).astype(int)
    for c in v.columns[v.columns.str.startswith("MS_")]:
        v[c] = pd.to_numeric(v[c], errors="coerce").fillna(0).astype(int)
    if y in (2005, 2019):
        for o in (-1, 0, 1):
            f = a[a.MS_ACCT_WITH_DEAD_30_DAYS > 0]
            s = set(
                zip(
                    v.DT_DAY[v.MS_DEAD_30_DAYS > 0],
                    v.h[v.MS_DEAD_30_DAYS > 0],
                    v.CD_MUNTY_REFNIS[v.MS_DEAD_30_DAYS > 0],
                )
            )
            print(
                y,
                "offset",
                o,
                "share of fatal crash rows with a dead victim in the same day, hour, municipality",
                round(np.mean([(d, h + o, m) in s for d, h, m in zip(f.DT_DAY, f.h, f.CD_MUNTY_REFNIS)]), 4),
            )
    v["ped"] = v.TX_ROAD_USR_TYPE_DESCR_FR.str.contains("iéton", regex=False) * v.MS_VICT
    v["pedk"] = (v.ped > 0) * v.MS_DEAD_30_DAYS
    vc = v.groupby(K)[["MS_DEAD_30_DAYS", "MS_SERLY_INJ", "ped", "pedk"]].sum()
    ac = (
        a.groupby(K)[["MS_ACCT", "MS_ACCT_WITH_DEAD_30_DAYS"]]
        .sum()
        .rename(columns={"MS_ACCT": "cell_crashes", "MS_ACCT_WITH_DEAD_30_DAYS": "cell_fatal"})
    )
    s = a[(a.MS_ACCT_WITH_DEAD_30_DAYS > 0) | (a.MS_ACCT_WITH_SERLY_INJ > 0)].copy()
    s = s.join(ac, on=K).join(vc, on=K)
    r = []
    for col, fat in (("MS_ACCT_WITH_DEAD_30_DAYS", 1), ("MS_ACCT_WITH_SERLY_INJ", 0)):
        t = s[s[col] > 0]
        t = t.loc[t.index.repeat(t[col])].copy()
        t["fatal"] = fat
        r.append(t)
    t = pd.concat(r)
    f = t.fatal == 1
    t["killed"] = np.where(
        ~f, 0, np.where((t.cell_fatal == 1) & (t.MS_DEAD_30_DAYS >= 1), t.MS_DEAD_30_DAYS, np.nan)
    )
    # several fatal crashes in one cell and as many dead as crashes: one each
    t.loc[f & (t.cell_fatal > 1) & (t.MS_DEAD_30_DAYS == t.cell_fatal), "killed"] = 1
    # municipalities merged between the two files: same day and hour, one crash and one group of dead left
    # over on both sides
    dead = vc[vc.MS_DEAD_30_DAYS > 0].reset_index()
    have = set(map(tuple, ac[ac.cell_fatal > 0].reset_index()[K].values))
    left = dead[[tuple(x) not in have for x in dead[K].values]]
    left = left[~left.duplicated(["DT_DAY", "h"], keep=False)].set_index(["DT_DAY", "h"])
    miss = t[f & t.MS_DEAD_30_DAYS.fillna(0).eq(0)]
    miss = miss[~miss.duplicated(["DT_DAY", "h"], keep=False)]
    t["merged"] = 0
    t = t.reset_index(drop=True)
    f = t.fatal == 1
    for i in t.index[f & t.MS_DEAD_30_DAYS.fillna(0).eq(0)]:
        k = (t.DT_DAY[i], t.h[i])
        if k in left.index and k in set(zip(miss.DT_DAY, miss.h)):
            t.loc[i, ["killed", "pedk", "merged"]] = [left.MS_DEAD_30_DAYS[k], left.pedk[k], 1]
    t["badly_hurt"] = np.where(t.cell_crashes == 1, t.MS_SERLY_INJ, np.nan)
    ped = t.CD_COLL_TYPE == "5"
    un = ~ped & (
        ((t.cell_crashes == 1) & (t.ped > 0)) | (f & ((t.cell_fatal == 1) | (t.merged == 1)) & (t.pedk > 0))
    )
    t["on_foot"] = np.where(ped | un, 1, np.where((t.CD_COLL_TYPE == ".") & (t.cell_crashes != 1), np.nan, 0))
    t["collision_type"] = t.TX_COLL_TYPE_DESCR_FR
    t["hour"] = t.h.where(t.h >= 0)
    t["source_url"] = U % y
    out.append(t)
    n = t[t.fatal == 1]
    chk.append(
        dict(
            year=y,
            fatal_crashes=int(f.sum()),
            file_fatal=int(a.MS_ACCT_WITH_DEAD_30_DAYS.sum()),
            dead_victim_file=int(v.MS_DEAD_30_DAYS.sum()),
            dead_joined=int(n.killed.sum()),
            killed_unknown=int(n.killed.isna().sum()),
            hour_unknown=int(n.hour.isna().sum()),
            on_foot=int((n.on_foot == 1).sum()),
            foot_unknown=int(n.on_foot.isna().sum()),
            ped_dead_victim_file=int(v.pedk.sum()),
            merged=int(n.merged.sum()),
            severe_only=int((~f).sum()),
        )
    )
d = pd.concat(out)
# place: middle (median) of the geolocated crashes of 2017-2025 in the municipality; municipalities that no
# longer exist: middle of the municipalities of the same district
import pyproj

z = zipfile.ZipFile(R + "OPENDATA_MAP_2017-2024.zip")
g = pd.read_csv(
    z.open(z.namelist()[0]),
    sep="|",
    dtype=str,
    encoding="utf-8-sig",
    keep_default_na=False,
    usecols=["CD_NIS", "MS_X_COORD", "MS_Y_COORD"],
)
g["x"] = pd.to_numeric(g.MS_X_COORD.str.replace(",", "."), errors="coerce")
g["y"] = pd.to_numeric(g.MS_Y_COORD.str.replace(",", "."), errors="coerce")
g = g[g.x > 0].groupby("CD_NIS")[["x", "y"]].median()
g["lon"], g["lat"] = pyproj.Transformer.from_crs(31370, 4326, always_xy=True).transform(
    g.x.values, g.y.values
)
ds = d.groupby("CD_MUNTY_REFNIS").CD_DSTR_REFNIS.first()
gd = g.join(ds, how="inner").groupby("CD_DSTR_REFNIS")[["lat", "lon"]].median()
d["lat"] = d.CD_MUNTY_REFNIS.map(g.lat)
d["lon"] = d.CD_MUNTY_REFNIS.map(g.lon)
d["place_level"] = np.where(d.lat.notna(), "municipality", "district")
d["lat"] = d.lat.fillna(d.CD_DSTR_REFNIS.map(gd.lat))
d["lon"] = d.lon.fillna(d.CD_DSTR_REFNIS.map(gd.lon))
d.loc[d.lat.isna(), "place_level"] = ""
print(
    "place",
    d.place_level.value_counts().to_dict(),
    d[d.fatal == 1].place_level.value_counts().to_dict(),
    d[["lat", "lon"]].describe().loc[["min", "max"]].values.tolist(),
)
m = pd.DataFrame(
    dict(
        date=d.DT_DAY,
        hour=d.hour.astype("Int64"),
        killed=d.killed.astype("float").astype("Int64"),
        badly_hurt=d.badly_hurt.astype("Int64"),
        on_foot=d.on_foot.astype("Int64"),
        fatal=d.fatal,
        lat=d.lat.round(4),
        lon=d.lon.round(4),
        place_level=d.place_level,
        municipality=d.TX_MUNTY_DESCR_FR,
        nis=d.CD_MUNTY_REFNIS,
        province=d.TX_PROV_DESCR_FR,
        region=d.TX_RGN_DESCR_FR,
        light=d.TX_LIGHT_COND_DESCR_FR,
        built_up=d.TX_BUILD_UP_AREA_DESCR_FR,
        road=d.TX_ROAD_TYPE_DESCR_FR,
        collision_type=d.collision_type,
        source_url=d.source_url,
    )
).sort_values(["date", "hour", "nis"])
m.to_parquet(O + "belgium.parquet", index=False)
print(pd.DataFrame(chk).to_string())
print(m[m.fatal == 1].hour.value_counts(dropna=False).sort_index().to_dict())


def last(y, mo):
    return max(x for x in pd.date_range(f"{y}-{mo:02d}-01", f"{y}-{mo:02d}-31") if x.weekday() == 6)


sp = [str(last(y, 3).date()) for y in range(2005, 2026)]
for nm, q in (("severe or fatal", m),):
    w = q[q.date.isin(sp)]
    print(
        "switch Sundays in March, hours 0-5:", w.hour.value_counts().reindex(range(6), fill_value=0).to_dict()
    )
    w = q[(pd.to_datetime(q.date).dt.weekday == 6) & ~q.date.isin(sp)]
    print("other Sundays:", w.hour.value_counts().reindex(range(6), fill_value=0).to_dict())
