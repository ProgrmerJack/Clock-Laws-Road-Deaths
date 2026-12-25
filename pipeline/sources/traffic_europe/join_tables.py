"""Checked table: Norway + England from the originals (norway_england_build.py), Germany from the archive
copies 2010-2015 and the office's whole-country files"""

import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))

sys.path.insert(0, HERE)
import csv
import glob
import json
import os

import pyarrow as pa
import pyarrow.parquet as pq
from clock_shift import *

MIN = 0.80  # a German station-span is kept when at least 80 % of its hours are measured (flags -, u, z)
fr = []
a = pd.read_parquet(W + "de.parquet")
a["date"] = a.ymd.str[:4] + "-" + a.ymd.str[4:6] + "-" + a.ymd.str[6:]
md = a.ymd.str[4:].astype(int)
a = a[((md >= 215) & (md <= 430)) | ((md >= 1001) & (md <= 1220))]
a["hour"] = a.stunde - 1
bulk = sorted(glob.glob(W + "debulk_*.parquet"))
a = a[~((a.date.str[:4] == "2014") & (a.road.str[0] == "A"))]


def germ(b):
    b = b.copy()
    for k in ("station", "land", "road", "date", "k1", "k2"):
        b[k] = b[k].astype(str)
    b["counted"] = (
        b.k1.isin(list("-uz"))
        & b.k2.isin(list("-uz"))
        & b.r1.notna()
        & b.r2.notna()
        & (b.r1 >= 0)
        & (b.r2 >= 0)
    )
    b["vehicles"] = (b.r1 + b.r2).astype("float32")
    b["year"] = b.date.str[:4].astype(int)
    b["span"] = np.where(b.date.str[5:7].astype(int) < 6, "spring", "autumn")
    sp = {y: switch(y, "spring").isoformat() for y in b.year.unique()}
    au = {y: switch(y, "autumn").isoformat() for y in b.year.unique()}
    b = b[~((b.date == b.year.map(sp)) & (b.hour == 2))]  # the hour that did not exist
    t = (b.date == b.year.map(au)) & (b.hour == 2)
    b["note"] = np.where((b.k1 == "-") & (b.k2 == "-"), "", "flags " + b.k1 + b.k2)
    b.loc[t, "note"] = "hour lived twice, source holds one or both"
    b.loc[t, "counted"] = False
    g = b.groupby(["station", "year", "span"]).counted.mean()
    k = g[g >= MIN].index
    n = (len(g), len(k))
    b = b.set_index(["station", "year", "span"])
    b = b[b.index.isin(k)].reset_index()
    return b, n


S = []
CH = []
sel = []
n = pd.read_parquet(W + "noen.parquet")


def chunks():
    for c in ("Norway", "England"):
        yield c, n[n.country == c]
    for y in range(2010, 2020):
        x = [a[a.date.str[:4] == str(y)]] + [pd.read_parquet(f) for f in bulk if f"debulk_{y}" in f]
        z = []
        for q in x:
            if len(q) == 0:
                continue
            b, m = germ(q)
            sel.append((y,) + m)
            S.append(b[["station", "land", "road"]].drop_duplicates())
            b["country"] = "Germany"
            z.append(b[["country", "station", "date", "hour", "vehicles", "counted", "note"]])
        if z:
            yield "Germany", pd.concat(z, ignore_index=True)


