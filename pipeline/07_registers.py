"""Registers without the hour: does the number of road deaths change with the law? Months of many years,
countries and states.

read       road deaths by place, year and month, with the share of the days on which the clock was ahead ->
           data/derived/registers.parquet
fit        one estimate a register -> results/registers.json (Extended Data Fig. 6)
midday     a check: the same models for fatal crashes at midday and in the afternoon, whose light no law
           changed -> results/registers_midday.json
on_foot    the same for deaths of people on foot and for all others, where the register says who was killed ->
           results/registers_on_foot.json
both       are this comparison of years and the step at the switch (06_total_number.py) independent, and what
           do they give together? One year after the other is left out of both, for the countries that are in
           both -> results/whole_day.json
usage: 07_registers.py [mode ...] (default: all; `both` needs the results of 06 and of `fit`)

For the total no hour is needed, so that older files and countries without crash records can be used: Brazil
since 1979 (27 states; the north had summer time until 1988, the north-east until 1990 and again from 1999 to
2002, the south until 2019), Mexico since 1990 (summer time from 1996 to 2022), Australia since 1989 (states
with and without it), the United States from 1962 to 1973 (the law of 1966 brought summer time to the states
that had none) and from 1975 to 2024 (laws of 1987 and 2007), and every other country whose monthly numbers
were found for at least four calendar years before and after a change of the law. Three records are fitted in
the same way but shown apart: Iran 2005 to 2011 and Australia 1969 to 1978, which have fewer years, and
Colombia, which moved its clock because electricity was rationed. In Turkey, Jordan, Morocco, Azerbaijan and
Kyrgyzstan the days of Ramadan and of the two feasts, which move through the year, are in the model. Poisson
model with free terms for place x month of the year and place x year (July to June in the south); where places
differ in the same month also for every single month of the country, so that only differences between places
count. The seasons of the regions may drift: none, one or two waves of the year, straight or curved in time;
the mean of these models is given. Its error holds their scatter and is at least the scatter of made-up laws,
for which the pattern of the clock is moved by 2 to 10 months while the true one stays in the model. 2020 and
2021 are left out."""

import json
import re
import struct
import sys
import zipfile
from concurrent.futures import ProcessPoolExecutor
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from paths import DERIVED, RAW, RESULTS, TYPED
import clocks
from crashes import load, run, write
from estimate import average, percent, poisson_model, say, together
from light import whole_day

number = lambda s: pd.to_numeric(s, errors="coerce")
ROAD_9 = r"^E?8(1[0-9]|2[6-9])"  # ICD-9 E810-E819 motor vehicles in traffic, E826-E829 other vehicles
ROAD_10 = r"^V[0-8]"  # ICD-10 V01-V89
FOOT_9, FOOT_10 = r"^E?814", r"^V0"  # collision with a person on foot; person on foot killed

BRAZIL = {
    11: "Porto_Velho",
    12: "Rio_Branco",
    13: "Manaus",
    14: "Boa_Vista",
    15: "Belem",
    16: "Belem",
    17: "Araguaina",
    21: "Fortaleza",
    22: "Fortaleza",
    23: "Fortaleza",
    24: "Fortaleza",
    25: "Fortaleza",
    26: "Recife",
    27: "Maceio",
    28: "Maceio",
    29: "Bahia",
    50: "Campo_Grande",
    51: "Cuiaba",
}
SOUTH = [31, 32, 33, 35, 41, 42, 43, 50, 51, 52, 53]
QUINTANA_ROO = "Mexico, Quintana Roo"
# national records of road_deaths_winters.csv: time zone and lower clock (minutes from universal time)
NATIONAL = {
    "Great Britain": ("Europe/London", 0),
    "Russia": ("Europe/Moscow", 180),
    "Turkey": ("Europe/Istanbul", 120),
    "Jordan": ("Asia/Amman", 120),
    "Morocco": ("Africa/Casablanca", 0),
    "Namibia": ("Africa/Windhoek", 60),
    "Belarus": ("Europe/Minsk", 120),
    "Kyrgyzstan": ("Asia/Bishkek", 300),
    "Georgia": ("Asia/Tbilisi", 240),
    "Armenia": ("Asia/Yerevan", 180),
    "Colombia": ("America/Bogota", -300),
}
MUSLIM = {
    "Turkey",
    "Jordan",
    "Morocco",
    "Azerbaijan",
    "Kyrgyzstan",
}  # days of Ramadan and of the two feasts in the model
MEXICO = [
    "Mexico_City",
    "Monterrey",
    "Merida",
    "Mazatlan",
    "Chihuahua",
    "Ciudad_Juarez",
    "Hermosillo",
    "Tijuana",
    "Matamoros",
]


