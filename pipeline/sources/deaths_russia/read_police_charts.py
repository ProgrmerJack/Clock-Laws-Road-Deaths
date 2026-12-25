"""Chart files of the traffic police: national single months, cumulative values for seven years, deaths by
region."""

import glob
import json
import os
import re

import pandas as pd
from read_police_tables import canon

# working folder with the downloaded originals
SOURCES = os.environ.get("CLOCK_LAWS_SOURCES", "data/raw/sources")

B = SOURCES + "/deaths_russia/"
G = B + "raw/gibdd/"
M = {m: i + 1 for i, m in enumerate("янв фев мар апр май июн июл авг сен окт ноя дек".split())}
FM = {
    m: i + 1
    for i, m in enumerate(
        "январь февраль март апрель май июнь июль август сентябрь октябрь ноябрь декабрь".split()
    )
}
single = []
cum = []
reg = []


def lab(c):
    a = c.split()
    return M[a[0][:3].lower()], int(a[1])


def ser(cats, kil, cr, f):
    L = [lab(c) for c in cats]
    kind = "cum" if len({m for m, _ in L}) == 1 else "single"
    for (m, y), k, d in zip(L, kil, cr):
        (cum if kind == "cum" else single).append(dict(year=y, month=m, killed=k, crashes=d, file=f))


for f in sorted(glob.glob(G + "*data.js") + glob.glob(G + "vars*.js")):
    b = os.path.basename(f)
    t = open(f, encoding="utf-8-sig").read()
    if b.startswith("vars"):
        P = re.split(r"\noptions\[(\d+)\] = ", "\n" + t)
        for i in range(1, len(P), 2):
            d = json.loads(P[i + 1].strip().rstrip(";").strip())
            S = {
                s["name"]: [x.get("y") if isinstance(x, dict) else x for x in s["data"]] for s in d["series"]
            }
            if "ДТП, всего" in S:
                ax = d["xAxis"]
                ax = ax[0] if isinstance(ax, list) else ax
                ser(ax["categories"], S["Погибло, всего"], S["ДТП, всего"], b)
        continue
    for m in re.finditer(r"data\[(\d+)\] ?=(.*?)(?=\n//|\ndata\[|\Z)", t, re.S):
        s = m[2].strip().rstrip(";").strip()
        if '"series"' in s and (
            "Количество ДТП с пострадавшими" in s or "Динамика основных показателей" in s
        ):
            n = {a: json.loads(v) for a, v in re.findall(r'"name":"([^"]+)", *"data":(\[[^\]]*\])', s)}
            cats = json.loads(re.search(r'"categories" *: *(\[[^\]]*\])', s)[1])
            ser(cats, n["Погибло"], n["ДТП"], b)
        q = re.search(r'"indicatorName" *: *"(Число погибших в ДТП за [^"]*)"', s)
        if q:
            reg.append((b, int(m[1]), q[1], re.findall(r'"Name" *: *"([^"]*)", *"Value" *: *"([^"]*)"', s)))
S = pd.DataFrame(single)
C = pd.DataFrame(cum)
if __name__ == "__main__":
    print(S.pivot_table(index=["year", "month"], columns="file", values="killed").to_string())
    print(C.pivot_table(index=["month", "year"], columns="file", values="killed").to_string())
rows = []
seen = set()
for b, i, name, v in reg:
    if (b, name) in seen:
        continue  # the first map of each title is 'all crashes'; the next ones are sub-groups
    seen.add((b, name))
    w = name.split("за ")[1]
    mm = re.findall("|".join(FM), w)
    y = int(re.search(r"20\d\d", w)[0])
    cumul = "-" in w
    s = 0
    for n, x in v:
        c = canon(n)
        s += int(x)
        if c is None:
            print("??", n)
        rows.append(
            dict(
                region=c,
                year=y,
                month=FM[mm[-1]],
                kind="cumulative" if cumul or FM[mm[-1]] == 1 else "single",
                killed=int(x),
                file=b,
            )
        )
    if __name__ == "__main__":
        print(b, i, name, len(v), "sum", s)
R = pd.DataFrame(rows)
S.to_csv(B + "work/js_national_single.csv", index=False)
C.to_csv(B + "work/js_national_cum.csv", index=False)
R.to_csv(B + "work/js_region.csv", index=False)
