"""Israel: persons -> crashes. A crash = same time, coordinates, type, roads and streets (the source gives no
crash number)."""

import gzip
import json
import os

import pandas as pd

# working folder with the downloaded originals
SOURCES = os.environ.get("CLOCK_LAWS_SOURCES", "data/raw/sources")

O = SOURCES + "/belgium_israel_italy_portugal_spain/"
d = pd.DataFrame([json.loads(l) for l in gzip.open(O + "raw/il/killed_severe.jsonl.gz", "rt")])
print(
    "rows", len(d), "double ids", d._id.duplicated().sum(), d.injury_severity_hebrew.value_counts().to_dict()
)
d = d.drop_duplicates("_id")
d["k"] = (d.injury_severity_hebrew == "הרוג").astype(int)
d["s"] = (d.injury_severity_hebrew == "פצוע קשה").astype(int)
d["ped"] = ((d["TEST-injured_type"] == 1) | (d.accident_type_hebrew == "פגיעה בהולך רגל")).astype(int)
K = [
    "accident_timestamp",
    "latitude",
    "longitude",
    "accident_type_hebrew",
    "road1",
    "road2",
    "street1",
    "street2",
    "accident_yishuv_name",
]
g = (
    d.groupby(K, dropna=False)
    .agg(
        killed=("k", "sum"),
        badly_hurt=("s", "sum"),
        on_foot=("ped", "max"),
        road_type=("road_type_hebrew", "first"),
        day_night=("day_night_hebrew", "first"),
        wd=("day_in_week_hebrew", "first"),
    )
    .reset_index()
)
t = pd.to_datetime(g.accident_timestamp)
g["date"] = t.dt.strftime("%Y-%m-%d")
g["minute"] = t.dt.hour * 60 + t.dt.minute
days = dict(zip(["שני", "שלישי", "רביעי", "חמישי", "שישי", "שבת", "ראשון"], range(7)))
print("weekday agrees", (g.wd.map(days) == t.dt.weekday).mean())
m = g.assign(
    source_url="https://www.anyway.co.il/involved?sy="
    + t.dt.year.astype(str)
    + "&ey="
    + t.dt.year.astype(str)
).rename(
    columns=dict(
        latitude="lat",
        longitude="lon",
        accident_yishuv_name="municipality",
        accident_type_hebrew="crash_type",
    )
)
m["lat"] = pd.to_numeric(m.lat)
m["lon"] = pd.to_numeric(m.lon)
m["fatal"] = (m.killed > 0).astype(int)
m = m[
    [
        "date",
        "minute",
        "killed",
        "badly_hurt",
        "on_foot",
        "fatal",
        "lat",
        "lon",
        "municipality",
        "road1",
        "road_type",
        "crash_type",
        "day_night",
        "source_url",
    ]
].sort_values(["date", "minute"])
m.to_parquet(O + "israel.parquet", index=False)
y = m.date.str[:4]
f = m[m.fatal == 1]
print(
    pd.DataFrame(
        dict(
            crashes=y.value_counts(),
            fatal=f.date.str[:4].value_counts(),
            dead=m.groupby(y).killed.sum(),
            severe=m.groupby(y).badly_hurt.sum(),
            fatal_on_foot=f[f.on_foot == 1].date.str[:4].value_counts(),
            no_place=m[m.lat.isna()].date.str[:4].value_counts(),
        )
    ).sort_index()
)
print(f.minute.mod(60).value_counts().head(8).to_dict())
print((m.minute // 60).value_counts().sort_index().to_dict())
print("killed per crash", f.killed.value_counts().to_dict())
import datetime as dt
from zoneinfo import ZoneInfo

z = ZoneInfo("Asia/Jerusalem")
for yy in range(2013, 2026):
    for i in range(1, 366):
        a = dt.date(yy, 1, 1) + dt.timedelta(i)
        if z.utcoffset(dt.datetime(yy, a.month, a.day, 12)) > z.utcoffset(dt.datetime(yy, a.month, a.day, 0)):
            q = m[m.date == str(a)]
            print(a, (q.minute // 60)[lambda x: x < 6].tolist(), end=" | ")
fr = m[(pd.to_datetime(m.date).dt.weekday == 4)]
print(
    "\nall Fridays, hours 0-5",
    (fr.minute // 60).value_counts().reindex(range(6)).to_dict(),
    fr.date.nunique(),
)