def ahead(zone, year, month, lower):
    """Share of the days of a month on which the clock is one hour ahead of the lower clock (minutes from
    universal time)"""
    days = pd.Period(f"{int(year)}-{int(month):02d}").days_in_month
    z = ZoneInfo(zone)
    return (
        float(
            np.mean(
                [
                    z.utcoffset(datetime(int(year), int(month), d, 12)).total_seconds() / 60
                    for d in range(1, days + 1)
                ]
            )
            - lower
        )
        / 60
    )


def cells(X, absent):
    """Deaths, and deaths of people on foot, by place and month; months (or single months of all years)
    without a death count as zero"""
    G = X.groupby(["place", "year", "month"])
    return pd.concat(
        {
            k: v.unstack(absent, fill_value=0).stack(absent, future_stack=True)
            for k, v in (("n", G.size()), ("foot", G.foot.sum()))
        },
        axis=1,
    ).reset_index()


def _brazil(year):
    """All road deaths of a year by state of death and month (CSV files of the Ministry of Health; until 1995
    the day is not on record)"""
    z = zipfile.ZipFile(RAW / f"sim/{year}.zip")
    name = z.namelist()[0]
    names = {c.upper(): c for c in pd.read_csv(z.open(name), sep=";", encoding="latin1", nrows=0).columns}
    date, town = (
        next(c for c in ("DATAOBITO", "DTOBITO") if c in names),
        next(c for c in ("MUNIOCOR", "CODMUNOCOR") if c in names),
    )
    P = []
    for c in pd.read_csv(
        z.open(name),
        sep=";",
        encoding="latin1",
        dtype=str,
        usecols=[names[k] for k in (date, town, "CAUSABAS")],
        chunksize=300000,
    ):
        c = c.rename(columns=str.upper)
        P.append(c[c.CAUSABAS.fillna("").str.match(ROAD_9 if year <= 1995 else ROAD_10)])
    X = pd.concat(P)
    d = X[date].fillna("")
    y, m = (
        (1900 + number(d.str[:2]), number(d.str[2:4]))
        if year <= 1995
        else (number(d.str[-4:]), number(d.str[-6:-4]))
    )
    T = pd.DataFrame(
        dict(
            place=number(X[town].str[:2]),
            year=y,
            month=m,
            foot=X.CAUSABAS.str.match(FOOT_9 if year <= 1995 else FOOT_10),
        )
    )
    return T[(T.year == year) & T.month.between(1, 12)].astype({"year": int, "month": int})


def brazil():
    with ProcessPoolExecutor(10) as pool:
        X = pd.concat(pool.map(_brazil, range(1979, 2025)))
    T = cells(X[X.place.isin([*BRAZIL, *SOUTH])], "month")
    T = T[~((T.place == 17) & (T.year < 1989))]  # Tocantins was part of Goiás
    zone = {s: "America/" + BRAZIL.get(s, "Sao_Paulo") for s in T.place.unique()}
    T["ahead"] = [ahead(zone[s], y, m, 0) for s, y, m in zip(T.place, T.year, T.month)]
    T["ahead"] -= T.groupby("place").ahead.transform("min")
    T["region"] = np.where(
        T.place.isin(SOUTH), "south", np.where(T.place.isin([11, 12, 13, 14, 15, 16]), "north", "north-east")
    )
    return T.assign(register="Brazil")


def _dbase(b):
    """Columns of a dBase file"""
    n, (head, width) = struct.unpack("<I", b[4:8])[0], struct.unpack("<HH", b[8:12])
    fields, p = {}, 1
    for i in range(32, head - 1, 32):
        if b[i] == 0x0D:
            break
        fields[b[i : i + 11].split(b"\0")[0].decode()] = (p, b[i + 16])
        p += b[i + 16]
    A = np.frombuffer(b, np.uint8, n * width, head).reshape(n, width)
    return lambda c: (
        pd.Series(np.ascontiguousarray(A[:, fields[c][0] : sum(fields[c])]).view(f"S{fields[c][1]}").ravel())
        .str.decode("latin1")
        .str.strip()
    )


