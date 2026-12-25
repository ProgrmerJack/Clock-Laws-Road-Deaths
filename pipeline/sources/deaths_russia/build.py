"""Russia: road deaths by month and region from the tables read before. Run after read_police_tables.py,
police_previous_year.py, read_police_charts.py, read_rosstat_reports.py, read_rosstat_table_3_4a.py,
read_rosstat_table_3_1.py and read_statbase.py."""

import os
import re

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
# working folder with the downloaded originals
SOURCES = os.environ.get("CLOCK_LAWS_SOURCES", "data/raw/sources")

B = SOURCES + "/deaths_russia/"
C = B + "work/"
U = {}
for f in [os.path.join(HERE, "archived_files.txt")]:
    for l in open(f):
        if "\t" in l:
            a, b = l.rstrip("\n").split("\t")
            U[os.path.basename(a)] = b.replace("id_/", "/")
for f in [os.path.join(HERE, "archive_index.txt")]:
    for l in open(f):
        p = l.split()
        if len(p) == 3 and p[0].isdigit():
            U[f"{re.search('free_doc/(....)', p[2])[1]}_{p[0]}_{p[2].split('/')[-1]}"] = (
                f"http://web.archive.org/web/{p[0]}/{p[2]}"
            )


def url(f):
    assert f in U, f
    return U[f]


SOC = "https://rosstat.gov.ru/compendium/document/50801"
H = "country,region,year,month,day,hour,killed,definition,source_url,how".split(",")
D7 = "killed in road crashes, police, dead within 7 days"
D30 = "killed in road crashes, police, dead within 30 days"


def dd(y):
    return D7 if y <= 2008 else D30


def row(reg, y, m, k, d, u, how="file"):
    return dict(
        country="Russia",
        region=reg,
        year=y,
        month=m,
        day="",
        hour="",
        killed=k,
        definition=d,
        source_url=u,
        how=how,
    )


# ---------- national, police, exact months
S = pd.read_csv(C + "js_national_single.csv")
order = [
    "vars_20130623.js",
    "s_20140419055459_charts_js_data.js",
    "s_20141024153855_charts_js_data.js",
    "s_20150223035756_js_data.js",
    "s_20150530163900_js_data.js",
    "s_20150826200337_charts_js_data.js",
]
J = pd.read_csv(C + "js_national_cum.csv")
S["o"] = S.file.map(order.index)
J["o"] = J.file.map(order.index)
P = pd.read_csv(C + "police_region_cumulative.csv")
P["killed"] = pd.to_numeric(P.killed, errors="coerce")
PY = pd.read_csv(C + "police_previous_year.csv")
s = S.sort_values("o").drop_duplicates(["year", "month"], keep="last").set_index(["year", "month"])
j = J.sort_values("o").drop_duplicates(["year", "month"], keep="last").set_index(["year", "month"])
cr = " (2015: with Crimea and Sevastopol)"
nat = []
for (y, m), r in s.sort_index().iterrows():
    nat.append(
        row(
            "Russia",
            y,
            m,
            int(r.killed),
            D30
            + "; single month as last printed in the charts of the traffic police"
            + (cr if y == 2015 else ""),
            url(r.file),
        )
    )
have = {(r["year"], r["month"]) for r in nat}


def add(y, m, k, f, t):
    if (y, m) not in have:
        have.add((y, m))
        nat.append(row("Russia", y, m, int(k), dd(y) + "; " + t, url(f)))


for y in range(2009, 2015):
    add(y, 1, j.loc[(y, 1)].killed, j.loc[(y, 1)].file, "January as printed in February 2015")
for y in range(2009, 2015):
    add(
        y,
        4,
        j.loc[(y, 4)].killed - j.loc[(y, 3)].killed,
        j.loc[(y, 4)].file,
        "difference of two printed totals (January-April less January-March)",
    )
    add(
        y,
        5,
        j.loc[(y, 5)].killed - j.loc[(y, 4)].killed,
        j.loc[(y, 5)].file,
        "difference of two printed totals (January-May less January-April)",
    )
# January 2013 and 2014: replace by the last printed value
for r in nat:
    if (r["year"], r["month"]) in ((2013, 1), (2014, 1)):
        q = j.loc[(r["year"], 1)]
        r.update(killed=int(q.killed), source_url=url(q.file))
