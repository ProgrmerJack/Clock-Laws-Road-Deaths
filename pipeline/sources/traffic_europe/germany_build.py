"""Hourly motor traffic around the clock switches: Norway, England, Germany -> two tables and the checks. hour
= legal clock time at the start of the hour (0 = 00:00-01:00). Spans: 15 Feb-30 Apr ("spring"), 1 Oct-20 Dec
("autumn")."""

import csv
import datetime as dt
import glob
import gzip
import json
import os
import re
import zipfile

import numpy as np
import pandas as pd
from matplotlib.path import Path

# working folder with the downloaded originals
SOURCES = os.environ.get("CLOCK_LAWS_SOURCES", "data/raw/sources")
B = SOURCES + "/traffic_europe/"
M = B + "raw/meta/"
COL = ["country", "station", "date", "hour", "vehicles", "ok", "note"]


def span(d):
    md = d.dt.month * 100 + d.dt.day
    return np.where((md >= 215) & (md <= 430), "spring", np.where((md >= 1001) & (md <= 1220), "autumn", ""))


# ---------- Norway: volume of both directions; coverage in per cent of the hour
def norway():
    P = {x["id"]: x for x in json.load(open(M + "no_points.json"))["data"]["trafficRegistrationPoints"]}
    R = []
    S = []
    for f in sorted(glob.glob(B + "raw/no/*.json.gz")):
        p, y = re.search(r"/([^/]+)_(\d{4})\.json", f).groups()
        if int(y) < 2016:
            continue
        v = json.load(gzip.open(f))["data"]["trafficData"]["volume"]
        for k in v:
            for e in v[k]["edges"]:
                t = e["node"]
                n = t["total"]
                vol = (n["volumeNumbers"] or {}).get("volume")
                c = (n["coverage"] or {}).get("percentage")
                R.append((p, t["from"][:10], int(t["from"][11:13]), t["from"][-6:], vol, c))
    d = pd.DataFrame(R, columns=["station", "date", "hour", "offset", "vehicles", "coverage"])
    assert not d.duplicated(["station", "date", "hour", "offset"]).any()
    d["good"] = d.vehicles.notna() & (d.coverage >= 95)
    g = (
        d.groupby(["station", "date", "hour"])
        .agg(vehicles=("vehicles", lambda s: s.sum(min_count=len(s))), ok=("good", "all"), n=("good", "size"))
        .reset_index()
    )
    g["note"] = np.where(g.n == 2, "hour lived twice, both added", "")
    for p in g.station.unique():
        x = P[p]
        S.append(
            (
                "Norway",
                p,
                x["name"],
                x["location"]["county"]["name"],
                x["location"]["coordinates"]["latLon"]["lat"],
                x["location"]["coordinates"]["latLon"]["lon"],
                "",
                "https://trafikkdata-api.atlas.vegvesen.no/",
            )
        )
    g["country"] = "Norway"
    return g[COL], S


# ---------- England: two sites (one per carriageway) added; quarter hours; an hour is good when all quarters of both sites are there
def england():
    G = json.load(open(M + "en_regions.json"))["features"]
    polys = []
    for x in G:
        n = [v for k, v in x["properties"].items() if re.match(r"RGN\d+NM$", k)][0]
        c = x["geometry"]["coordinates"]
        c = c if x["geometry"]["type"] == "MultiPolygon" else [c]
        polys += [(n, Path(np.array(q[0]))) for q in c]

    def region(lat, lon):
        for n, p in polys:
            if p.contains_point((lon, lat)):
                return n
        return min(
            polys,
            key=lambda q: np.min(np.hypot((q[1].vertices[:, 0] - lon) * 0.6, q[1].vertices[:, 1] - lat)),
        )[0]

    R = []
    S = []
    for p in json.load(open(M + "en_pairs.json")):
        a, b = p["a"], p["b"]
        fs = [glob.glob(f"{B}raw/en/{i['id']}_*.csv.gz") for i in (a, b)]
        if len(fs[0]) < 6 or len(fs[1]) < 6:
            continue
        z = pd.concat(
            [
                pd.read_csv(f, dtype=str).assign(id=i)
                for i, x in enumerate(fs)
                for f in x
                if os.path.getsize(f) > 60
            ],
            ignore_index=True,
        )
        z["hour"] = z.ending.str[:2].astype(int)
        z["v"] = pd.to_numeric(z.volume, errors="coerce")
        h = (
            z.groupby(["id", "date", "hour"])
            .agg(v=("v", "sum"), n=("v", "count"), r=("v", "size"))
            .reset_index()
        )
        s = a["id"] + "+" + b["id"]
        g = (
            h.groupby(["date", "hour"])
            .agg(vehicles=("v", "sum"), n=("n", "sum"), r=("r", "sum"), sites=("id", "nunique"))
            .reset_index()
        )
        D = pd.to_datetime(g.date)
        oct_ = (D.dt.month == 10) & (D.dt.dayofweek == 6) & (D.dt.day >= 25) & (g.hour == 1)
        g["ok"] = (g.sites == 2) & (g.n == np.where(oct_, 16, 8))
        g["note"] = np.where(oct_ & (g.r == 16), "hour lived twice, both added", "")
        g["station"] = s
        g.loc[g.n == 0, "vehicles"] = np.nan
        R.append(g)
        la, lo = (a["lat"] + b["lat"]) / 2, (a["lon"] + b["lon"]) / 2
        S.append(
            (
                "England",
                s,
                a["text"].split(";")[0] + " | " + b["text"].split(";")[0],
                region(la, lo),
                la,
                lo,
                a["road"],
                "https://webtris.nationalhighways.co.uk/api/v1.0/reports/daily?sites="
                + a["id"]
                + " and "
                + b["id"],
            )
        )
    g = pd.concat(R, ignore_index=True)
    g["country"] = "England"
    return g[COL], S