def _mexico(job):
    """All road deaths by municipality of death and month; the file holds the deaths registered in its years"""
    kind, path, inner = job
    if kind == "dbf":  # until 1997, ICD-9, year with two figures
        g = _dbase(zipfile.ZipFile(path).read(inner))
        X = pd.DataFrame(
            dict(
                cause=g("CAUSA_DEF"),
                state=g("ENT_OCURR"),
                town=g("MUN_OCURR"),
                month=g("MES_OCURR"),
                year=g("ANIO_OCUR"),
            )
        )
        X = X[X.cause.str.match(ROAD_9)]
        X["foot"] = X.cause.str.match(FOOT_9)
    else:
        records, P = __import__("importlib").import_module("01_read_records"), []
        for z, k in records._tables(zipfile.ZipFile(path)):
            head = z.open(k).readline().decode("latin1").replace("\ufeff", "").replace("ï»¿", "")
            sep = max(",|;\t", key=head.count)
            names = [c.strip().strip('"').strip() for c in head.split(sep)]
            use = {
                c: records.MX_FIELDS[c.upper()]
                for c in names
                if records.MX_FIELDS.get(c.upper()) in ("state", "town", "cause", "month", "year")
            }
            for c in pd.read_csv(
                z.open(k), sep=sep, dtype=str, encoding="latin1", chunksize=400000, on_bad_lines="skip"
            ):
                c.columns = names[: len(c.columns)]
                c = c[list(use)].rename(columns=use)
                P.append(c[c.cause.str.strip().str.upper().str.match(ROAD_10)])
        X = pd.concat(P)
        X["foot"] = X.cause.str.strip().str.upper().str.match(FOOT_10)
    X = X[["state", "town", "month", "year"]].apply(number).assign(foot=X.foot)
    X["year"] = X.year.where(X.year >= 100, 1900 + X.year)
    return X[X.year.between(1990, 1997) if kind == "dbf" else X.year.between(1998, 2025)]


def mexico():
    old = [
        ("dbf", p, k)
        for p in sorted((RAW / "inegi_dbf").glob("*.zip"))
        for k in zipfile.ZipFile(p).namelist()
        if re.search(r"DEFUN9[0-7]\.dbf", k, re.I)
    ]
    with ProcessPoolExecutor(8) as pool:
        X = pd.concat(
            pool.map(
                _mexico,
                old
                + [
                    ("csv", p, "")
                    for p in sorted((RAW / "inegi").glob("DEFUN_*.zip"), key=lambda p: -p.stat().st_size)
                ],
            )
        )
    X = X[X.month.between(1, 12) & X.state.between(1, 32)]
    P = pd.read_parquet(DERIVED / "places_mexico.parquet")
    X["place"] = (
        (X.state * 1000 + X.town)
        .map(P.tz)
        .fillna(X.state.map(P.groupby("state").tz.agg(lambda v: v.mode()[0])))
        .str.split("/")
        .str[1]
    )
    T = cells(X[X.place.isin([*MEXICO, "Cancun"])], "month")
    lower = {"Hermosillo": -420, "Mazatlan": -420, "Chihuahua": -420, "Ciudad_Juarez": -420, "Tijuana": -480}
    T["ahead"] = [
        ahead("America/" + z, y, m, lower.get(z, -360)) for z, y, m in zip(T.place, T.year, T.month)
    ]
    # the state of Quintana Roo changed its zone more than once and is used for its winters only
    return T.assign(region="all", register=np.where(T.place == "Cancun", QUINTANA_ROO, "Mexico"))


def australia():
    X = pd.read_excel(RAW / "world/au_fatalities_sep2026.xlsx", header=4, dtype=str)
    X.columns = [c.strip() for c in X.columns]
    X = pd.DataFrame(
        dict(
            place=X.State,
            year=number(X.Year),
            month=number(X.Month),
            foot=X["Road User"].str.strip() == "Pedestrian",
        )
    ).dropna()
    T = cells(X, ["year", "month"])
    T = T[(T.year < 2026) | (T.month <= 8)]
    zones = __import__("importlib").import_module("01_read_records").AUSTRALIA
    lower = {"SA": 570, "NT": 570, "WA": 480}
    T["ahead"] = [ahead(zones[s][0], y, m, lower.get(s, 600)) for s, y, m in zip(T.place, T.year, T.month)]
    return T.assign(
        region=np.where(T.place.isin(["QLD", "WA", "NT"]), "without", "with"), register="Australia"
    )


STATES = [
    s.replace("_", " ")
    for s in """Alabama Alaska Arizona Arkansas California Colorado Connecticut Delaware District_of_Columbia Florida Georgia Hawaii
Idaho Illinois Indiana Iowa Kansas Kentucky Louisiana Maine Maryland Massachusetts Michigan Minnesota Mississippi Missouri Montana Nebraska Nevada New_Hampshire
New_Jersey New_Mexico New_York North_Carolina North_Dakota Ohio Oklahoma Oregon Pennsylvania Rhode_Island South_Carolina South_Dakota Tennessee Texas Utah Vermont
Virginia Washington West_Virginia Wisconsin Wyoming""".split()
]  # code of the certificates: 1 to 51 in this order
SUMMER = {
    1967: ("1967-04-30", "1967-10-29"),
    1968: ("1968-04-28", "1968-10-27"),
    1969: ("1969-04-27", "1969-10-26"),
    1970: ("1970-04-26", "1970-10-25"),
    1971: ("1971-04-25", "1971-10-31"),
    1972: ("1972-04-30", "1972-10-29"),
    1973: ("1973-04-29", "1973-10-28"),
}