f12 = PY[(PY.year == 2012) & (PY.to_month == 2) & (~PY.region.isin(["RUSSIA", "SPB+LEN"]))]
c2 = int(f12.low.sum())
assert c2 == f12.high.sum()
j12 = int(j.loc[(2012, 1)].killed)
m12 = int(j.loc[(2012, 3)].killed)
add(
    2012,
    2,
    c2 - j12,
    f12.file.iloc[0],
    "January-February of 82 regions computed from the 2013 table (killed and % change, every value unique), less January",
)
add(2012, 3, m12 - c2, j.loc[(2012, 3)].file, "January-March less January-February")
nat = pd.DataFrame(nat)
# first printed totals of 2011 (published about two weeks after the month): the only exact months for June to
# September 2011
fp = (
    P[(P.region == "RUSSIA") & (P.year == 2011) & (P.to_month < 12)]
    .sort_values("file")
    .drop_duplicates("to_month")
    .set_index("to_month")
)
prev = 0
ex = []
for m in range(1, 10):
    ex.append(
        row(
            "Russia",
            2011,
            m,
            int(fp.loc[m].killed - prev),
            D30
            + "; FIRST PRINTING, difference of two running totals; about 1-5 % below the final value in the latest month",
            url(fp.loc[m].file),
        )
    )
    prev = fp.loc[m].killed
# ---------- national, police, rounded to hundreds, every month (Rosstat's monthly report)
R = pd.read_csv(C + "rosstat_reports_cum.csv")
ro = []


def rounded(col, shift, txt):
    T = {(int(r.year) - shift, int(r.to_month)): r for r in R.itertuples() if not np.isnan(getattr(r, col))}
    for (y, m), r in sorted(T.items()):
        a = getattr(r, col)
        b = 0 if m == 1 else (getattr(T[(y, m - 1)], col) if (y, m - 1) in T else None)
        if b is None:
            continue
        ro.append(
            row(
                "Russia",
                y,
                m,
                int(round((a - b) * 1000 / 100) * 100),
                (D7 if (y <= 2008 or (y == 2009 and shift == 0)) else D30)
                + f"; {txt}; ROUNDED: difference of two running totals printed in thousands with one decimal, error up to 100",
                SOC,
            )
        )


rounded("killed_k_prev", 1, "as printed one year later")
rounded("killed_k", 0, "first printing")
ro = pd.DataFrame(ro)
N = pd.concat([nat, pd.DataFrame(ex), ro])[H]
N.to_csv(B + "russia_national_police_month.csv", index=False)
# ---------- national, registered deaths from transport accidents
T = pd.read_csv(C + "rosstat_national_transport.csv")
Q = pd.read_csv(C + "rosstat_region_cum.csv")
q = Q[(Q.region == "RUSSIA") & (Q.kind == "transport")]
cum = {}
one = {}
for r in pd.concat([T, q]).itertuples():
    k = (r.year, r.to_month)
    tgt = one if (r.first == r.to_month and r.to_month != 1) else cum
    if k in tgt and tgt[k][0] != r.deaths and not (r.role == "own" and tgt[k][2] != "own"):
        if r.role == "own":
            raise SystemExit(("conflict", k, tgt[k], r))
        continue
    if k not in tgt or (r.role == "own" and tgt[k][2] != "own"):
        tgt[k] = (r.deaths, r.file, r.role)
q4 = [
    (2008, 6, 14490, "edn"),
    (2009, 3, 5786, "edn"),
    (2009, 6, 12334, "edn"),
    (2010, 3, 4811, "edn"),
    (2010, 6, 10844, "edn"),
    (2011, 3, 4850, "edn"),
    (2011, 6, 10990, "edn"),
    (2012, 3, 5062, "edn"),
    (2012, 6, 11572, "edn"),
    (2012, 9, 21023, "edn"),
    (2013, 6, 11242, "edn"),
    (2014, 3, 5336, "edn"),
    (2014, 6, 11870, "edn"),
    (2014, 9, 20909, "edn"),
    (2015, 3, 4935, "edn"),
    (2015, 6, 10518, "edn"),
    (2015, 9, 17707, "edn"),
]
for y, m, k, _ in q4:
    cum.setdefault((y, m), (k, "edn", "own"))
