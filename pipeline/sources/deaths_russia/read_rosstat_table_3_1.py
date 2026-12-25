"""Rosstat tables 3.1 (single month) and 3.3 (from January): registered deaths from all transport accidents,
Russia, exact numbers."""

import glob
import os
import re

import pandas as pd
from read_rosstat_table_3_4a import MN, grid

# working folder with the downloaded originals
SOURCES = os.environ.get("CLOCK_LAWS_SOURCES", "data/raw/sources")

B = SOURCES + "/deaths_russia/"


def main(verbose=True):
    out = []
    for f in sorted(glob.glob(B + "raw/gks/*")):
        b = os.path.basename(f)
        if not re.search(r"t(ab)?\d*3[-_][13]\.xlsx?$", b):
            continue
        G = grid(f)
        head = " ".join(" ".join(str(c) for c in r) for r in G[:4]).lower()
        head = " ".join(head.split())
        q = re.search(r"за (.{3,40}?) ?(20\d\d)", head)
        if not q:
            print(b, "NO PERIOD", head[:150])
            continue
        y = int(q[2])
        ms = [i + 1 for i, m in enumerate(MN) if re.search(m, q[1])]
        first, last = min(ms), max(ms)
        if len(ms) == 1 and re.search("январь ?-|январь –", q[1]):
            first = 1
        hit = []
        for i, r in enumerate(G):
            s = " ".join(str(r[0]).lower().split())
            if "транспортн" in s and "дорожно" not in s:
                v = [x for x in r[1:] if isinstance(x, (int, float))]
                if not v and i + 1 < len(G):
                    v = [x for x in G[i + 1][1:] if isinstance(x, (int, float))]
                hit.append(v[:3])
        if verbose:
            print(b, y, first, last, hit)
        if len(hit) >= 1 and len(hit[0]) >= 2:
            assert hit[0][0] - hit[0][1] == hit[0][2], (b, hit)
            for o in (0, 1):
                out.append(
                    dict(
                        year=y - o,
                        first=first,
                        to_month=last,
                        deaths=hit[0][o],
                        role="own" if o == 0 else "year before",
                        file=b,
                    )
                )
    d = pd.DataFrame(out)
    d.to_csv(B + "work/rosstat_national_transport.csv", index=False)
    return d


if __name__ == "__main__":
    main()
