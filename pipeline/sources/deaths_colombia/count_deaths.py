"""Colombia, death register of DANE (consolidated 1979-2018, Zenodo 10.5281/zenodo.8151336, CC BY 4.0): deaths
by department, year and month of death. Road traffic: ICD-9 E810-E819, E826-E829 (1979-1996, code without the
letter E); ICD-10 V01-V04 V06 V09-V80 V87 V89 V99 (from 1997). Beside it: E820-E825, E805-808 and other
transport are left out. Control causes for checks: assault (E960-969 / X85-Y09)."""

import csv
import os

import pandas as pd

# working folder with the downloaded originals
SOURCES = os.environ.get("CLOCK_LAWS_SOURCES", "data/raw/sources")

R = SOURCES + "/deaths_colombia/raw/co/"
O = SOURCES + "/deaths_colombia/"
X = pd.read_csv(
    R + "small.tsv",
    sep="\t",
    encoding="latin1",
    dtype=str,
    quoting=csv.QUOTE_NONE,
    usecols=[
        "COD_DPTO",
        "CODOCUR",
        "ANO",
        "MES",
        "HORA",
        "MINUTOS",
        "C_BAS1",
        "SIT_DEFUN",
        "PMAN_MUER",
        "CAU_HOMOL",
    ],
).fillna("")
X = X[X.ANO != ""]
y = X.ANO.astype(int)
c = X.C_BAS1.str.strip().str.upper()
n9 = pd.to_numeric(c.str[:3], errors="coerce")
n10 = pd.to_numeric(c.str[1:3], errors="coerce")
old = c.str[0].str.isdigit().fillna(False)
road9 = old & (n9.between(810, 819) | n9.between(826, 829))
road10 = (c.str[:1] == "V") & (n10.isin([1, 2, 3, 4, 6, 87, 89, 99]) | n10.between(9, 80))
print("coding by year (digits / letters / empty)")
print(
    pd.crosstab(
        y,
        [
            c.str[0]
            .fillna("-")
            .str.isdigit()
            .map({True: "digit", False: "letter", None: "none"})
            .fillna("none")
        ],
    )
    .loc[1995:1999]
    .to_string()
)
X["road"] = road9 | road10
X["y"] = y
X["m"] = pd.to_numeric(X.MES, errors="coerce")
X["unspec"] = (old & n9.between(980, 989)) | (c.str.match("^Y[12]"))
X["x59"] = (old & (n9.isin([887]) | (c.str[:4] == "9289"))) | (c.str[:3] == "X59")
X["hom"] = (old & n9.between(960, 969)) | c.str.match("^(X8[5-9]|X9|Y0)")
print(X.groupby("y")[["road", "unspec", "x59", "hom"]].sum().assign(all=X.groupby("y").size()).T.to_string())
Z = X[X.road]
print("road by first three digits")
print(pd.crosstab(Z.y, Z.C_BAS1.str[:3]).loc[1985:1996].to_string())
print(Z.groupby(["y", "m"]).size().unstack().loc[1979:].to_string())
print("hour known", (Z.HORA != "").groupby(Z.y).mean().round(2).to_dict())
Z.to_pickle(R + "road.pkl")
