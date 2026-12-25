"""Fresh requests to the two services: hours around the switches cell by cell, and day totals of the service
(another report) against sums of hours"""

import json
import os
import random
import sys
import time
import urllib.request

import pandas as pd

# working folder with the downloaded originals
SOURCES = os.environ.get("CLOCK_LAWS_SOURCES", "data/raw/sources")

W = SOURCES + "/traffic_europe/work/"
R = random.Random(2612)
H = {"User-Agent": "research-script", "Content-Type": "application/json"}


def get(u, d=None):
    for t in range(4):
        try:
            b = urllib.request.urlopen(urllib.request.Request(u, d, H), timeout=80).read(9_000_000)
            time.sleep(1.2)
            return json.loads(b) if b else None
        except Exception as e:
            print("retry", repr(e)[:100], flush=True)
            time.sleep(15)


NO = "https://trafikkdata-api.atlas.vegvesen.no/"
EN = "https://webtris.nationalhighways.co.uk/api/v1.0/"
SW = {2016: ("03-27", "10-30"), 2017: ("03-26", "10-29"), 2018: ("03-25", "10-28"), 2019: ("03-31", "10-27")}
if sys.argv[1] == "no":
    n = pd.read_parquet(W + "no.parquet")
    S = sorted(n.station.unique())
    out = []
    day = []
    for s in R.sample(S, 16):
        for y in R.sample([2016, 2017, 2018, 2019], 2):
            for k in (0, 1):
                d = pd.Timestamp(f"{y}-{SW[y][k]}") + pd.Timedelta(days=R.choice([-1, 0, 1]))
                o = (
                    "+01:00"
                    if (d < pd.Timestamp(f"{y}-{SW[y][0]}") + pd.Timedelta(days=1))
                    or d > pd.Timestamp(f"{y}-{SW[y][1]}")
                    else "+02:00"
                )
                q = f'{{trafficData(trafficRegistrationPointId:"{s}"){{volume{{a:byHour(from:"{d.date()}T00:00:00{o}",to:"{(d + pd.Timedelta(days=2)).date()}T00:00:00{"+02:00" if k == 0 and d.strftime("%m-%d") >= SW[y][0] else ("+01:00" if k == 1 or k == 0 else "")}"){{edges{{node{{from total{{volumeNumbers{{volume}}}}}}}}}} b:byDay(from:"{d.date()}T00:00:00{o}",to:"{(d + pd.Timedelta(days=9)).date()}T00:00:00+01:00"){{edges{{node{{from total{{volumeNumbers{{volume}}}}}}}}}}}}}}}}'
                j = get(NO, json.dumps({"query": q}).encode())
                if j.get("errors"):
                    print(j["errors"][0]["message"])
                    continue
                v = j["data"]["trafficData"]["volume"]
                a = n[n.station == s].set_index("utc").vol
                a = a[~a.index.duplicated()]
                for e in v["a"]["edges"]:
                    x = e["node"]
                    u = pd.Timestamp(x["from"]).tz_convert("UTC")
                    nv = (x["total"]["volumeNumbers"] or {}).get("volume")
                    if u in a.index:
                        out.append((s, x["from"], nv, a[u]))
                g = n[n.station == s].groupby("date").vol.agg(["sum", "count", "size"])
                for e in v["b"]["edges"]:
                    x = e["node"]
                    dd = x["from"][:10]
                    nv = (x["total"]["volumeNumbers"] or {}).get("volume")
                    if dd in g.index and g.loc[dd, "count"] == g.loc[dd, "size"] and nv is not None:
                        day.append((s, dd, nv, g.loc[dd, "sum"], g.loc[dd, "size"]))
    o = pd.DataFrame(out, columns=["s", "t", "new", "old"])
    b = pd.DataFrame(day, columns=["s", "d", "service", "sum", "hours"])
    ok = (o.new == o.old) | (o.new.isna() & o.old.isna())
    print("hours", len(o), "equal", ok.sum(), "stations", o.s.nunique())
    print(o[~ok].head(20).to_string())
    print(o.sample(24, random_state=3).to_string())
    print("days", len(b), "equal", (b.service == b["sum"]).sum(), b.hours.value_counts().to_dict())
    print(b[b.service != b["sum"]].head(20).to_string())
    o.to_csv(W + "net_no_hours.csv")
    b.to_csv(W + "net_no_days.csv")
else:
    e = pd.read_parquet(W + "en.parquet")
    S = sorted(e.id.unique())
    out = []
    day = []
    for s in R.sample(S, 14):
        ee = e[e.id == s]
        for y in R.sample([2017, 2018, 2019], 2):
            for k in (0, 1):
                d = pd.Timestamp(f"{y}-{SW[y][k]}") + pd.Timedelta(days=R.choice([-1, 0]))
                f = lambda x: x.strftime("%d%m%Y")
                j = get(
                    EN
                    + f"reports/daily?sites={s}&start_date={f(d)}&end_date={f(d + pd.Timedelta(days=1))}&page=1&page_size=400"
                )
                N = pd.DataFrame(
                    [(r["Report Date"][:10], r["Time Period Ending"], r["Total Volume"]) for r in j["Rows"]],
                    columns=["date", "ending", "new"],
                )
                N["new"] = pd.to_numeric(N.new, errors="coerce")
                O = ee[ee.date.isin(N.date.unique())][["date", "ending", "volume"]].copy()
                for q in (N, O):
                    q["c"] = q.groupby(["date", "ending"]).cumcount()
                q = N.merge(O, how="outer", on=["date", "ending", "c"])
                q["s"] = s
                out.append(q)
                a, b = (f"01{'03' if k == 0 else '10'}{y}", f"{'30042' if k == 0 else '30112'}{str(y)[1:]}")
                j = get(EN + f"reports/monthly?sites={s}&start_date={a}&end_date={b}&page=1&page_size=100")
                h = ee.groupby("date").volume.agg(["sum", "count"])
                for c in j["MonthCollection"]:
                    for x in c["Days"]:
                        dd = pd.to_datetime(f"{x['DayNumber']} {c['Month']}", format="%d %B %Y").strftime(
                            "%Y-%m-%d"
                        )
                        v = pd.to_numeric(x["FlowValue"], errors="coerce")
                        if dd in h.index and pd.notna(v) and h.loc[dd, "count"] >= 92:
                            day.append((s, dd, v, h.loc[dd, "sum"], h.loc[dd, "count"]))
    o = pd.concat(out)
    b = pd.DataFrame(day, columns=["s", "d", "service", "sum", "n"])
    ok = (o.new == o.volume) | (o.new.isna() & o.volume.isna())
    print("quarters", len(o), "equal", ok.sum())
    print(o[~ok].head(12).to_string())
    print(o.sample(24, random_state=3).to_string())
    print("days", len(b), "equal", (b.service == b["sum"]).sum(), b.n.value_counts().to_dict())
    print(b[b.service != b["sum"]].head(20).to_string())
    o.to_csv(W + "net_en_q.csv")
    b.to_csv(W + "net_en_days.csv")
