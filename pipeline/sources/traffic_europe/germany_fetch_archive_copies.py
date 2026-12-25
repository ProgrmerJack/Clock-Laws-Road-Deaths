"""Germany: hourly files of BASt automatic counters from the Internet Archive, stations archived for every
year 2012-2015, random order (seed 1); then 2011 and 2010"""

import collections
import os
import random
import re
import time
import urllib.request
import zipfile

# working folder with the downloaded originals
SOURCES = os.environ.get("CLOCK_LAWS_SOURCES", "data/raw/sources")

B = SOURCES + "/traffic_europe/raw/"
O = B + "de/"
os.makedirs(O, exist_ok=True)
S = collections.defaultdict(dict)
for l in open(B + "meta/cdx_bast_videos.txt"):
    a = l.split()
    m = re.search(r"/videos/(\d{4})/zst(\d+)\.zip$", a[1])
    if m and a[3] == "200" and a[2] == "application/zip":
        S[m[2]][int(m[1])] = a[0]
Y = range(2010, 2016)
ST = sorted((s for s in S if all(y in S[s] for y in range(2012, 2016))), key=int)
random.Random(1).shuffle(ST)
todo = [(s, y) for s in ST for y in range(2012, 2016)] + [
    (s, y) for s in ST for y in (2011, 2010) if y in S[s]
]
print(len(ST), "stations", len(todo), "files", flush=True)
fail = 0
n = 0
for s, y in todo:
    f = f"{O}zst{s}_{y}.zip"
    if os.path.exists(f):
        continue
    u = f"https://web.archive.org/web/{S[s][y]}id_/https://www.bast.de/videos/{y}/zst{s}.zip"
    for t in range(6):
        try:
            b = urllib.request.urlopen(
                urllib.request.Request(u, headers={"User-Agent": "research-script"}), timeout=80
            ).read(4_000_000)
            open(f + ".part", "wb").write(b)
            assert zipfile.ZipFile(f + ".part").testzip() is None
            os.rename(f + ".part", f)
            n += 1
            break
        except Exception as e:
            print(s, y, t, repr(e)[:120], flush=True)
            time.sleep(300)
    else:
        fail += 1
        if fail >= 5:
            print("STOP: five files failed")
            break
    if n % 50 == 0:
        print(n, end=" ", flush=True)
    time.sleep(17)
print("done", n, "failed", fail)