ch = True
own = True
while (
    ch or own
):  # a single month links the running totals before and after it; months of the same vintage first
    if not ch:
        own = False
    ch = False
    for (y, m), (k, f, role) in one.items():
        if own and role != "own":
            continue
        A, Bf = cum.get((y, m)), cum.get((y, m - 1))
        near = A if (A and not Bf) else (Bf if (Bf and not A) else None)
        if near is not None and near[2].replace("link ", "") != role:
            continue  # never join two vintages
        if (y, m) in cum and m > 1 and (y, m - 1) not in cum:
            cum[(y, m - 1)] = (cum[(y, m)][0] - k, f, "link " + cum[(y, m)][2].replace("link ", ""))
            ch = True
        if (y, m - 1) in cum and (y, m) not in cum:
            cum[(y, m)] = (cum[(y, m - 1)][0] + k, f, "link " + cum[(y, m - 1)][2].replace("link ", ""))
            ch = True
EDN = "https://rosstat.gov.ru/compendium/document/13269"
CU = pd.DataFrame(
    [
        dict(
            year=y,
            to_month=m,
            deaths=int(v[0]),
            how="file"
            if not v[2].startswith("link")
            else "file, running total linked by a printed single month",
            vintage={"own": "first printing", "year before": "as of one year later"}[
                v[2].replace("link ", "")
            ],
            definition="deaths from ALL transport accidents, by month of registration, statistics office",
            source_url=EDN if v[1] == "edn" else url(v[1]),
        )
        for (y, m), v in sorted(cum.items())
    ]
)
CU.to_csv(B + "russia_national_transport_deaths_since_january.csv", index=False)
tr = []
bad = []
DT = "deaths from ALL transport accidents, registered in the month (month of registration, not of death), running figures of the statistics office"
for y in range(2008, 2016):
    for m in range(1, 13):
        a = cum.get((y, m))
        b = (0,) * 3 if m == 1 else cum.get((y, m - 1))
        o = one.get((y, m))
        same = a and b and (m == 1 or a[2].replace("link ", "") == b[2].replace("link ", ""))
        if same:
            v = a[0] - b[0]
            f = a[1]
            if o and o[0] != v:
                bad.append((y, m, o[0], v))
            if o:
                v = o[0]
                f = o[1]
            tr.append(row("Russia", y, m, int(v), DT, EDN if f == "edn" else url(f)))
        elif o:
            tr.append(row("Russia", y, m, int(o[0]), DT, url(o[1])))
tr = pd.DataFrame(tr)
tr[H].to_csv(B + "russia_national_transport_deaths_month.csv", index=False)
# ---------- regions: every printed total since January, and the blocks between them
E = []
P1 = (
    P[~P.region.isin(["SPB+LEN", "RUSSIA"])]
    .sort_values("file")
    .drop_duplicates(["region", "year", "to_month", "ts"], keep="last")
)
ALL = sorted(set(P.region) - {"RUSSIA", "SPB+LEN"})
for r in P1.itertuples():
    k = r.killed
    if np.isnan(k):
        if r.region != "Chukotka":
            continue
        k = 0  # blank in print; the other regions already add up to the national figure
    v = "first printing"
    if r.year in (2009,) and r.to_month == 12:
        v = "7-day count" if r.file.endswith(".pdf") else "30-day count"
    E.append(("police", r.region, r.year, r.to_month, int(k), v, r.file, "file"))
for r in PY[(PY.n == 1)].itertuples():
    if r.region in ("RUSSIA", "SPB+LEN"):
        continue
    E.append(
        (
            "police",
            r.region,
            r.year,
            r.to_month,
            int(r.low),
            "as of one year later",
            r.file,
            "file, computed from killed and % change (unique whole number)",
        )
    )
# regions without a unique whole number: fixed by the exact national total of the same date
ex = lambda y, m: int(nat[(nat.year == y) & (nat.month <= m)].killed.sum())
NATX = {
    (2012, 1): int(j.loc[(2012, 1)].killed),
    (2012, 3): int(j.loc[(2012, 3)].killed),
    (2012, 2): c2,
    (2013, 10): int(j.loc[(2013, 9)].killed + s.loc[(2013, 10)].killed),
    (2013, 11): int(j.loc[(2013, 9)].killed + s.loc[(2013, 10)].killed + s.loc[(2013, 11)].killed),
}
for (y, m), N0 in NATX.items():
    g = PY[
        (PY.year == y) & (PY.to_month == m) & ~PY.region.isin(["RUSSIA", "SPB+LEN", "Crimea", "Sevastopol"])
    ]
    miss = g[g.n != 1]
    rest = N0 - int(g[g.n == 1].low.sum())
    if rest == 0:
        vals = [0] * len(miss)
    else:
        assert len(miss[miss.n > 1]) == 1, (y, m, miss)
        vals = [rest if n > 1 else 0 for n in miss.n]
    for r, v in zip(miss.itertuples(), vals):
        assert (r.n == 0 and v == 0) or r.low <= v <= r.high, (y, m, r, v)
        print("filled", y, m, r.region, v, (r.low, r.high))
        E.append(
            (
                "police",
                r.region,
                y,
                m,
                v,
                "as of one year later",
                r.file,
                "file, exact national total less all other regions",
            )
        )
