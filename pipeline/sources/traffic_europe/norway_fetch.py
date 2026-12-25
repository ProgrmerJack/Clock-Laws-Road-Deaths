"""Norway: hourly volume of counting points for 15 Feb-30 Apr and 1 Oct-20 Dec of 2016-2019, one request per
point and year. Points: vehicle points on European, national and county roads; coverage of every year
2016-2019 at least 80 % (hourly data begin in 2015-2016); within each county random order (seed 1); counties
take turns; the list is cut at NMAX points."""

import collections
import gzip
import json
import os
import random
import sys
import time
import urllib.request

# working folder with the downloaded originals
SOURCES = os.environ.get("CLOCK_LAWS_SOURCES", "data/raw/sources")

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from norway_query import q

B = SOURCES + "/traffic_europe/raw/"
O = B + "no/"
os.makedirs(O, exist_ok=True)
NMAX = int(sys.argv[1])
YEARS = range(2016, 2020)
P = {x["id"]: x for x in json.load(open(B + "meta/no_points.json"))["data"]["trafficRegistrationPoints"]}
C = json.load(open(B + "meta/no_coverage.json"))
good = []
for p, d in C.items():
    try:
        by = {
            r["year"]: r["total"]["coverage"]["percentage"]
            for r in d["volume"]["average"]["daily"]["byYear"]
            if r["total"] and r["total"]["coverage"]
        }
    except TypeError:
        continue
    if all((by.get(y) or 0) >= 80 for y in YEARS):
        good.append(p)
g = collections.defaultdict(list)
for p in sorted(good):
    g[P[p]["location"]["county"]["name"]].append(p)
R = random.Random(1)
[R.shuffle(v) for k, v in sorted(g.items())]
order = [v[i] for i in range(max(map(len, g.values()))) for k, v in sorted(g.items()) if i < len(v)]
print("eligible", len(good), {k: len(v) for k, v in sorted(g.items())}, flush=True)
json.dump(order[:NMAX], open(B + "meta/no_selected.json", "w"))
n = 0
bad = 0
for p in order[:NMAX]:
    for y in YEARS:
        f = f"{O}{p}_{y}.json.gz"
        if os.path.exists(f):
            continue
        for t in range(4):
            try:
                r = urllib.request.Request(
                    "https://trafikkdata-api.atlas.vegvesen.no/",
                    json.dumps({"query": q(p, y)}).encode(),
                    {"Content-Type": "application/json", "User-Agent": "research-script"},
                )
                b = urllib.request.urlopen(r, timeout=80).read(6_000_000)
                d = json.loads(b)
                assert not d.get("errors"), str(d["errors"])[:200]
                with gzip.open(f + ".part", "wb") as h:
                    h.write(b)
                os.rename(f + ".part", f)
                n += 1
                break
            except Exception as e:
                print(p, y, t, repr(e)[:200], flush=True)
                time.sleep(20 * (t + 1))
        else:
            bad += 1
        time.sleep(1.1)
        if n % 50 == 0:
            print(n, end=" ", flush=True)
print("done", n, "bad", bad)
