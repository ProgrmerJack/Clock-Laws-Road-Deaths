"""Portugal: from listing_checked.parquet (portugal_read_lists.py) to portugal.parquet, one row a crash;
deaths within 30 days joined from the second list."""

import collections
import json
import os
import re
import unicodedata
import urllib.parse

import numpy as np
import pandas as pd

# working folder with the downloaded originals
SOURCES = os.environ.get("CLOCK_LAWS_SOURCES", "data/raw/sources")

O = SOURCES + "/belgium_israel_italy_portugal_spain/"
P = O + "raw/pt/"
asc = lambda s: (
    unicodedata.normalize("NFKD", unicodedata.normalize("NFC", s)).encode("ascii", "ignore").decode()
)
nrm = lambda s: re.sub(r"[^a-z]", "", asc(s).lower())
a = pd.read_parquet(P + "listing_checked.parquet")
c = pd.read_csv(O + "recheck/portugal_table_check.csv")
a["mk"] = a.municipality.map(nrm).str[-5:]
x = a[a.window == 24].reset_index(drop=True)
z = a[a.window == 30].reset_index(drop=True)
badl = {(r.d, r.y, r.w) for r in c.itertuples() if (r.mon_dead + r.mon_sev > 4) or (r.hr_dead + r.hr_sev > 4)}
print("lists whose dates or hours contradict their own tables", badl)
z = z[~pd.Series([(d, y, 30) in badl for d, y in zip(z.district, z.year)], index=z.index)].reset_index(
    drop=True
)
have30 = set(zip(z.district, z.year))
used = set()
K = collections.defaultdict(list)
for i, r in enumerate(x.itertuples()):
    K[(r.district, r.date, r.minute)].append(i)
k30 = np.full(len(x), np.nan)
extra = []
how = collections.Counter()
for r in z.itertuples():
    cand = [i for i in K.get((r.district, r.date, r.minute), []) if i not in used]
    if r.year == 2010:  # list of changes only: a = dead on the way, b = dead in 30 days
        cand = [i for i in cand if x.a[i] == r.a]
        dead = r.b
    else:
        dead = r.a
    best = [i for i in cand if x.mk[i] == r.mk] or cand
    if len(best) > 1:
        best = sorted(
            best, key=lambda i: (x.a[i] + x.b[i] != r.a + r.b, nrm(x.rest[i])[:6] != nrm(r.rest)[:6])
        )
    if best:
        used.add(best[0])
        k30[best[0]] = dead
        how[(r.year, "found")] += 1
    else:
        how[(r.year, "only 30 days")] += 1
        if dead > 0:
            extra.append(
                dict(
                    municipality=r.municipality,
                    date=r.date,
                    minute=r.minute,
                    a=0,
                    b=0 if r.year == 2010 else r.b,
                    rest=r.rest,
                    district=r.district,
                    year=r.year,
                    file=r.file,
                    window=30,
                    k30=dead,
                )
            )
x["k30"] = k30
t10 = (x.year == 2010) & x.k30.isna()
x.loc[t10, "k30"] = x.a[t10]
none = x.k30.isna() & pd.Series([(d, y) in have30 for d, y in zip(x.district, x.year)])
print("in the 24 h list, not in the 30-day list", none.groupby(x.year).sum().to_dict())
print(pd.Series(how).unstack().to_string())
print("lower at 30 days", (x.k30 < x.a).sum())
x = pd.concat([x, pd.DataFrame(extra)], ignore_index=True)
print("added from the 30-day lists", len(extra), "dead", sum(e["k30"] for e in extra))
t = x.rest.map(nrm)
x["on_foot"] = (t.str.contains("atrop") & ~t.str.contains("anima")).astype(int)
short = {("Aveiro", 2018)}  # the report on the site covers 120 crashes of the year only, its list 6
x["list_ok"] = [0 if (d, y, 24) in badl or (d, y) in short else 1 for d, y in zip(x.district, x.year)]
x["a"] = x.a.astype(float)
x.loc[(x.window == 30) & (x.district == "Aveiro") & (x.year == 2018), "a"] = (
    np.nan
)  # dead at 30 days known, dead on the spot not
# addresses
web = {
    os.path.basename(u): u
    for u in re.findall(r'https?://[^"\s]*\.pdf', open(P + "rel.html", errors="replace").read())
}
ia = json.load(open(P + "ia_src.json"))
gh = {}


def src(f, y):
    if os.path.exists(P + "gh/" + f):
        return f"https://github.com/centraldedados/sinistralidade/blob/master/pdfs/{y}/" + urllib.parse.quote(
            f
        )
    return web.get(f) if f in web and f not in ia else ia.get(f, "")