W = pd.read_csv(C + "js_region.csv")
for r in W[W.kind == "cumulative"].drop_duplicates(["region", "year", "month", "file"]).itertuples():
    E.append(("police", r.region, r.year, r.month, int(r.killed), "first printing", r.file, "file"))
# the statistics office counts Nenets inside Arkhangelsk and the two districts inside Tyumen; the police do
# not: subtract
Q = Q.drop_duplicates(["region", "year", "to_month", "kind", "file"]).copy()
key = ["year", "to_month", "kind", "file"]
for big, small in (("Arkhangelsk", ["Nenets"]), ("Tyumen", ["Khanty-Mansi", "Yamalo-Nenets"])):
    z = Q[Q.region.isin(small)].groupby(key).deaths.sum()
    i = Q.region == big
    Q.loc[i, "deaths"] = [
        v - z.get(k, 0) for v, k in zip(Q[i].deaths, Q[i][key].itertuples(index=False, name=None))
    ]
for r in Q[Q.region != "RUSSIA"].itertuples():
    E.append(
        (
            r.kind,
            r.region,
            r.year,
            r.to_month,
            int(r.deaths),
            "first printing" if r.role == "own" else "as of one year later",
            r.file,
            "file",
        )
    )
E = pd.DataFrame(E, columns="series region year to_month killed vintage file how".split())
# regions merged between December 2005 and March 2008 are given in the later borders: sum of the parts of the
# same table
PART = {
    "Chita Oblast": "Zabaykalsky",
    "Aginsky (later Zabaykalsky)": "Zabaykalsky",
    "Ust-Orda (later Irkutsk)": "Irkutsk",
    "Evenk": "Krasnoyarsk",
    "Taimyr": "Krasnoyarsk",
    "Koryak": "Kamchatka",
    "Komi-Permyak": "Perm",
}
E = E[E.year >= 2004]
old = (E.series == "police") & (E.year <= 2007)
hit = old & (E.region.isin(PART) | E.region.isin(PART.values()))
G = E[hit & (E.vintage != "as of one year later")].copy()
G["part"] = G.region.isin(PART)
G["region"] = G.region.replace(PART)
G = G[
    ~((G.year <= 2006) & G.file.str.endswith(".pdf"))
]  # the PDF versions leave cells of the smallest districts blank
G = G.groupby(["series", "region", "year", "to_month", "vintage", "file"], as_index=False).agg(
    killed=("killed", "sum"), k=("part", "sum"), n=("part", "size")
)
G["how"] = ["file, sum of the parts later merged" if k else "file" for k in G.k]
E = pd.concat([E[~hit], G[E.columns]], ignore_index=True)
E["source_url"] = E.file.map(url)
DEF = {
    "police": None,
    "transport": "deaths from all transport accidents, by month of registration, statistics office",
    "road": "deaths from road accidents (incompletely coded, use only within one year pair), by month of registration, statistics office",
}
E["definition"] = [
    DEF[s] or (D7 if (y <= 2008 or v == "7-day count") else D30)
    for s, y, v in zip(E.series, E.year, E.vintage)
]
E = E.sort_values(["series", "region", "year", "to_month", "file"]).drop_duplicates(
    ["series", "region", "year", "to_month", "killed", "vintage"]
)
E = E[~E.file.str.startswith("x_")]
E.drop(columns="file").to_csv(B + "russia_region_since_january.csv", index=False)
# years, header as asked
yr = E[(E.series == "police") & (E.to_month == 12) & (E.vintage != "7-day count")].copy()
yr["p"] = yr.vintage.map({"30-day count": 0, "first printing": 0, "as of one year later": 1})
yr = yr.sort_values("p").drop_duplicates(["region", "year"])
Y = pd.DataFrame(
    [
        row(r.region, r.year, "", r.killed, r.definition + "; whole year", r.source_url, r.how)
        for r in yr.sort_values(["region", "year"]).itertuples()
    ]
)[H]
Y.to_csv(B + "russia_region_police_year.csv", index=False)
# single months by region: only differences of two totals of the same vintage and kind, one month apart; and
# months printed as such
mo = []
for (se, rg, y, v), g in E[E.series != "road"].groupby(["series", "region", "year", "vintage"]):
    t = g.drop_duplicates("to_month", keep="last").set_index("to_month")
    for m in t.index:
        if m == 1:
            mo.append(row(rg, y, 1, int(t.killed[1]), t.definition[1] + "; " + v, t.source_url[1], t.how[1]))
        elif m - 1 in t.index:
            mo.append(
                row(
                    rg,
                    y,
                    m,
                    int(t.killed[m] - t.killed[m - 1]),
                    t.definition[m] + "; " + v + "; difference of two running totals",
                    t.source_url[m],
                    t.how[m],
                )
            )