# ---------- Germany: Kfz of both directions; good = flag "-", "u" or "z"; the hour that did not exist in spring is dropped
LAND = {
    "01": "Schleswig-Holstein",
    "02": "Hamburg",
    "03": "Niedersachsen",
    "04": "Bremen",
    "05": "Nordrhein-Westfalen",
    "06": "Hessen",
    "07": "Rheinland-Pfalz",
    "08": "Baden-Württemberg",
    "09": "Bayern",
    "10": "Saarland",
    "11": "Berlin",
    "12": "Brandenburg",
    "13": "Mecklenburg-Vorpommern",
    "14": "Sachsen",
    "15": "Sachsen-Anhalt",
    "16": "Thüringen",
}


def germany():
    K = {
        (x["DZ_Nr"] or "").strip(): x
        for x in csv.DictReader(open(M + "Jawe2023.csv", encoding="latin-1"), delimiter=";")
    }
    R = []
    S = {}
    T = {}
    for l in open(M + "cdx_bast_videos.txt"):
        a = l.split()
        m = re.search(r"/videos/(\d{4})/zst(\d+)\.zip$", a[1])
        if m and a[3] == "200":
            T[m[2], m[1]] = a[0]
    for f in sorted(glob.glob(B + "raw/de/*.zip")):
        s, y = re.search(r"zst(\d+)_(\d{4})", f).groups()
        z = zipfile.ZipFile(f)
        d = pd.read_csv(z.open(z.namelist()[0]), sep=";", dtype=str, encoding="latin-1")
        d.columns = d.columns.str.strip()
        d = d.apply(lambda c: c.str.strip())
        D = pd.to_datetime("20" + d.Datum, format="%Y%m%d")
        assert (D.dt.year == int(y)).all(), f
        a, b = pd.to_numeric(d.KFZ_R1, errors="coerce"), pd.to_numeric(d.KFZ_R2, errors="coerce")
        g = pd.DataFrame(
            dict(
                date=D.dt.strftime("%Y-%m-%d"),
                hour=d.Stunde.astype(int) - 1,
                vehicles=(a + b).where((a >= 0) & (b >= 0)),
            )
        )
        c = set("-uz")
        g["ok"] = d.K_KFZ_R1.isin(c) & d.K_KFZ_R2.isin(c) & g.vehicles.notna()
        fl = np.where(d.K_KFZ_R1 == d.K_KFZ_R2, d.K_KFZ_R1, d.K_KFZ_R1 + d.K_KFZ_R2)
        g["note"] = np.where(fl == "-", "", "flag " + pd.Series(fl))
        m = (D.dt.month == 3) & (D.dt.dayofweek == 6) & (D.dt.day >= 25) & (g.hour == 2)
        assert (g.vehicles[m] == 0).all() or not m.any(), (f, g[m])
        g = g[~m]
        g["station"] = s
        R.append(g)
        x = K.get(s)
        co = lambda k: float(x[k].replace(",", ".")) if x and x[k] else np.nan
        S[s] = (
            "Germany",
            s,
            x["DZ_Name"] if x else "",
            LAND.get(d.Land.iloc[0].zfill(2), d.Land.iloc[0]),
            co("Koor_WGS84_N"),
            co("Koor_WGS84_E"),
            d.Strklas.iloc[0] + d.Strnum.iloc[0],
            f"https://web.archive.org/web/{T[s, y]}/https://www.bast.de/videos/{y}/zst{s}.zip (and the other years)",
        )
    g = pd.concat(R, ignore_index=True)
    g["country"] = "Germany"
    assert not g.duplicated(["station", "date", "hour"]).any()
    return g[COL], list(S.values())


