"""Israel: persons killed or severely hurt, 2013-2025, from the public safety-data query of the ANYWAY project
(Central Bureau of Statistics files)."""

import gzip
import json
import os
import sys
import time
import urllib.request

# working folder with the downloaded originals
SOURCES = os.environ.get("CLOCK_LAWS_SOURCES", "data/raw/sources")

R = SOURCES + "/belgium_israel_italy_portugal_spain/raw/il/"


def get(q):
    time.sleep(1.1)
    r = urllib.request.Request(
        "https://www.anyway.co.il/involved?" + q,
        headers={"User-Agent": "research-script", "Accept-Encoding": "gzip"},
    )
    b = urllib.request.urlopen(r, timeout=80).read()
    b = gzip.decompress(b) if b[:2] == b"\x1f\x8b" else b
    return json.loads(b)


def codes(y, target):  # the code differs by year: look for the values that hold rows
    def cnt(v):
        return get(
            f"sy={y}&ey={y}&count&" + "&".join(f"sev={i}" for i in v) + ("&sev=999999" if len(v) == 1 else "")
        )["count"]

    def find(lo, hi, n):
        if n == 0:
            return {}
        if lo == hi:
            return {lo: n}
        m = (lo + hi) // 2
        a = cnt(range(lo, m + 1))
        r = find(lo, m, a)
        r.update(find(m + 1, hi, n - a))
        return r

    out = {}
    for lo in range(1, target, 400):
        out.update(find(lo, lo + 399, cnt(range(lo, lo + 400))))
    return out


if __name__ == "__main__":
    print(codes(2022, int(sys.argv[1])))


def all_rows():
    with gzip.open(R + "killed_severe.jsonl.gz", "wt") as f:
        for y in range(2013, 2026):
            s = "sev=1&sev=2" if y < 2015 else "sev=111&sev=1194"
            p = n = 0
            while True:
                d = get(f"sy={y}&ey={y}&{s}&page_number={p}&page_size=4000")["data"]
                n += len(d)
                p += 1
                for r in d:
                    f.write(json.dumps(r, ensure_ascii=False) + "\n")
                if len(d) < 4000:
                    break
            print(y, n, flush=True)