def work(c, d):
    d = d.copy()
    assert not d.duplicated(["station", "date", "hour"]).any()
    r = test(d)
    r["clock_doubt"] = (r.lag.abs() >= 40) | (r.own_before.abs() >= 45) | (r.own_after.abs() >= 45)
    # every day of the span reported in full; days with fewer than half of the stations complete are gaps of
    # the source: listed and left out
    day = d.groupby(["station", "date"]).counted.sum().rename("k").reset_index()
    D = pd.to_datetime(day.date)
    day["year"] = D.dt.year
    day["span"] = np.where(D.dt.month < 6, "spring", "autumn")
    sw = {switch(y, "spring").isoformat() for y in range(2010, 2020)}
    au = {switch(y, "autumn").isoformat() for y in range(2010, 2020)}
    day["full"] = day.k >= np.where(day.date.isin(sw) | ((c == "Germany") & day.date.isin(au)), 23, 24)
    mem = day.groupby(["year", "span"]).station.nunique().rename("members")
    gd = day.groupby(["year", "span", "date"]).full.sum().reset_index().join(mem, on=["year", "span"])
    cal = pd.concat(
        [
            pd.DataFrame(
                dict(
                    date=pd.date_range(f"{y}-02-15", f"{y}-04-30")
                    if s == "spring"
                    else pd.date_range(f"{y}-10-01", f"{y}-12-20"),
                    year=y,
                    span=s,
                )
            )
            for y, s in mem.index
        ]
    )
    cal["date"] = cal.date.dt.strftime("%Y-%m-%d")
    gd = (
        cal.merge(gd[["date", "full"]], how="left", on="date")
        .fillna({"full": 0})
        .join(mem, on=["year", "span"])
    )
    G = gd[gd.full < 0.5 * gd.members].assign(country=c)
    good = gd[gd.full >= 0.5 * gd.members]
    ok = (
        day[day.date.isin(good.date)]
        .groupby(["station", "year", "span"])
        .full.sum()
        .rename("full_days")
        .reset_index()
        .merge(good.groupby(["year", "span"]).size().rename("of_days").reset_index(), on=["year", "span"])
    )
    ok["every_day"] = ok.full_days == ok.of_days
    ok["country"] = c
    q = ok.merge(r.drop(columns="country"), how="left", on=["station", "year", "span"])
    q["clock_doubt"] = q.clock_doubt.fillna(False).astype(bool)
    if os.path.exists(
        W + "weeks.csv"
    ):  # second pass: jump of the profile by 45 minutes or more from one week to the next that a pure shift explains (check_weeks.py)
        J = pd.read_csv(W + "weeks.csv", dtype={"station": str})
        J = (
            J[(J.country == c) & (J.jump.abs() >= 45) & (J.gain >= 0.85)][["station", "year", "span"]]
            .drop_duplicates()
            .assign(j=True)
        )
        q = q.merge(J, how="left", on=["station", "year", "span"])
        q["clock_doubt"] |= q.pop("j").fillna(False).astype(bool)
    return q, G


Q = []
GG = []
n_chunk = 0
for c, d in chunks():
    q, G = work(c, d)
    Q.append(q)
    GG.append(G)
    d["year"] = d.date.str[:4].astype(int)
    d["span"] = np.where(d.date.str[5:7].astype(int) < 6, "spring", "autumn")
    d = d.merge(
        q[["station", "year", "span", "every_day", "clock_doubt"]], how="left", on=["station", "year", "span"]
    )
    d["vehicles"] = d.vehicles.astype("float32")
    d["hour"] = d.hour.astype("int8")
    for k in ("every_day", "clock_doubt"):
        d[k] = d[k].fillna(False).astype(bool)
    d.drop(columns=["span"]).to_parquet(W + f"chunk_{n_chunk:02d}.parquet")
    n_chunk += 1
    print(c, len(d), q.station.nunique(), flush=True)
    del d
q = pd.concat(Q, ignore_index=True)
q.to_csv(B + "check_days_and_clock_checked.csv", index=False)
G = pd.concat(GG)
G.to_csv(B + "source_gaps_checked.csv", index=False)
print(
    "German station-spans, all and kept:",
    pd.DataFrame(sel, columns=["year", "all", "kept"]).groupby("year").sum().T.to_string(),
)
print("gap days", G.groupby("country").date.apply(list).to_dict())
print(
    q.groupby(["country", "span"])
    .lag.describe(percentiles=[0.01, 0.05, 0.5, 0.95, 0.99])
    .round(1)
    .to_string()
)
print("clock doubtful", q.clock_doubt.groupby(q.country).agg(["sum", "size"]).to_string())
print(q[q.clock_doubt].to_string())
print(
    q.groupby(["country", "year", "span"])
    .agg(
        stations=("station", "size"),
        every_day=("every_day", "sum"),
        mean_full=("full_days", "mean"),
        of=("of_days", "first"),
    )
    .round(1)
    .to_string()
)
ST = q[["country", "station"]].drop_duplicates()
# stations
P = {x["id"]: x for x in json.load(open(B + "raw/meta/no_points.json"))["data"]["trafficRegistrationPoints"]}
E = {p["a"]["id"] + "+" + p["b"]["id"]: p for p in json.load(open(B + "raw/meta/en_pairs.json"))}
K = {
    (x["DZ_Nr"] or "").strip(): x
    for x in csv.DictReader(open(B + "raw/meta/Jawe2023.csv", encoding="latin-1"), delimiter=";")
}
sys.path.insert(0, B + "code")
from matplotlib.path import Path