for r in W[W.kind == "single"].drop_duplicates(["region", "year", "month"]).itertuples():
    mo.append(row(r.region, r.year, r.month, int(r.killed), D30 + "; printed as a single month", url(r.file)))
M = pd.DataFrame(mo)
M["pr"] = M.definition.str.contains("printed as a single month")
po = M.definition.str.startswith("killed")
prelim = po & ~M.definition.str.contains("one year later")
M = pd.concat(
    [M[~prelim], M[prelim].sort_values("pr").drop_duplicates(["region", "year", "month"], keep="last")]
)  # a month printed as such replaces the difference
M = M[H].sort_values(["region", "definition", "year", "month"])
M.to_csv(B + "russia_region_month.csv", index=False)
# national totals since January, exact
Z = [
    dict(
        year=r.year,
        to_month=r.month,
        killed=int(r.killed),
        vintage="chart of the traffic police, " + re.search(r"20\d{6}", r.file)[0],
        definition=dd(r.year),
        source_url=url(r.file),
    )
    for r in J.itertuples()
]
Z += [
    dict(
        year=r.year,
        to_month=r.to_month,
        killed=int(r.killed),
        vintage="7-day count"
        if (r.year == 2009 and r.file.endswith(".pdf"))
        else "table of the traffic police, " + r.file[2:10],
        definition=D7 if (r.year <= 2008 or (r.year == 2009 and r.file.endswith(".pdf"))) else D30,
        source_url=url(r.file),
    )
    for r in P[(P.region == "RUSSIA")].itertuples()
]
Z = pd.DataFrame(Z).drop_duplicates(["year", "to_month", "killed"]).sort_values(["year", "to_month"])
Z.to_csv(B + "russia_national_since_january.csv", index=False)
if __name__ == "__main__":
    print(M[M.killed < 0].to_string())
    print(W[W.region.isin(["Crimea", "Sevastopol"])].to_string())
    print(Z[["year", "to_month", "killed", "vintage"]].to_string())
    p = nat.pivot(index="year", columns="month", values="killed")
    p["sum"] = p.sum(axis=1, min_count=12)
    print(p.to_string())
    print(
        "official",
        {
            y: int(P[(P.region == "RUSSIA") & (P.year == y) & (P.to_month == 12)].killed.max())
            for y in range(2004, 2015)
            if y != 2013
        },
    )
    for t in ("one year later", "first printing"):
        z = ro[ro.definition.str.contains(t)].pivot(index="year", columns="month", values="killed")
        z["sum"] = z.sum(axis=1)
        print(t)
        print(z.to_string())
    z = tr.pivot(index="year", columns="month", values="killed")
    z["sum"] = z.sum(axis=1)
    print("transport")
    print(z.to_string())
    print("month printed vs difference", bad)
    sb = pd.read_csv(C + "statbase_region_year.csv").merge(
        Y[["region", "year", "killed"]], on=["region", "year"], suffixes=("_sb", "")
    )
    sb["d"] = sb.killed - sb.killed_sb
    print("check against statbase.ru: n", len(sb), "equal", (sb.d == 0).sum(), sb[sb.d != 0].to_string())
    print(Y.groupby("year").killed.agg(["sum", "size"]))
    print((M.killed < 0).sum(), "negative region-months")
    print(
        M.groupby([M.definition.str[:46], "year", "month"])
        .agg(n=("killed", "size"), s=("killed", "sum"))
        .to_string()
    )