def _united_states(year):
    """Deaths in motor vehicle traffic by state and month (death certificates; E810-E825 of ICD-7 until 1967,
    E810-E819 of ICD-8 from 1968)"""
    z = zipfile.ZipFile(RAW / f"nchs/mort{year}.csv.zip")
    P = []
    for c in pd.read_csv(
        z.open(z.namelist()[0]),
        usecols=["monthdth", "stateoc", "ucod"],
        dtype=str,
        encoding="latin1",
        chunksize=400000,
    ):
        code = number(c.ucod.str.extract(r"(\d{3})")[0])
        P.append(
            c[["stateoc", "monthdth"]]
            .apply(number)
            .assign(n=1, foot=code == (812 if year <= 1967 else 814))[
                code.between(810, 825 if year <= 1967 else 819)
            ]
        )
    return pd.concat(P).groupby(["stateoc", "monthdth"])[["n", "foot"]].sum().reset_index().assign(year=year)


ONCE = "United States, 1962 to 1973, states with one change"


def united_states():
    """1962 to 1965 and 1967 to 1973; states with summer time in parts are left out for those years, a few
    small places count as none"""
    with ProcessPoolExecutor(6) as pool:
        X = pd.concat(pool.map(_united_states, [y for y in range(1962, 1974) if y != 1966]))
    D = pd.read_csv(TYPED / "dst_by_state_united_states.csv").set_index(["state", "year"])
    X["place"], X["month"] = X.stateoc.map(dict(enumerate(STATES, 1))), X.monthdth.astype(int)
    P = []
    for (s, y), g in X.groupby(["place", "year"]):
        known = (s, y) in D.index
        status, remark = (D.loc[(s, y), "status"], str(D.loc[(s, y), "remark"])) if known else ("all", "")
        if status == "part" and "NEAR-NONE" in remark:
            status = "none"
        if status not in ("all", "none"):
            continue
        a, b = (
            (D.loc[(s, y), "start"], D.loc[(s, y), "end"])
            if known and status == "all"
            else SUMMER.get(y, (None, None))
        )
        days = pd.date_range(f"{y}-01-01", f"{y}-12-31")
        on = pd.Series((days >= a) & (days < b) if status == "all" else np.zeros(len(days), bool), days.month)
        g = g.set_index("month").reindex(range(1, 13), fill_value=0)
        P.append(
            pd.DataFrame(
                dict(
                    month=range(1, 13),
                    n=g.n.values,
                    foot=g.foot.values,
                    ahead=on.groupby(level=0).mean().values,
                    place=s,
                    year=y,
                )
            )
        )
    T = pd.concat(P)
    before = T[T.year <= 1965].groupby("place").ahead.max()
    T = T[T.place.isin(before.index)]
    T = T.assign(
        region=np.where(T.place.map(before) > 0, "had it", "none before 1967"),
        register="United States, 1962 to 1973",
    )
    # the same without states whose clock law changed more than once, late or in parts: all years before 1967
    # alike and summer time in every year since
    summer = T[T.month.between(5, 9)].groupby(["place", "year"]).ahead.mean().unstack()
    old, new = summer.loc[:, :1965], summer.loc[:, 1967:]
    once = summer.index[
        (new > 0.95).all(axis=1) & ((old.fillna(0) == 0).all(axis=1) | (old.fillna(1) > 0.75).all(axis=1))
    ]
    return pd.concat([T, T[T.place.isin(once)].assign(register=ONCE)])


def united_states_since_1975():
    """Deaths in fatal crashes (FARS) by state and month, without Alaska; the time zone of a state is that of
    most of its crashes"""
    X = pd.read_parquet(DERIVED / "united_states.parquet", columns=["d", "state", "tz", "dead", "foot_dead"])
    X = X[X.tz.str.contains("/", na=False) & (X.state != 2) & X.d.notna()]
    zone = X.groupby("state").tz.agg(lambda v: v.mode()[0])
    G = X.groupby(["state", X.d.dt.year.rename("year"), X.d.dt.month.rename("month")])
    T = pd.concat(
        {
            k: G[c].sum().unstack(["year", "month"], fill_value=0).stack(["year", "month"], future_stack=True)
            for k, c in (("n", "dead"), ("foot", "foot_dead"))
        },
        axis=1,
    ).reset_index()
    lower = {
        z: min(ZoneInfo(z).utcoffset(datetime(2020, m, 15)).total_seconds() / 60 for m in (1, 7))
        for z in zone.unique()
    }
    T["ahead"] = [ahead(zone[s], y, m, lower[zone[s]]) for s, y, m in zip(T.state, T.year, T.month)]
    return T.rename(columns={"state": "place"}).assign(region="all", register="United States, 1975 to 2024")


ZONES = {
    "France": "Europe/Paris",
    "Norway": "Europe/Oslo",
    "Germany (West)": "Europe/Berlin",
    "Finland": "Europe/Helsinki",
}


