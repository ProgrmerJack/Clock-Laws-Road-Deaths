"""Yearly road deaths by region 2010-2025 (Ministry of the Interior figures as republished by statbase.ru)."""

import json
import os
import re

import pandas as pd
from read_police_tables import canon

# working folder with the downloaded originals
SOURCES = os.environ.get("CLOCK_LAWS_SOURCES", "data/raw/sources")

t = open(SOURCES + "/deaths_russia/raw/misc/statbase.html", encoding="utf8").read()
i = t.find("window.chartRaceData")
s = t[t.find("{", i) :]
d, _ = json.JSONDecoder().raw_decode(s)
R = pd.DataFrame(
    [(canon(x["NAME"]), x["NAME"], int(y), x["VALUE"]) for y, v in d.items() for x in v],
    columns=["region", "name", "year", "killed"],
)
N = dict((int(a), int(b)) for a, b in re.findall(r'\{year:"(\d{4})",value:(\d+)\}', t))
R.to_csv(SOURCES + "/deaths_russia/work/statbase_region_year.csv", index=False)
if __name__ == "__main__":
    print(R[R.region.isna()].name.unique())
    g = R.groupby("year").killed.agg(["sum", "size"])
    g["national"] = pd.Series(N)
    print(g)
    print(R[R.region.isin(["Crimea", "Sevastopol"])].pivot(index="region", columns="year", values="killed"))
