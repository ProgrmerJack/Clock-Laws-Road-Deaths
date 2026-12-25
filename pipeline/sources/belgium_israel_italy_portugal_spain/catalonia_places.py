"""Catalonia: catalonia.parquet with the point of the municipality (GeoNames ADM3), else the middle of the
county's municipalities."""

import os
import re
import unicodedata

import pandas as pd

# working folder with the downloaded originals
SOURCES = os.environ.get("CLOCK_LAWS_SOURCES", "data/raw/sources")

O = SOURCES + "/belgium_israel_italy_portugal_spain/"
m = pd.read_parquet(O + "catalonia.parquet")
nrm = lambda s: re.sub(
    r"[^a-z]",
    "",
    unicodedata.normalize("NFKD", s.lower().replace("l·l", "ll")).encode("ascii", "ignore").decode(),
)


def names(s):
    s = s.strip()
    k = re.match(r"^(.*),\s*(l'|la|el|les|els|sa|es)$", s, re.I)
    b = (k[2] + (" " if not k[2].endswith("'") else "") + k[1]) if k else s
    c = re.sub(r"^(l'|la |el |les |els |sa |es )", "", b, flags=re.I)
    return [nrm(b), nrm(c)]


q = pd.read_csv(O + "raw/geo/cat_adm.tsv", sep="\t", header=None, dtype=str, keep_default_na=False, quoting=3)
q = q[q[7] == "ADM3"]
C = {}
for main in (1, 0):
    for r in q.itertuples(index=False):
        for z in [r[1], r[2]] if main else r[3].split(","):
            for n in names(z):
                if n:
                    C.setdefault(n, (float(r[4]), float(r[5])))
g = {k: next((C[n] for n in names(k) if n in C), None) for k in m.municipality.unique()}
bad = [k for k, v in g.items() if v is None]
print("municipalities", len(g), "without a point", bad)
m["lat"] = [g[k][0] if g[k] else None for k in m.municipality]
m["lon"] = [g[k][1] if g[k] else None for k in m.municipality]
m["place_level"] = m.lat.notna().map({True: "municipality", False: "county"})
cc = m.groupby("county")[["lat", "lon"]].transform("median")
# a point far from the rest of its county would be a wrong name match
u = m.drop_duplicates("municipality").merge(
    m.drop_duplicates("municipality").groupby("county")[["lat", "lon"]].median().add_suffix("_c"),
    left_on="county",
    right_index=True,
)
far = u[((u.lat - u.lat_c) ** 2 + (u.lon - u.lon_c) ** 2) ** 0.5 > 0.5]
print(
    "far from the middle of the county",
    far[["municipality", "county", "lat", "lon", "lat_c", "lon_c"]].to_string(),
)
m["lat"] = m.lat.fillna(cc.lat)
m["lon"] = m.lon.fillna(cc.lon)
print(
    m.place_level.value_counts().to_dict(),
    m[["lat", "lon"]].describe().loc[["min", "max"]].values.tolist(),
    m.lat.isna().sum(),
)
m.to_parquet(O + "catalonia_checked.parquet", index=False)