FORUM = {
    "Azerbaijan": ("AZE", "Asia/Baku", 240),
    "Canada": ("CAN", "America/Toronto", -300),
    "Estonia": ("EST", "Europe/Tallinn", 120),
    "Israel": ("ISR", "Asia/Jerusalem", 120),
    "Latvia": ("LVA", "Europe/Riga", 120),
    "Lithuania": ("LTU", "Europe/Vilnius", 120),
    "New Zealand": ("NZL", "Pacific/Auckland", 720),
}


def forum():
    """Monthly road deaths as reported by the countries to the International Transport Forum; whole years only"""
    D, P = pd.read_csv(RAW / "registers/itf_road_deaths_short_term.csv", low_memory=False), []
    for country, (code, zone, lower) in FORUM.items():
        Q = D[(D.FREQ == "M") & (D.REF_AREA == code)]
        T = pd.DataFrame(
            dict(
                year=Q.TIME_PERIOD.str[:4].astype(int),
                month=Q.TIME_PERIOD.str[-2:].astype(int),
                n=Q.OBS_VALUE.astype(float),
            )
        )
        T = T[T.groupby("year").month.transform("nunique") == 12]
        T["ahead"] = [ahead(zone, y, m, lower) for y, m in zip(T.year, T.month)]
        P.append(T.assign(place=country, region="all", register=country))
    return pd.concat(P)


def chile():
    """Death register of the Ministry of Health by region and month of death; from 2000, when it is complete"""
    z = zipfile.ZipFile(RAW / "registers/DEFUNCIONES_FUENTE_DEIS_1990_2023_CIFRAS_OFICIALES.zip")
    name = max(z.namelist(), key=lambda n: z.getinfo(n).file_size)
    head = pd.read_csv(z.open(name), sep=";", encoding="latin1", nrows=0).columns
    date, cause, region = (
        next(c for c in head if "FECHA" in c.upper()),
        next(c for c in head if c.upper() == "DIAG2"),
        next(c for c in head if "REGION" in c.upper() and "COD" not in c.upper()),
    )
    P = [
        c[c[cause].fillna("").str.match(ROAD_10)]
        for c in pd.read_csv(
            z.open(name),
            sep=";",
            encoding="latin1",
            dtype=str,
            usecols=[date, cause, region],
            chunksize=400000,
        )
    ]
    X = pd.concat(P)
    d = pd.to_datetime(X[date], errors="coerce", format="mixed", dayfirst="/" in X[date].iloc[0])
    X = pd.DataFrame(
        dict(
            place=X[region].fillna("").str.strip(),
            year=d.dt.year,
            month=d.dt.month,
            foot=X[cause].str.match(FOOT_10),
        )
    ).dropna()
    T = cells(X[X.year.between(2000, 2023) & (X.place != "")], ["year", "month"])
    T["ahead"] = [
        ahead("America/Punta_Arenas" if "agallanes" in p else "America/Santiago", y, m, -240)
        for p, y, m in zip(T.place, T.year, T.month)
    ]
    return T.assign(region="all", register="Chile")


def typed():
    """Two records typed from printed tables, each row with its source: Iran by months of the Persian year
    (summer time in months 1 to 6, not in 1385 and 1386), Australia by state"""
    T = pd.read_csv(TYPED / "road_deaths_iran_australia.csv")
    I = T[T.country == "Iran"]
    persian = I.original_month.str.extract(r"(\d{4})-(\d{2})").astype(int)
    I = pd.DataFrame(
        dict(
            place="Iran",
            year=persian[0],
            month=persian[1],
            n=I.killed,
            ahead=((persian[1] <= 6) & ~persian[0].isin([1385, 1386])).astype(float),
            region="all",
            register="Iran",
        )
    )
    A = T[T.country.str.startswith("Australia") & (T.year >= 1969)]
    zones = {
        "New South Wales": "Sydney",
        "Victoria": "Melbourne",
        "Queensland": "Brisbane",
        "South Australia": "Adelaide",
        "Western Australia": "Perth",
        "Tasmania": "Hobart",
        "Northern Territory": "Darwin",
        "Australian Capital Territory": "Sydney",
    }
    lower = {"Adelaide": 570, "Darwin": 570, "Perth": 480}
    A = pd.DataFrame(
        dict(
            place=A.region,
            year=A.year,
            month=A.month,
            n=A.killed,
            ahead=[
                ahead("Australia/" + zones[s], y, m, lower.get(zones[s], 600))
                for s, y, m in zip(A.region, A.year, A.month)
            ],
            region=np.where(
                A.region.isin(["Western Australia", "Northern Territory", "Tasmania"]),
                "no change in 1971",
                "since 1971",
            ),
            register="Australia, 1969 to 1978",
        )
    )
    return pd.concat([I, A])


