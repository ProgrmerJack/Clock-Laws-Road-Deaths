"""Rosstat monthly report: table 'Number of accidents, killed and injured on transport' (police figures,
thousands, one decimal, cumulative from January). The period is read from the heading of the table, not from
the file number."""

import glob
import os
import re

import pandas as pd

# working folder with the downloaded originals
SOURCES = os.environ.get("CLOCK_LAWS_SOURCES", "data/raw/sources")

B = SOURCES + "/deaths_russia/"
MN = [
    "январ",
    "феврал",
    "март",
    "апрел",
    "ма[йея]",
    "июн",
    "июл",
    "август",
    "сентябр",
    "октябр",
    "ноябр",
    "декабр",
]


def period(s, y, mo):
    """last heading before the row: (year, last month)"""
    c = [(m.start(), 12, m[0]) for m in re.finditer(r"(?:в|за)\s+20\d\d\s*(?:году|г\.)", s)]
    c += [(m.start(), 3, m[0]) for m in re.finditer(r"в\s+I\s+квартале", s)] + [
        (m.start(), 6, m[0]) for m in re.finditer(r"в\s+I\s+полугодии", s)
    ]
    for m in re.finditer(r"в\s+январе(?:\s*-\s*([а-я]+))?", s, re.I):
        k = 1 if not m[1] else next((i + 1 for i, p in enumerate(MN) if re.match(p, m[1])), None)
        if k:
            c.append((m.start(), k, m[0]))
    return max(c) if c else None


rows = []
for f in sorted(glob.glob(B + "raw/ros/soctxt/*.txt")):
    b = os.path.basename(f)[:-4]
    m = re.match(r"(\d{4})_doc(\d\d)", b)
    y, mo = int(m[1]), int(m[2])
    t = open(f, encoding="utf8").read()
    H = []
    for q in re.finditer(
        r"и\s+улицах,?\s*тыс[а-я.]*\s*(?:\d\))?\s+([\d,]+)\s+([\d,]+)\s+([\d,]+)\s+([\d,]+)\s+([\d,]+)\s+([\d,]+)",
        t,
    ):
        i = t.rfind("ПОГИБШИХ", 0, q.start())
        s = t[i : q.start()] if 0 < q.start() - i < 2500 else t[max(0, q.start() - 900) : q.start()]
        H.append(
            ([float(x.replace(",", ".")) for x in q.groups()], period(s, y, mo), " ".join(s.split())[:90])
        )
    if not H:
        rows.append(dict(file=b))
        continue
    k, p, s = H[0]
    if len({tuple(h[0]) for h in H}) > 1:
        print("several", b, H)
    if p is None:  # yearly table: the heading names no months
        assert mo in (1, 12), (b, s)
        p = (0, 12, "year")
    last = p[1]
    yy = y - 1 if (last == 12 and mo == 1) else y
    rows.append(
        dict(
            file=b,
            year=yy,
            to_month=last,
            killed_k=k[2],
            killed_k_prev=k[3],
            crashes_k=k[0],
            heading=p[2],
            lag=(mo - last) % 12,
        )
    )
d = pd.DataFrame(rows)
d[d.killed_k.isna()].file.to_list() and print("no table", d[d.killed_k.isna()].file.to_list())
d = d[d.killed_k.notna()].astype(dict(year=int, to_month=int, lag=int))
for c in ("killed_k", "killed_k_prev"):
    d.loc[d[c] > 1000, c] = d.loc[d[c] > 1000, c] / 1000
print("double periods", d[d.duplicated(["year", "to_month"], keep=False)].to_string())
# two issues print the two years in exchanged columns; proof: exact crash totals of the police, January-May
# 2010 63,579 and 2013 63,761
for b in ("2011_doc05", "2014_doc06"):
    i = d.file == b
    d.loc[i, ["killed_k", "killed_k_prev"]] = d.loc[i, ["killed_k_prev", "killed_k"]].values
    d.loc[i, "heading"] += " (columns exchanged in print, corrected)"
d = d.drop_duplicates(["year", "to_month"]).sort_values(["year", "to_month"])
d.to_csv(B + "work/rosstat_reports_cum.csv", index=False)
if __name__ == "__main__":
    if os.path.exists(B + "russia_national_since_january.csv"):
        Z = pd.read_csv(B + "russia_national_since_january.csv")
        Z = Z[~Z.vintage.str.contains("7-day")]
        e = d.assign(year=d.year - 1).merge(Z, on=["year", "to_month"])
        e["diff"] = e.killed_k_prev * 1000 - e.killed
        e = e.sort_values("diff", key=abs).drop_duplicates(["year", "to_month"])  # nearest printing
        print(
            "exact against rounded, one year later: n", len(e), "within 50:", (e["diff"].abs() <= 50.5).sum()
        )
        print(
            e[e["diff"].abs() > 50.5][["year", "to_month", "killed", "killed_k_prev", "vintage"]].to_string()
        )
        f = d.merge(Z, on=["year", "to_month"])
        f["diff"] = f.killed_k * 1000 - f.killed
        f = f.sort_values("diff", key=abs).drop_duplicates(["year", "to_month"])
        print("first printing: n", len(f), "within 50:", (f["diff"].abs() <= 50.5).sum())
        print(f[f["diff"].abs() > 50.5][["year", "to_month", "killed", "killed_k", "vintage"]].to_string())
    print(d.groupby("year").lag.unique())
    print(d.pivot(index="year", columns="to_month", values="killed_k").to_string())
    print(d.pivot(index="year", columns="to_month", values="killed_k_prev").to_string())
