"""Rome: the ten monthly files that the first fetch did not read (server error or other column names)."""

import json
import os
import time
import urllib.request

# working folder with the downloaded originals
SOURCES = os.environ.get("CLOCK_LAWS_SOURCES", "data/raw/sources")

R = SOURCES + "/belgium_israel_italy_portugal_spain/raw/it/"
os.makedirs(R + "late", exist_ok=True)
L = json.load(open(R + "roma_csv.json"))
lg = json.load(open(R + "roma_log.json"))
bad = {(x[0], x[1]) for x in lg if len(x) < 6}
for i, (y, n, u) in enumerate(L):
    if (y, n) not in bad:
        continue
    f = R + f"late/{y}_{i:03d}.csv"
    if os.path.exists(f):
        continue
    try:
        b = urllib.request.urlopen(
            urllib.request.Request(u, headers={"User-Agent": "research-script"}), timeout=60
        ).read()
        open(f, "wb").write(b)
        print(y, n, len(b), b[:260], u[-60:], flush=True)
    except Exception as e:
        print(y, n, "ERR", e, u, flush=True)
    time.sleep(1.5)