def europe():
    T = pd.read_csv(TYPED / "road_deaths_europe.csv")
    T = T[T.country.isin(ZONES)].rename(columns={"country": "register", "killed": "n"})
    lower = {"Finland": 120}
    T["ahead"] = [ahead(ZONES[c], y, m, lower.get(c, 60)) for c, y, m in zip(T.register, T.year, T.month)]
    return T[["register", "year", "month", "n", "ahead"]].assign(place=T.register, region="all")


def national():
    """Records collected for the winters with the clock ahead (07b_winters.py), whole calendar years"""
    W = pd.read_csv(TYPED / "road_deaths_winters.csv").rename(columns={"killed": "n"})
    W = W[W.record.isin(NATIONAL)]
    W = W[W.groupby(["record", "year"]).month.transform("nunique") == 12]
    return W[["place", "year", "month", "n"]].assign(
        ahead=[ahead(NATIONAL[c][0], y, m, NATIONAL[c][1]) for c, y, m in zip(W.record, W.year, W.month)],
        region="all",
        register=W.record,
    )


def read():
    T = pd.concat(
        [
            brazil(),
            mexico(),
            australia(),
            united_states(),
            united_states_since_1975(),
            europe(),
            forum(),
            chile(),
            typed(),
            national(),
        ],
        ignore_index=True,
    )
    T = T[~T.year.isin([2020, 2021])]
    T["place"] = T.place.astype(str)
    T.to_parquet(DERIVED / "registers.parquet")
    print(
        T.groupby("register")
        .agg(
            deaths=("n", "sum"),
            on_foot=("foot", "sum"),
            first=("year", "min"),
            last=("year", "max"),
            places=("place", "nunique"),
        )
        .to_string()
    )


VARIANTS = {
    "no drift": (0, 1),
    "one wave": (1, 1),
    "two waves": (2, 1),
    "one wave, curved": (1, 2),
    "two waves, curved": (2, 2),
}
SOUTHERN = {
    "Brazil",
    "Australia",
    "Australia, 1969 to 1978",
    "New Zealand",
    "Chile",
    "Namibia",
}  # years from July to June
SIDE_BY_SIDE = {
    "Brazil",
    "Australia",
    "Australia, 1969 to 1978",
    "United States, 1962 to 1973",
    ONCE,
}  # places with and without a change in the same month
APART = ["Colombia", "Iran", "Australia, 1969 to 1978"]  # shown, not put together with the others
SWITCHES_TOO = {
    "United States",
    "Mexico",
    "Brazil",
    "Australia",
    "Great Britain",
    "France",
    "Israel",
    "Lithuania",
    "Estonia",
}  # also among the records of the switches (06)
SHIFTS = range(2, 11)


def one_register(T, register, variant, shift=0, who="n"):
    T = T[T.register == register].copy()
    T["others"] = T.n - T.foot
    waves, power = VARIANTS[variant]
    T["year_of"] = T.year + (T.month >= 7) if register in SOUTHERN else T.year
    T["season"], T["time"] = (
        T.place + "_" + T.month.astype(int).astype(str),
        T.place + "_" + T.year_of.astype(int).astype(str),
    )
    T["single"] = T.year * 100 + T.month
    t, linear = (T.year + T.month / 12 - T.year.mean()) / 10, []
    regions = sorted(T.region.unique())[1:] if register in SIDE_BY_SIDE else ["all"]
    for r in regions:
        for i in range(1, waves + 1):
            for name, f in (("cos", np.cos), ("sin", np.sin)):
                for p in range(1, power + 1):
                    c = f"{name}{i}_{p}_{r}"
                    T[c] = np.where(T.region == r, t**p * f(2 * np.pi * i * (T.month - 0.5) / 12), 0.0)
                    linear.append(c)
    if register in MUSLIM:
        F = clocks.feast_days()
        for kind in ("ramadan", "feast"):
            T[kind] = [F.get((kind, int(y), int(m)), 0) / 10 for y, m in zip(T.year, T.month)]
            linear.append(kind)
    if shift:  # a made-up law: the same years with the pattern of the clock moved by some months
        fake = (
            T[["place", "year_of", "month", "ahead"]]
            .assign(month=(T.month - 1 + shift) % 12 + 1)
            .rename(columns={"ahead": "fake"})
        )
        T = T.merge(fake, on=["place", "year_of", "month"])
        T["true"], T["ahead"] = T.ahead, T.fake
        linear.append("true")
    return poisson_model(
        T,
        who,
        ["season", "time"] + (["single"] if register in SIDE_BY_SIDE else []),
        linear,
        clusters=("time", "place", "year_of"),
    )