def easter(y):
    a = y % 19
    b = y // 100
    c = y % 100
    d = (19 * a + b - b // 4 - (b - (b + 8) // 25 + 1) // 3 + 15) % 30
    e = (32 + 2 * (b % 4) + 2 * (c // 4) - d - c % 4) % 7
    m = (a + 11 * d + 22 * e) // 451
    q = d + e - 7 * m + 114
    return dt.date(y, q // 31, q % 31 + 1)


def switch(y, s):
    d = dt.date(y, 3 if s == "spring" else 10, 31)
    return d - dt.timedelta((d.weekday() + 1) % 7)


if __name__ == "__main__":
    out = []
    st = []
    for f in (norway, england, germany):
        d, s = f()
        out.append(d)
        st += s
        print(f.__name__, len(d), d.station.nunique(), flush=True)
    d = pd.concat(out, ignore_index=True)
    d["date"] = pd.to_datetime(d.date)
    d["span"] = span(d.date)
    d = d[d.span != ""]
    d["year"] = d.date.dt.year
    st = pd.DataFrame(
        st, columns=["country", "station", "name", "region", "latitude", "longitude", "road", "source"]
    )
    # days that a station reports in full: all 24 hours (23 on the spring switch day) counted; "filled" also
    # admits the estimates of BASt
    SW = pd.to_datetime([switch(y, s) for y in range(2009, 2021) for s in ("spring", "autumn")])
    d["sw"] = d.date.isin(SW)
    d["filled"] = d.ok | (
        (d.country == "Germany") & d.vehicles.notna() & d.note.str.fullmatch(r"flag [-uzsk]+")
    )
    day = (
        d.groupby(["country", "station", "year", "span", "date"], observed=True)
        .agg(ok=("ok", "sum"), filled=("filled", "sum"), sw=("sw", "first"))
        .reset_index()
    )
    need = np.where(day.sw & (day.span == "spring"), 23, 24)
    day["full"] = day.ok == need
    day["full_filled"] = day.filled == need
    # days on which a source has no complete data at more than half of the stations present in that span: gaps
    # of the source, listed and left out
    cal = pd.concat(
        [
            pd.DataFrame(
                dict(
                    year=y,
                    span=s,
                    date=pd.date_range(f"{y}-02-15", f"{y}-04-30")
                    if s == "spring"
                    else pd.date_range(f"{y}-10-01", f"{y}-12-20"),
                )
            )
            for y in range(2010, 2020)
            for s in ("spring", "autumn")
        ]
    )
    me = day.groupby(["country", "year", "span"]).station.nunique().rename("members").reset_index()
    gd = day.groupby(["country", "date"])["full_filled"].sum().rename("complete").reset_index()
    gap = (
        me.merge(cal, on=["year", "span"])
        .merge(gd, how="left", on=["country", "date"])
        .fillna({"complete": 0})
    )
    gap["source_gap"] = gap.complete < 0.5 * gap.members
    gap[gap.source_gap].to_csv(B + "source_gaps.csv", index=False)
    g0 = gap[~gap.source_gap]
    PANEL = {
        "span": (200, "full"),
        "three weeks either side": (21, "full"),
        "span, estimates of BASt admitted": (200, "full_filled"),
    }
    gap["sw"] = [pd.Timestamp(switch(y, s)) for y, s in zip(gap.year, gap.span)]
    g0 = gap[~gap.source_gap]
    T2 = []
    sp = []
    for name, (k, col) in PANEL.items():
        c0 = g0[(g0.date - g0.sw).dt.days.abs() <= k]
        q = day.merge(c0[["country", "date"]], on=["country", "date"])
        n = c0.groupby(["country", "year", "span"]).size().rename("days").reset_index()
        f = (
            q.groupby(["country", "station", "year", "span"])[col]
            .sum()
            .rename("full")
            .reset_index()
            .merge(n, on=["country", "year", "span"])
        )
        f["every_day"] = f.full == f.days
        f["panel"] = name
        if "BASt" in name:
            f = f[f.country == "Germany"]
        sp.append(f)
        z = d.merge(
            f[f.every_day][["country", "station", "year", "span"]], on=["country", "station", "year", "span"]
        ).merge(c0[["country", "date"]], on=["country", "date"])
        z["panel"] = name
        T2.append(z)
    sp = pd.concat(sp, ignore_index=True)
    e = sp[(sp.panel == "span")][["country", "station", "year", "span", "every_day"]]
    d = d.merge(e, how="left", on=["country", "station", "year", "span"])
    d["every_day"] = d.every_day.fillna(False).astype(bool)
    # does the weekday curve stay at the same clock time? Tue-Thu, three weeks before against three weeks
    # after, without the days near Easter
    hol = set()
    [hol.update(easter(y) + dt.timedelta(k) for k in range(-7, 2)) for y in range(2009, 2021)]
    w = d[d.ok & d.date.dt.dayofweek.isin([1, 2, 3])]
    w = w[
        ~w.date.dt.date.isin(hol)
        & ~((w.country == "Germany") & (w.date.dt.month == 10) & (w.date.dt.day == 3))
    ]
    sw = pd.to_datetime([switch(y, s) for y, s in zip(w.year, w.span)])
    k = (w.date - pd.Series(sw, index=w.index)).dt.days
    w = w[(k.abs() <= 21)].assign(after=(k > 0)[k.abs() <= 21])
    c = (
        w.groupby(["country", "station", "span", "after", "hour"])
        .vehicles.mean()
        .unstack("hour")
        .reindex(columns=range(24))
    )
    LAG = [-1, -0.5, 0, 0.5, 1]
    rows = []

    def sh(a, l):
        return np.interp((np.arange(24) - l) % 24, np.arange(25), np.append(a, a[0]))

    for key, x in c.groupby(level=[0, 1, 2]):
        if len(x) < 2 or x.isna().any().any():
            continue
        a, b = x.xs(False, level="after").values[0], x.xs(True, level="after").values[0]
        if a.sum() < 240 or b.sum() < 240:
            continue
        L = np.arange(-90, 91, 5) / 60
        e = [np.sum((b / b.sum() - sh(a / a.sum(), l)) ** 2) for l in L]
        rows.append((*key, round(L[int(np.argmin(e))] * 60), e[18] ** 0.5 * 100, b.sum() / a.sum()))
    lag = pd.DataFrame(
        rows, columns=["country", "station", "span", "lag_minutes", "rms_pct_of_day", "after_over_before"]
    )
    st = st.merge(
        lag.pivot(index=["country", "station"], columns="span", values="lag_minutes")
        .rename(columns=lambda s: "curve_moved_min_" + s)
        .reset_index(),
        how="left",
        on=["country", "station"],
    )
    st["clock"] = "legal time, switched"
    st.to_csv(B + "stations.csv", index=False)
    lag.to_csv(B + "check_clock_shift.csv", index=False)
    sp.to_csv(B + "check_days_reported.csv", index=False)
    t1 = d.merge(st[["country", "station", "region", "latitude", "longitude"]], on=["country", "station"])[
        [
            "country",
            "station",
            "region",
            "latitude",
            "longitude",
            "date",
            "hour",
            "vehicles",
            "ok",
            "every_day",
            "note",
        ]
    ].rename(columns={"ok": "counted", "every_day": "station_reports_every_day"})
    t1["vehicles"] = t1.vehicles.astype("float32")
    for x in ("country", "station", "region", "note"):
        t1[x] = t1[x].astype("category")
    t1 = t1.sort_values(["country", "station", "date", "hour"], ignore_index=True)
    t1.to_parquet(B + "traffic_by_station.parquet", index=False, compression="zstd")
    f = pd.concat(T2, ignore_index=True).merge(
        st[["country", "station", "region"]], on=["country", "station"]
    )
    t2 = (
        f.groupby(["panel", "country", "region", "span", "date", "hour"], observed=True)
        .agg(vehicles=("vehicles", "sum"), stations=("station", "nunique"))
        .reset_index()
    )
    t2["hour_lived_twice"] = (
        t2.date.isin(SW) & (t2.span == "autumn") & (t2.hour == np.where(t2.country == "England", 1, 2))
    )
    t2["vehicles"] = t2.vehicles.round().astype("int64")
    t2.to_csv(B + "traffic_by_region.csv.gz", index=False)
    print(len(t1), len(t2))
    print(
        sp.groupby(["country", "year", "span", "panel"])
        .agg(stations=("station", "size"), every_day=("every_day", "sum"))
        .to_string()
    )
    print(gap[gap.source_gap].groupby("country").date.apply(lambda x: [str(t.date()) for t in x]).to_dict())
    print(lag.groupby(["country", "span"]).lag_minutes.describe().to_string())
    print(lag[lag.lag_minutes.abs() > 20].to_string())
