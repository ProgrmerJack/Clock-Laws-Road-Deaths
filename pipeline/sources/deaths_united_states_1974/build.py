"""Deaths in motor vehicle traffic (E810-E819, 8th revision) by state of death: months 1968-1978, days
1972-1978; checks against the national crash register (FARS) 1975-1978"""

import os
import zipfile

import numpy as np
import pandas as pd

# working folder with the downloaded originals
SOURCES = os.environ.get("CLOCK_LAWS_SOURCES", "data/raw/sources")

B = SOURCES + "/deaths_united_states_1974/"
S = """Alabama|Alaska|Arizona|Arkansas|California|Colorado|Connecticut|Delaware|District of Columbia|Florida|Georgia|Hawaii|Idaho|Illinois|Indiana|Iowa|Kansas|Kentucky|Louisiana|Maine|Maryland|Massachusetts|Michigan|Minnesota|Mississippi|Missouri|Montana|Nebraska|Nevada|New Hampshire|New Jersey|New Mexico|New York|North Carolina|North Dakota|Ohio|Oklahoma|Oregon|Pennsylvania|Rhode Island|South Carolina|South Dakota|Tennessee|Texas|Utah|Vermont|Virginia|Washington|West Virginia|Wisconsin|Wyoming""".split(
    "|"
)
P = []
for y in range(1968, 1979):
    d = pd.read_parquet(B + f"raw/nchs/external_{y}.parquet")
    d = d[
        d.ucod.str.match(r"^E?81") & (d.restatus.astype(str) != "4")
    ]  # residents of other countries left out, as in the printed tables and in the files of 1968 and 1969
    if "daydth" not in d:
        d["daydth"] = np.nan
    d["foot"] = d.ucod.str.replace("E", "").str[:3].eq("814") | d.ucod.str.replace("E", "").str[3:4].eq("7")
    P.append(d[["year", "restatus", "stateoc", "monthdth", "daydth", "age", "ucod", "foot"]])
A = pd.concat(P)
A["region"] = A.stateoc.astype(int).map(dict(enumerate(S, 1)))
A["month"] = A.monthdth.astype(int)
A["day"] = pd.to_numeric(A.daydth)
A["w"] = np.where(A.year == 1972, 2, 1)
assert A.region.notna().all() and (A.stateoc.astype(int) <= 51).all()
print(
    "check of the state codes: deaths 1968-1978 by state, first ten",
    A.groupby("region").w.sum().sort_values(ascending=False).head(10).to_dict(),
)
url = lambda y: f"https://data.nber.org/mortality/{y}/mort{y}.csv.zip"
base = "deaths on the certificate from motor vehicle traffic accidents (ICD-8 E810-E819), by state and date of DEATH, any time after the crash, without residents of other countries"
df = lambda y: base + ("; half sample of certificates, count times 2" if y == 1972 else "")
full = pd.MultiIndex.from_product([S, range(1968, 1979), range(1, 13)], names=["region", "year", "month"])
M = A.groupby(["region", "year", "month"]).w.sum().reindex(full, fill_value=0).rename("killed").reset_index()


def write(T, name):
    T = T.assign(
        country="United States", hour="", definition=T.year.map(df), source_url=T.year.map(url), how="file"
    )
    if "day" not in T:
        T["day"] = ""
    T[
        ["country", "region", "year", "month", "day", "hour", "killed", "definition", "source_url", "how"]
    ].to_csv(B + name, index=False)
    print(name, len(T), T.killed.sum())


write(M, "usa_road_deaths_state_month_1968_1978.csv")
D = A[A.year >= 1972]
ok = [
    pd.Timestamp(year=y, month=m, day=1).days_in_month >= d if d == d and d >= 1 else False
    for y, m, d in zip(D.year, D.month, D.day)
]
print("days unknown or impossible, by year:", D[~np.array(ok)].groupby("year").size().to_dict())
D = D[ok]
days = pd.date_range("1972-01-01", "1978-12-31")
G = pd.MultiIndex.from_product([S, days], names=["region", "date"])
D = D.assign(date=pd.to_datetime(dict(year=D.year, month=D.month, day=D.day.astype(int))))
X = D.groupby(["region", "date"]).w.sum().reindex(G, fill_value=0).rename("killed").reset_index()
X["year"], X["month"], X["day"] = X.date.dt.year, X.date.dt.month, X.date.dt.day
write(X.drop(columns="date"), "usa_road_deaths_state_day_1972_1978.csv")
# people on foot, school age, nation by month: helps with the question of children in the morning
A["school"] = pd.to_numeric(A.age).between(5, 18)
A["foot_w"], A["school_w"], A["both_w"] = A.w * A.foot, A.w * A.school, A.w * (A.foot & A.school)
print(A.groupby("year")[["w", "foot_w", "school_w", "both_w"]].sum())
print(
    A[A.month <= 4].pivot_table(
        index="year", columns="month", values=["w", "foot_w", "school_w"], aggfunc="sum"
    )
)
# crash register
F = []
for y in range(1975, 1979):
    z = zipfile.ZipFile(f"data/raw/fars/{y}.zip")
    f = [n for n in z.namelist() if n.lower().split("/")[-1].startswith("accident")][0]
    q = pd.read_csv(z.open(f), encoding="latin1", low_memory=False)
    q.columns = q.columns.str.lower()
    F.append(q[["state", "month", "day", "fatals"]].assign(year=y))
F = pd.concat(F)
F = F[F.month.between(1, 12)]
fips = dict(
    zip(
        [
            1,
            2,
            4,
            5,
            6,
            8,
            9,
            10,
            11,
            12,
            13,
            15,
            16,
            17,
            18,
            19,
            20,
            21,
            22,
            23,
            24,
            25,
            26,
            27,
            28,
            29,
            30,
            31,
            32,
            33,
            34,
            35,
            36,
            37,
            38,
            39,
            40,
            41,
            42,
            44,
            45,
            46,
            47,
            48,
            49,
            50,
            51,
            53,
            54,
            55,
            56,
        ],
        S,
    )
)
F["region"] = F.state.map(fips)
f = F[F.region.notna()].groupby(["region", "year", "month"]).fatals.sum()
j = M.set_index(["region", "year", "month"]).killed.reindex(f.index)
print(
    "crash register, yearly",
    f.groupby("year").sum().to_dict(),
    "certificates",
    j.groupby("year").sum().to_dict(),
)
r = j.groupby("region").sum() / f.groupby("region").sum()
print("certificates per person in the crash register by state, 1975-78:", r.round(3).sort_values().to_dict())
print("correlation of the state-months", round(np.corrcoef(f, j)[0, 1], 4))
g = pd.concat([f.groupby(["year", "month"]).sum(), j.groupby(["year", "month"]).sum()], axis=1)
g["ratio"] = g.killed / g.fatals
print(g.ratio.unstack().round(3).to_string())