def estimates(T, names, who="n"):
    """The mean of the five models for every register, with the error found at made-up laws"""
    done, out = (
        run(
            T,
            {(r, v, s): (one_register, r, v, s, who) for r in names for v in VARIANTS for s in [0, *SHIFTS]},
            14,
        ),
        {},
    )
    for r in names:
        models = {}
        for v in VARIANTS:
            fake = [
                done[(r, v, s)] for s in SHIFTS
            ]  # a pattern that is the mirror image of the true one cannot be told from it and has no error to speak of
            scatter = float(np.sqrt(np.mean([q["log"] ** 2 for q in fake if q["se"] < 1])))
            models[v] = done[(r, v, 0)] | dict(
                se=max(done[(r, v, 0)]["se"], scatter),
                se_model=done[(r, v, 0)]["se"],
                made_up_scatter=scatter,
            )
        Z = T[T.register == r]
        deaths = (Z.n - Z.foot if who == "others" else Z[who]).sum()
        out[r] = average(list(models.values())) | dict(
            deaths=int(deaths),
            places=int(Z.place.nunique()),
            first=int(Z.year.min()),
            last=int(Z.year.max()),
            models=models,
        )
        print(
            f"{r.split(',')[0]}, {out[r]['first']} to {out[r]['last']}, {out[r]['deaths']:,} road deaths: {say(out[r])} | "
            + "; ".join(
                f"{v} {say(m)} [made-up {percent(m['made_up_scatter']):.1f}, model {percent(m['se_model']):.1f}]"
                for v, m in models.items()
            ),
            flush=True,
        )
    return out


def on_foot():
    T = pd.read_parquet(DERIVED / "registers.parquet")
    names, out = (
        [
            r
            for r in T.register.unique()
            if T.foot[T.register == r].notna().all() and r not in (ONCE, QUINTANA_ROO)
        ],
        {},
    )
    for who, name in (("foot", "on foot"), ("others", "not on foot")):
        out[name] = estimates(T, names, who)
        out[name]["together"] = together([out[name][r] for r in names]) | dict(
            deaths=sum(out[name][r]["deaths"] for r in names), registers=len(names)
        )
        print(
            f"{name}, {len(names)} registers together, {out[name]['together']['deaths']:,} deaths: {say(out[name]['together'])}",
            flush=True,
        )
    write("registers_on_foot", out)


def fit():
    T = pd.read_parquet(DERIVED / "registers.parquet")
    names = [r for r in T.register.unique() if r != QUINTANA_ROO]
    out = estimates(T, names)
    I = T[T.register == "Iran"].pivot(index="year", columns="month", values="n")
    out["Iran"]["months 1 to 6 for each death in months 7 to 10"] = {
        int(y): float(v) for y, v in (I[range(1, 7)].sum(axis=1) / I[range(7, 11)].sum(axis=1)).items()
    }
    main = [r for r in names if r not in [*APART, ONCE]]
    out["together"] = together([out[r] for r in main]) | dict(
        deaths=sum(out[r]["deaths"] for r in main),
        registers=len(main),
        countries=len({r.split(",")[0] for r in main}),
    )
    elsewhere = [r for r in main if r.split(",")[0] not in SWITCHES_TOO]
    weight = {r: 1 / (out[r]["se"] ** 2 + out["together"]["tau"] ** 2) for r in main}
    out["share of the weight, countries of the switches"] = {
        c: sum(v for r, v in weight.items() if r.split(",")[0] == c) / sum(weight.values())
        for c in sorted(SWITCHES_TOO)
    }
    sets = {
        "together with the three shown apart": [*main, *APART],
        "together, countries without switches in the crash records": elsewhere,
        "together, American states with one change": [
            ONCE if r == "United States, 1962 to 1973" else r for r in main
        ],
    }
    for name, members in sets.items():
        out[name] = together([out[r] for r in members]) | dict(
            registers=len(members), countries=len({r.split(",")[0] for r in members})
        )
        print(f"{name} ({len(members)}, {out[name]['countries']} countries): {say(out[name])}", flush=True)
    print(
        f"{len(main)} registers of {out['together']['countries']} countries together, {out['together']['deaths']:,} deaths:",
        say(out["together"]),
        f"tau {percent(out['together']['tau']):.1f} %",
    )
    write("registers", out)


CRASHES = {
    "United States": "United States, 1975 to 2024",
    "Mexico": "Mexico",
    "Brazil": "Brazil",
    "Australia": "Australia",
}
SOUTH_ZONES = {"America/Sao_Paulo", "America/Campo_Grande", "America/Cuiaba"}