polys = []
for x in json.load(open(B + "raw/meta/en_regions.json"))["features"]:
    nm = [v for k, v in x["properties"].items() if __import__("re").match(r"RGN\d+NM$", k)][0]
    c = x["geometry"]["coordinates"]
    c = c if x["geometry"]["type"] == "MultiPolygon" else [c]
    polys += [(nm, Path(np.array(u[0]))) for u in c]


def reg(la, lo):
    for nm, p in polys:
        if p.contains_point((lo, la)):
            return nm
    return min(
        polys, key=lambda u: np.min(np.hypot((u[1].vertices[:, 0] - lo) * 0.6, u[1].vertices[:, 1] - la))
    )[0]


L = pd.concat(S).drop_duplicates("station").set_index("station")
T = []
for c, s in ST.itertuples(index=False):
    if c == "Norway":
        x = P[s]
        g = x["location"]["coordinates"]["latLon"]
        T.append(
            (
                c,
                s,
                x["name"],
                x["location"]["county"]["name"],
                g["lat"],
                g["lon"],
                "",
                "https://trafikkdata-api.atlas.vegvesen.no/",
            )
        )
    elif c == "England":
        p = E[s]
        la, lo = (p["a"]["lat"] + p["b"]["lat"]) / 2, (p["a"]["lon"] + p["b"]["lon"]) / 2
        T.append(
            (
                c,
                s,
                p["a"]["text"].split(";")[0] + " | " + p["b"]["text"].split(";")[0],
                reg(la, lo),
                la,
                lo,
                p["a"]["road"],
                "https://webtris.nationalhighways.co.uk/api/v1.0/reports/daily?sites="
                + s.replace("+", " and "),
            )
        )
    else:
        x = K.get(s)
        co = lambda k: float(x[k].replace(",", ".")) if x and x.get(k) else np.nan
        l = L.loc[s]
        T.append(
            (
                c,
                s,
                x["DZ_Name"] if x else "",
                build.LAND.get(l.land.zfill(2), l.land),
                co("Koor_WGS84_N"),
                co("Koor_WGS84_E"),
                l.road,
                "https://www.bast.de/videos/<year>_A_S.zip, <year>_B_S.zip; 2010-2015 partly https://web.archive.org/web/2026/https://www.bast.de/videos/<year>/zst"
                + s
                + ".zip",
            )
        )
T = pd.DataFrame(
    T, columns=["country", "station", "name", "region", "latitude", "longitude", "road", "source"]
)
T.to_csv(B + "stations_checked.csv", index=False)
print(T.groupby("country").agg(n=("station", "size"), no_coordinates=("latitude", lambda s: s.isna().sum())))
tot = []
w = None
for f in sorted(glob.glob(W + "chunk_*.parquet")):
    d = (
        pd.read_parquet(f)
        .merge(
            T[["country", "station", "region", "latitude", "longitude"]],
            on=["country", "station"],
            how="left",
        )
        .sort_values(["station", "date", "hour"], ignore_index=True)
    )
    d["date"] = pd.to_datetime(d.date).astype("datetime64[us]")
    tot.append(
        d.groupby(["country", "year"]).agg(
            rows=("hour", "size"), stations=("station", "nunique"), counted=("counted", "mean")
        )
    )
    d = d.rename(columns={"every_day": "station_reports_every_day"})[
        [
            "country",
            "station",
            "region",
            "latitude",
            "longitude",
            "date",
            "hour",
            "vehicles",
            "counted",
            "station_reports_every_day",
            "clock_doubt",
            "note",
        ]
    ]
    t = pa.Table.from_pandas(d, preserve_index=False)
    w = w or pq.ParquetWriter(B + "traffic_by_station_checked.parquet", t.schema, compression="zstd")
    w.write_table(t.cast(w.schema))
w.close()
print(pd.concat(tot).to_string())