S = {(f, y): src(f, y) for f, y in set(zip(x.file, x.year))}
x["source_url"] = [S[k] for k in zip(x.file, x.year)]
print("no address", (x.source_url == "").sum())
q = pd.read_csv(O + "raw/geo/pt_adm.tsv", sep="\t", header=None, dtype=str, keep_default_na=False, quoting=3)
q = q[[1, 3, 4, 5, 7, 10, 11]]
q.columns = ["name", "alt", "lat", "lon", "lev", "a1", "a2"]
D = {
    nrm(re.sub("Distrito d[eoa] ", "", r.name_)): (r.a1, r.lat, r.lon)
    for r in q[q.lev == "ADM1"].rename(columns={"name": "name_"}).itertuples()
}
C = {}
for r in q[q.lev == "ADM2"].rename(columns={"name": "name_"}).itertuples():
    for z in [r.name_] + r.alt.split(","):
        C.setdefault((r.a1, nrm(re.sub("^(Concelho|Municipio|Município) d[eoa]s? ", "", z))), (r.lat, r.lon))
full = {"staiscombadao": "santacombadao"}


def place(dist, mun):
    a1, la, lo = D[nrm(dist)]
    k = nrm(mun)
    c = [v for (p, s), v in C.items() if p == a1 and s == k]
    if c:
        return float(c[0][0]), float(c[0][1]), "municipality"
    # shortened names: every word of the list must begin a word of one single municipality of the district
    w = [
        nrm(z)
        for z in re.split(r"[\s.]+", mun)
        if nrm(z) and nrm(z) not in ("de", "do", "da", "dos", "das", "d", "e", "a", "o")
    ]
    cand = {}
    for r in Q[a1]:
        v = [nrm(z) for z in re.split(r"[\s\-]+", r[0])]
        i = 0
        for z in w:
            z = {"sta": "santa", "sto": "santo", "fer": "fer", "s": "s"}.get(z, z)
            while i < len(v) and not v[i].startswith(z):
                i += 1
            if i == len(v):
                break
            i += 1
        else:
            cand[r[1:]] = 1
    if len(cand) == 1 and w:
        ((la2, lo2),) = cand
        return float(la2), float(lo2), "municipality"
    return float(la), float(lo), "district"


Q = {}
for r in q[q.lev == "ADM2"].rename(columns={"name": "name_"}).itertuples():
    Q.setdefault(r.a1, []).append((r.name_, r.lat, r.lon))
PP = {k: place(*k) for k in set(zip(x.district, x.municipality))}
x[["lat", "lon", "place_level"]] = [PP[k] for k in zip(x.district, x.municipality)]
print(
    x.place_level.value_counts().to_dict(),
    x[x.place_level == "district"].municipality.value_counts().head(12).to_dict(),
)
o = pd.DataFrame(
    dict(
        date=x.date,
        minute=x.minute.astype(int),
        killed=x.a.astype("Int64"),
        killed_30d=x.k30.astype("Int64"),
        badly_hurt=x.b.astype(int),
        on_foot=x.on_foot,
        fatal=(x.a > 0).astype("Int64").where(x.a.notna()),
        fatal_30d=(x.k30 > 0).astype("Int64").where(x.k30.notna()),
        list_ok=x.list_ok,
        lat=x.lat,
        lon=x.lon,
        place_level=x.place_level,
        municipality=x.municipality,
        district=x.district,
        road_km_type=x.rest,
        source_url=x.source_url,
    )
).sort_values(["date", "minute", "district"])
o.to_parquet(O + "portugal.parquet", index=False)
y = o.date.str[:4]
f = o[o.fatal == 1]
print(
    o.groupby(y)
    .agg(
        rows=("fatal", "size"),
        districts=("district", "nunique"),
        fatal=("fatal", "sum"),
        dead=("killed", "sum"),
        dead30=("killed_30d", "sum"),
        severe=("badly_hurt", "sum"),
        not_ok=("list_ok", lambda s: (s == 0).sum()),
    )
    .assign(foot=f[f.on_foot == 1].groupby(f.date.str[:4]).size())
    .T.to_string()
)
sp = [
    str(max(z for z in pd.date_range(f"{k}-03-01", f"{k}-03-31") if z.weekday() == 6).date())
    for k in range(2004, 2019)
]
w = o[o.date.isin(sp) & (o.list_ok == 1)]
print(
    "March switch Sundays, hours 0-5 (01 is skipped)",
    (w.minute // 60).value_counts().reindex(range(6), fill_value=0).to_dict(),
)
print(w[w.minute // 60 == 1].to_string())
s = o[(pd.to_datetime(o.date).dt.weekday == 6) & ~o.date.isin(sp)]
print(
    "other Sundays, a day",
    ((s.minute // 60).value_counts().reindex(range(6)) / s.date.nunique() * 15).round(1).to_dict(),
)