def midday():
    """The models of the registers for the fatal crashes of the four large records with a change of the law,
    by time zone and month: the whole day, and midday and afternoon, whose light no law changed"""
    X, out = load(list(CRASHES), switch_weeks=True), {}
    X = X[X.tz != "America/Cancun"]
    part, P = whole_day(X.after_sunset, X.after_sunrise), []
    for name, q in (
        ("whole day", np.ones(len(X), bool)),
        ("midday and afternoon", np.asarray(part == "midday and afternoon")),
    ):
        for c, register in CRASHES.items():
            Z = X[q & (X.country == c).values]
            T = (
                Z.groupby([Z.tz, Z.d.dt.year.rename("year"), Z.d.dt.month.rename("month")])
                .size()
                .unstack(["year", "month"], fill_value=0)
                .stack(["year", "month"], future_stack=True)
                .rename("n")
                .reset_index()
            )
            clock = {
                z: [
                    ZoneInfo(z).utcoffset(datetime(y, m, 15)).total_seconds() / 60
                    for y in range(int(T.year.min()), int(T.year.max()) + 1)
                    for m in (1, 7)
                ]
                for z in T.tz.unique()
            }
            standard = {z: min(v) for z, v in clock.items() if max(v) - min(v) <= 60}
            T = T[T.tz.isin(list(standard))]
            T["ahead"] = [ahead(z, y, m, standard[z]) for z, y, m in zip(T.tz, T.year, T.month)]
            T["region"] = (
                np.where(T.tz.isin(SOUTH_ZONES), "south", "north")
                if c == "Brazil"
                else np.where(
                    T.tz.isin(["Australia/Brisbane", "Australia/Perth", "Australia/Darwin"]),
                    "without",
                    "with",
                )
                if c == "Australia"
                else "all"
            )
            P.append(T.rename(columns={"tz": "place"}).assign(register=register, foot=0, kind=name))
    P = pd.concat(P, ignore_index=True)
    P = P[~P.year.isin([2020, 2021])]
    for name in ("whole day", "midday and afternoon"):
        r = estimates(P[P.kind == name], list(CRASHES.values()))
        out[name] = r | {"together": together(list(r.values()))}
        print(f"{name}, four countries together: {say(out[name]['together'])}", flush=True)
    write("registers_midday", out)


def _step_without(D, country, spring, weeks, year):
    """The step of the whole day at the switches of a country without those of one year"""
    S = __import__("importlib").import_module("06_total_number")
    rows = S.around_switches
    S.around_switches = lambda *a, **k: (
        lambda q: q[~q.switch.str.startswith(str(year))].reset_index(drop=True)
    )(rows(*a, **k))
    try:
        return S.one_step(D[0], country, spring, weeks, "whole day")
    finally:
        S.around_switches = rows


def _years_without(D, register, variant, year):
    return one_register(D[1][D[1].year != year], register, variant)


def both():
    S, T, out = (
        __import__("importlib").import_module("06_total_number"),
        pd.read_parquet(DERIVED / "registers.parquet"),
        {},
    )
    same = CRASHES
    D = (S.daily(), T)
    years = {
        c: sorted(
            set(int(d.year) for clock, _ in D[0][c] for d in clock.index[clock.diff().abs() > 0])
            - {2020, 2021}
        )
        for c in same
    }
    jobs = {
        (c, y, "step", s, w): (_step_without, c, s, w, y)
        for c in same
        for y in years[c]
        for s in (True, False)
        for w in S.WEEKS
    }
    jobs |= {
        (c, y, "years", v): (_years_without, same[c], v, y) for c in same for y in years[c] for v in VARIANTS
    }
    done = run(D, jobs, 15)
    for c in same:
        A = np.array(
            [
                [
                    np.mean([done[(c, y, "step", s, w)]["log"] for s in (True, False) for w in S.WEEKS]),
                    np.mean([done[(c, y, "years", v)]["log"] for v in VARIANTS]),
                ]
                for y in years[c]
            ]
        )
        out[f"correlation, {c}"] = float(np.corrcoef(A.T)[0, 1])
        print(
            f"{c}: correlation of the two estimates over {len(A)} years left out one by one {out[f'correlation, {c}']:+.2f}",
            flush=True,
        )
    steps, registers = json.load(open(RESULTS / "steps.json")), json.load(open(RESULTS / "registers.json"))
    foot = json.load(open(RESULTS / "registers_on_foot.json"))
    for name, a, b in (
        ("all", steps["whole day"], registers["together"]),
        ("without the United States", None, None),
        ("on foot", steps["somebody on foot"], foot["on foot"]["together"]),
        ("not on foot", steps["nobody on foot"], foot["not on foot"]["together"]),
    ):
        if a is None:
            others = [
                v
                for k, v in registers.items()
                if isinstance(v, dict)
                and "models" in v
                and not k.startswith("United States")
                and k not in APART
            ]
            a, b = {"together": steps["whole day"]["without the United States"]}, together(others)
        out[name] = {"step": a["together"], "years": b, "both": together([a["together"], b])}
        print(f"{name}: step {say(a['together'])}, years {say(b)}, both {say(out[name]['both'])}")
    write("whole_day", out)


if __name__ == "__main__":
    for mode in sys.argv[1:] or ["read", "fit", "midday", "on_foot", "both"]:
        globals()[mode]()
