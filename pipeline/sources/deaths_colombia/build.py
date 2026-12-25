"""Colombia: writes the monthly road deaths; shares of road deaths among all transport accidents before 1997
from the official tables of DANE."""

import csv
import os
import re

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
    usecols=["COD_DPTO", "ANO", "MES", "C_BAS1"],
).fillna("")
X = X[X.ANO != ""]
X["y"] = X.ANO.astype(int)
n = pd.to_numeric(X.C_BAS1.str[:3], errors="coerce")
T = X[(X.y <= 1996) & n.between(800, 848)]
print(
    "our count, all transport accidents E800-E848:",
    T.groupby("y").size().loc[1990:1995].to_dict(),
    "| DANE table of 56 groups: 1992 5323, 1993 5642",
)
mine = T.groupby(["y", "COD_DPTO"]).size()
off = {}
name = last = None
for y in range(1990, 1996):
    for l in csv.reader(open(R + f"conv/ext{y}-Año {y}.csv", encoding="utf8")):
        m = re.match(r"^([A-ZÁÉÍÓÚÑ. ,]+), TOTAL", l[0])
        if m:
            name = m[1]
            continue
        if re.match(r"^[^,]+, \d{5}", l[0]):
            if name:
                name = None
            code = re.search(r", (\d\d)\d{3}", l[0])[1]
            if last and last[0] == y:
                off[(y, str(int(code)))] = off.get((y, str(int(code))), 0) or last[1]
                last = None
            continue
        if l[0].startswith("47 ") and name:
            last = (y, int(l[1]))
D = pd.DataFrame(
    [(y, c, k, int(mine.get((y, c), 0))) for (y, c), k in off.items()], columns=["y", "dep", "dane", "ours"]
)
print(
    "departments and years compared",
    len(D),
    "equal",
    (D.dane == D.ours).sum(),
    "| sums",
    D[["dane", "ours"]].sum().to_dict(),
)
print(D[D.dane != D.ours].head(20).to_string())
DEP = {
    "5": "Antioquia",
    "8": "Atlántico",
    "11": "Bogotá",
    "13": "Bolívar",
    "15": "Boyacá",
    "17": "Caldas",
    "18": "Caquetá",
    "19": "Cauca",
    "20": "Cesar",
    "23": "Córdoba",
    "25": "Cundinamarca",
    "27": "Chocó",
    "41": "Huila",
    "44": "La Guajira",
    "47": "Magdalena",
    "50": "Meta",
    "52": "Nariño",
    "54": "Norte de Santander",
    "63": "Quindío",
    "66": "Risaralda",
    "68": "Santander",
    "70": "Sucre",
    "73": "Tolima",
    "76": "Valle del Cauca",
    "81": "Arauca",
    "85": "Casanare",
    "86": "Putumayo",
    "88": "San Andrés",
    "91": "Amazonas",
    "94": "Guainía",
    "95": "Guaviare",
    "97": "Vaupés",
    "99": "Vichada",
}
Z = pd.read_pickle(R + "road.pkl")
print("codes without a name", set(Z.COD_DPTO) - set(DEP))
Z["dep"] = Z.COD_DPTO.map(DEP).fillna("code " + Z.COD_DPTO)
G = Z.groupby(["dep", "y", "m"]).size()
with open(O + "colombia_monthly.csv", "w", newline="") as f:
    c = csv.writer(f)
    c.writerow("country,region,year,month,day,hour,killed,definition,source_url,how".split(","))
    for (d, y, m), k in G.items():
        q = "ICD-9 E810-E819 E826-E829" if y <= 1996 else "ICD-10 V01-V04 V06 V09-V80 V87 V89 V99"
        c.writerow(
            [
                "Colombia (death register)",
                d,
                y,
                int(m),
                "",
                "",
                k,
                f"deaths by month and department of DEATH, road traffic, {q}, death register of DANE",
                "https://zenodo.org/records/8151336",
                "file",
            ]
        )
print("rows", len(G), "deaths", int(G.sum()))
print(Z.groupby(["y", "m"]).size().unstack().loc[1990:1995])
