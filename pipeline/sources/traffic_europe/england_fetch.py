"""England: pairs of en_pairs.json in random order (seed 1); a pair is taken when both sites have an overall
quality of at least 95 % in 2017-2019 (the service keeps ten years: nothing before late December 2016). Keeps
date, end of the quarter hour, volume."""

import csv
import gzip
import io
import json
import os
import random
import sys
import time
import urllib.error
import urllib.request

# working folder with the downloaded originals
SOURCES = os.environ.get("CLOCK_LAWS_SOURCES", "data/raw/sources")

B = SOURCES + "/traffic_europe/raw/"
O = B + "en/"
os.makedirs(O, exist_ok=True)
N = int(sys.argv[1])
P = json.load(open(B + "meta/en_pairs.json"))
random.Random(1).shuffle(P)
F = B + "meta/en_quality.json"
Q = json.load(open(F)) if os.path.exists(F) else {}
API = "https://webtris.nationalhighways.co.uk/api/v1.0/"


def get(u):
    for t in range(4):
        try:
            r = urllib.request.urlopen(
                urllib.request.Request(
                    API + u, headers={"User-Agent": "research-script", "Accept-Encoding": "gzip"}
                ),
                timeout=85,
            )
            b = r.read(30_000_000)
            b = gzip.decompress(b) if r.headers.get("Content-Encoding") == "gzip" else b
            time.sleep(1.05)
            return json.loads(b) if b else None
        except Exception as e:
            print(u[:70], t, repr(e)[:120], flush=True)
            time.sleep(20 * (t + 1))
    raise SystemExit("stopped: server does not answer")


SPAN = [
    (f"1502{y}", f"3004{y}") if s else (f"0110{y}", f"2012{y}") for y in (2017, 2018, 2019) for s in (1, 0)
]
done = 0
for n, p in enumerate(P):
    ids = [p["a"]["id"], p["b"]["id"]]
    ok = True
    for i in ids:
        if i not in Q:
            Q[i] = (get(f"quality/overall?sites={i}&start_date=01012017&end_date=31122019") or {}).get(
                "data_quality"
            )
        if (Q[i] or 0) < 95:
            ok = False
            break
    json.dump(Q, open(F, "w"))
    if not ok:
        continue
    for i in ids:
        for a, b in SPAN:
            f = f"{O}{i}_{a[4:]}{a[2:4]}.csv.gz"
            if os.path.exists(f):
                continue
            d = get(f"reports/daily?sites={i}&start_date={a}&end_date={b}&page=1&page_size=10000")
            rows = (d or {}).get("Rows", [])
            if d and d["Header"]["row_count"] != len(rows):
                print("ROWS", i, a, d["Header"]["row_count"], len(rows), flush=True)
            s = io.StringIO()
            w = csv.writer(s)
            w.writerow(["date", "ending", "volume", "site"])
            w.writerows(
                [r["Report Date"][:10], r["Time Period Ending"], r["Total Volume"], r["Site Name"]]
                for r in rows
            )
            with gzip.open(f, "wt") as h:
                h.write(s.getvalue())
    done += 1
    print(f"{n}:{done}", end=" ", flush=True)
    if done >= N:
        break
print("done", done)
