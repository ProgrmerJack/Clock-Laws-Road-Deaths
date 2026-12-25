"""One small file per year: motor vehicle traffic deaths (E810-E819, ICD-8 and ICD-8A) by state of death,
month and day, from the national death files. Usage: python -I extract_deaths.py YEAR"""

import os
import pathlib
import sys
import zipfile

import pandas as pd

# working folder with the downloaded originals
SOURCES = os.environ.get("CLOCK_LAWS_SOURCES", "data/raw/sources")

y = int(sys.argv[1])
B = pathlib.Path(SOURCES + "/deaths_united_states_1974")
p = B / f"raw/nchs/mort{y}.csv.zip"
if not p.exists():
    p = pathlib.Path(f"data/raw/nchs/mort{y}.csv.zip")
z = zipfile.ZipFile(p)
f = z.open(z.namelist()[0])
have = pd.read_csv(z.open(z.namelist()[0]), nrows=1, encoding="latin1").columns
use = [
    c
    for c in [
        "datayear",
        "restatus",
        "stateoc",
        "staters",
        "countyoc",
        "monthdth",
        "daydth",
        "weekday",
        "sex",
        "age",
        "ager27",
        "ucod",
        "accident",
        "recwt",
    ]
    if c in have
]
n = 0
out = []
for c in pd.read_csv(f, usecols=use, dtype=str, encoding="latin1", chunksize=300000):
    n += len(c)
    out.append(c[c.ucod.str.strip().str.match(r"^E?8[0-4]\d", na=False)])
d = pd.concat(out)
d["year"] = y
d["rows"] = n
d.to_parquet(B / f"raw/nchs/external_{y}.parquet")
print(
    y,
    "columns",
    use,
    "rows",
    n,
    "E800-E849",
    len(d),
    "E810-819",
    d.ucod.str.contains(r"^E?81").sum(),
    flush=True,
)
