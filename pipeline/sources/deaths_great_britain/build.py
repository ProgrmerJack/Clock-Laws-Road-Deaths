"""Great Britain: road deaths by month, 1962-1985, from the typed tables and the police records, and deaths
from motor vehicle accidents in England and Wales, 1958-1973. Stops if a printed row sum does not hold."""

import csv
import glob
import os
import re

import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
# working folder with the downloaded originals
SOURCES = os.environ.get("CLOCK_LAWS_SOURCES", "data/raw/sources")
HOME = SOURCES + "/deaths_great_britain/"

rows = []
iss = None
for l in open(os.path.join(HERE, "typed_month_tables.txt")):
    l = l.strip()
    if not l or l[0] == "#":
        continue
    if l[0] == "@":
        iss = l[1:]
        continue
    y, m, a, k, s, sl = map(int, l.split())
    assert k + s + sl == a, (y, m)
    rows.append((iss, y, m, a, k, s, sl))


def item(i):
    return ("sim_" if int(i[:4]) >= 1976 else "") + "monthly-digest-of-statistics_" + i


leaf = {
    i: re.search(r"_n(\d+)\.jpg", glob.glob(HOME + f"raw/img/{item(i)}_n*.jpg")[0]).group(1)
    for i in {r[0] for r in rows}
}
url = lambda i: f"https://archive.org/details/{item(i)}/page/n{leaf[i]}"
H = "country,region,year,month,day,hour,killed,definition,source_url,how".split(",")
D = "people killed in road accidents reported to the police (death within 30 days), by month of accident; Monthly Digest of Statistics, table Road casualties in Great Britain"
D2 = "people killed in road accidents reported to the police (death within 30 days), by date of accident; STATS19 collision and casualty records, counted"
w = csv.writer(open(HOME + "great_britain_road_killed_monthly_1962_1985.csv", "w", newline=""))
w.writerow(H)
for i, y, m, a, k, s, sl in rows:
    w.writerow(["Great Britain", "", y, m, "", "", k, D, url(i), "typed"])
g = pd.read_parquet("data/derived/great_britain.parquet", columns=["d", "dead"])
g = g[(g.d >= "1979-01-01") & (g.d < "1986-01-01")]
t = g.groupby([g.d.dt.year, g.d.dt.month]).dead.sum()
# Digest, November 1980 issue, 1979 months (typed) must equal the records
dg = [405, 377, 490, 490, 506, 452, 538, 557, 603, 591, 652, 691]
assert [int(t[(1979, m)]) for m in range(1, 13)] == dg and sum(dg) == 6352
for (y, m), k in t.items():
    w.writerow(
        [
            "Great Britain",
            "",
            y,
            m,
            "",
            "",
            int(k),
            D2,
            "https://data.dft.gov.uk/road-accidents-safety-data/dft-road-casualty-statistics-collision-1979-latest-published-year.csv",
            "file",
        ]
    )
w = csv.writer(open(HOME + "great_britain_casualties_by_severity_monthly_1962_1978.csv", "w", newline=""))
w.writerow("year,month,all_casualties,killed,seriously_injured,slightly_injured,source_url,how".split(","))
for i, y, m, a, k, s, sl in rows:
    w.writerow([y, m, a, k, s, sl, url(i), "typed"])
y = None
X = {}
for l in open(os.path.join(HERE, "typed_registrar_general.txt")):
    p = l.split()
    if not p or p[0] == "#":
        continue
    if p[0].isdigit():
        y = int(p[0])
        X[y] = dict(id=p[1], n=p[2])
    else:
        X[y][p[0]] = p[1:]
for name, (A, B), y0, txt in (
    (
        "england_wales_motor_vehicle_deaths_monthly_1958_1973.csv",
        ("M", "F"),
        1958,
        "deaths from motor vehicle traffic accidents by month of DEATH, death certificates, registered by 31 March of the next year only; ",
    ),
    (
        "england_wales_pedestrian_deaths_monthly_1968_1973.csv",
        ("PM", "PF"),
        1968,
        "deaths of people on foot hit by a motor vehicle by month of DEATH, death certificates, registered by 31 March of the next year only; ",
    ),
):
    w = csv.writer(open(HOME + name, "w", newline=""))
    w.writerow(H)
    for y, v in X.items():
        if y < y0:
            continue
        icd = ("ICD-7 E810-E825" if y < 1968 else "ICD-8 E810-E819") if A == "M" else "ICD-8 E814"
        for m in range(12):
            if v[A][m] == "x":
                continue
            w.writerow(
                [
                    "Great Britain",
                    "England and Wales",
                    y,
                    m + 1,
                    "",
                    "",
                    int(v[A][m]) + int(v[B][m]),
                    txt + icd,
                    f"https://archive.org/details/{v['id']}/page/n{v['n']}",
                    "typed",
                ]
            )
