"""Reads the published files into one table a source in data/derived/.

Every table has: d = day, m = minute of the day on the legal clock, lat, lon, tz = time zone (IANA), and the
numbers of dead, hurt and people on foot where the source has them.
usage: 01_read_records.py [places united_states mexico brazil mexico_cities brazil_highways california russia
kazakhstan uruguay australia great_britain france europe norway norway_traffic] (default: all, in this order)
"""

import gzip
import io
import json
import re
import shutil
import sqlite3
import sys
import unicodedata
import zipfile
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from paths import DERIVED, RAW

number = lambda s: pd.to_numeric(s, errors="coerce")
ROAD = "^V[0-8]"  # ICD-10 V01-V89, traffic and transport accidents on land


# ---------------------------------------------------------------- places
def _ring(c):
    x, y = np.array(c, float)[:, :2].T
    a = x[:-1] * y[1:] - x[1:] * y[:-1]
    A = a.sum() / 2
    return A, ((x[:-1] + x[1:]) * a).sum() / (6 * A), ((y[:-1] + y[1:]) * a).sum() / (6 * A)


def places():
    """Municipalities with centre, state, time zone at the centre and population"""
    from timezonefinder import TimezoneFinder

    tf = TimezoneFinder()
    B = pd.read_csv(RAW / "municipios.csv")
    B["mun"] = B.codigo_ibge // 10
    B["tz"] = [tf.timezone_at(lng=x, lat=y) for x, y in zip(B.longitude, B.latitude)]
    B = B.set_index("mun")[["latitude", "longitude", "codigo_uf", "tz"]]
    B.columns = ["lat", "lon", "state", "tz"]
    census = json.load(open(RAW / "ibge_pop2022.json"))[0]["resultados"][0]["series"]
    B["people"] = pd.Series({int(s["localidade"]["id"]) // 10: float(s["serie"]["2022"]) for s in census})
    B.to_parquet(DERIVED / "places_brazil.parquet")
    rows = []
    for f in sorted((RAW / "mx_map").glob("*.json")):
        for q in json.load(open(f))["features"]:
            g, p = q["geometry"], q["properties"]
            parts = g["coordinates"] if g["type"] == "MultiPolygon" else [g["coordinates"]]
            A, x, y = max((_ring(c[0]) for c in parts), key=lambda r: abs(r[0]))  # centre of the largest part
            rows.append(
                (
                    int(p["cve_ent"]) * 1000 + int(p["cve_mun"]),
                    int(p["cve_ent"]),
                    y,
                    x,
                    float(p.get("pob_total") or np.nan),
                    tf.timezone_at(lng=x, lat=y),
                )
            )
    M = pd.DataFrame(rows, columns=["mun", "state", "lat", "lon", "people", "tz"]).set_index("mun")
    M.to_parquet(DERIVED / "places_mexico.parquet")
    print(f"places: {len(B):,} municipalities in Brazil, {len(M):,} in Mexico")


# ---------------------------------------------------------------- United States
def _fars_table(z, name, columns=None):
    name = next(n for n in z.namelist() if n.split("/")[-1].upper() == name)
    clean = lambda c: c.replace("\ufeff", "").replace("ï»¿", "").strip().upper()
    return pd.read_csv(
        z.open(name),
        encoding="latin1",
        low_memory=False,
        usecols=(lambda c: clean(c) in columns) if columns else None,
    ).rename(columns=clean)


def _fars(y):
    z = zipfile.ZipFile(RAW / f"fars/{y}.zip")
    A = _fars_table(z, "ACCIDENT.CSV")
    P = _fars_table(z, "PERSON.CSV", ("ST_CASE", "PER_TYP", "INJ_SEV", "AGE"))
    P = P[P.PER_TYP == (3 if y <= 1981 else 5)]  # people on foot, without cyclists
    on_foot = P.assign(killed=P.INJ_SEV == 4).groupby("ST_CASE").killed.agg(["size", "sum"])
    get = lambda *c: next((number(A[k]) for k in c if k in A), pd.Series(np.nan, A.index))
    year, hour, minute = get("YEAR"), get("HOUR"), get("MINUTE")
    year = year.where(year > 100, year + 1900)
    lat, lon = get("LATITUDE"), get("LONGITUD", "LONGITUDE")
    kind = get("RUR_URB") if y >= 2015 else get("ROAD_FNC") if y >= 1987 else pd.Series(np.nan, A.index)
    urban = (
        (kind == 2).where(kind.isin([1, 2])) if y >= 2015 else kind.between(11, 19).where(kind.between(1, 19))
    )
    light = get("LGT_COND")  # 2 dark, not lighted; 3 dark, lighted
    X = pd.DataFrame(
        dict(
            d=pd.to_datetime(dict(year=year, month=get("MONTH"), day=get("DAY")), errors="coerce"),
            m=(hour * 60 + minute).where(hour.between(0, 23) & minute.between(0, 59)),
            state=get("STATE"),
            county=get("COUNTY"),
            lat=lat,
            lon=lon,
            dead=get("FATALS"),
            foot=A.ST_CASE.map(on_foot["size"]).fillna(0),
            foot_dead=A.ST_CASE.map(on_foot["sum"]).fillna(0),
            year=y,
            urban=urban.astype(float),
            lit=(light == 3).where(light.isin([2, 3])).astype(float),
        )
    )
    age = number(P.AGE)
    W = P[P.INJ_SEV == 4].assign(age=age.where(age < (98 if y <= 2008 else 998)))  # above: unknown
    return X, W[["ST_CASE", "age"]].merge(
        X[["d", "m", "state", "county"]].assign(ST_CASE=A.ST_CASE), on="ST_CASE"
    ).drop(columns="ST_CASE")


def united_states():
    """All fatal crashes since 1975. Longitude, zone and county_lat: median position of the crashes with
    coordinates (since 2002) of the county; latitude: mean of the crashes with coordinates of the state.
    Alaska is used only for the comparison of light and dark nights. A second table has one row for every
    person killed on foot, with the age"""
    from timezonefinder import TimezoneFinder

    with ProcessPoolExecutor(6) as pool:
        X, W = (pd.concat(v, ignore_index=True) for v in zip(*pool.map(_fars, range(1975, 2025))))
    X["place"] = X.state * 1000 + X.county
    inside = X.lat.between(24, 50) & X.lon.between(-125, -66) | (X.state == 2) & X.lat.between(
        51, 72
    ) & X.lon.between(-180, -129)
    C = X[(X.year >= 2002) & inside].groupby("place")[["lat", "lon"]].median()
    tf = TimezoneFinder()
    C["tz"] = [tf.timezone_at(lng=o, lat=a) for a, o in zip(C.lat, C.lon)]
    X["lat"] = X.state.map(X.lat.where(X.lat.between(18, 72)).groupby(X.state).mean())
    X = X.drop(columns="lon").join(C[["lon", "tz"]], on="place").join(C.lat.rename("county_lat"), on="place")
    X[
        [
            "d",
            "m",
            "state",
            "place",
            "lat",
            "county_lat",
            "lon",
            "tz",
            "dead",
            "foot",
            "foot_dead",
            "urban",
            "lit",
        ]
    ].to_parquet(DERIVED / "united_states.parquet")
    W["place"] = W.state * 1000 + W.county
    W = W.join(X.groupby("place")[["lat", "lon", "tz"]].first(), on="place").drop(columns="county")
    W.to_parquet(DERIVED / "united_states_on_foot.parquet")
    print(
        f"united_states: {len(X):,} fatal crashes, {int(X.dead.sum()):,} deaths; {len(W):,} people killed on foot"
    )


# ---------------------------------------------------------------- Mexico, death certificates
MX_FIELDS = {
    "ENT_OCURR": "state",
    "MUN_OCURR": "town",
    "CAUSA_DEF": "cause",
    "EDAD": "age",
    "DIA_OCURR": "day",
    "MES_OCURR": "month",
    "ANIO_OCUR": "year",
    "HORAS": "hour",
    "MINUTOS": "minute",
    "SITIO_OCUR": "site",
}


def _tables(z):
    """The table of deaths inside an archive, also inside archives in it; catalogues and descriptions are
    skipped"""
    for k in z.namelist():
        low = k.lower()
        if low.endswith(".zip"):
            yield from _tables(zipfile.ZipFile(io.BytesIO(z.read(k))))
        elif low.endswith((".csv", ".txt")) and z.getinfo(k).file_size > 5e6:
            yield z, k


def _defun(path):
    P = []
    for z, k in _tables(zipfile.ZipFile(path)):
        head = z.open(k).readline().decode("latin1").replace("\ufeff", "").replace("ï»¿", "")
        sep = max(",|;\t", key=head.count)
        names = [c.strip().strip('"').strip() for c in head.split(sep)]
        use = {c: MX_FIELDS[c.upper()] for c in names if c.upper() in MX_FIELDS}
        for c in pd.read_csv(
            z.open(k), sep=sep, dtype=str, encoding="latin1", chunksize=400000, on_bad_lines="skip"
        ):
            c.columns = names[: len(c.columns)]
            c = c[list(use)].rename(columns=use)
            n = c.drop(columns="cause").apply(number)
            age_ok = n.age.between(4001, 4120) if n.age.max() > 1000 else n.age >= 1
            q = (
                age_ok
                & n.hour.between(0, 23)
                & n.minute.between(0, 59)
                & c.cause.str.strip().str.upper().str.contains(ROAD)
            )
            c, n = c[q], n[q]
            P.append(
                pd.DataFrame(
                    dict(
                        d=pd.to_datetime(
                            dict(year=n.year.where(n.year.between(1997, 2026)), month=n.month, day=n.day),
                            errors="coerce",
                        ),
                        m=n.hour * 60 + n.minute,
                        mun=n.state * 1000 + n.town.where(n.town < 900, 0),
                        cause=c.cause.str.strip().str.upper().str[:3],
                        age=n.age - 4000,
                        scene=n.site.isin([10, 12]),
                    )
                )
            )  # 10 public road, 12 other place; 11 home; 1 to 9 hospitals and clinics
    return pd.concat(P).dropna(subset=["d", "mun"])


def mexico():
    """Road deaths by the death certificate; before 2004 the place of death is not on record"""
    with ProcessPoolExecutor(3) as pool:
        X = pd.concat(pool.map(_defun, sorted((RAW / "inegi").glob("DEFUN_*.zip"))), ignore_index=True)
    X = X.join(pd.read_parquet(DERIVED / "places_mexico.parquet"), on="mun").dropna(subset=["tz", "lat"])
    X.to_parquet(DERIVED / "mexico.parquet")
    print(
        f"mexico: {len(X):,} road deaths with a time and a place, {X.d.min():%Y-%m-%d} to {X.d.max():%Y-%m-%d}"
    )


# ---------------------------------------------------------------- Brazil, death certificates
def _sim(y):
    use = {
        "DTOBITO": "d",
        "HORAOBITO": "time",
        "CODMUNOCOR": "mun",
        "LOCOCOR": "site",
        "CAUSABAS": "cause",
        "IDADE": "age",
        "SEXO": "sex",
        "TIPOBITO": "kind",
    }
    z = zipfile.ZipFile(RAW / f"sim/{y}.zip")
    name = next(k for k in z.namelist() if k.lower().endswith(".csv"))
    head = z.open(name).readline().decode("latin1")
    sep = ";" if head.count(";") > head.count(",") else ","
    P = []
    for c in pd.read_csv(
        z.open(name),
        sep=sep,
        usecols=lambda q: q.strip().upper() in use,
        dtype=str,
        encoding="latin1",
        chunksize=500000,
    ):
        c.columns = [use[q.strip().upper()] for q in c.columns]
        c = c[c.cause.str.strip().str.upper().str.contains(ROAD, na=False)]
        age = number(c.age)
        c = c[age.between(401, 599) & (number(c.kind) != 1)]  # from one year of age; no stillbirths
        t = (
            c.time.str.strip().str.replace(":", "", regex=False).str.zfill(4)
        )  # leading zeros are missing in some years
        hour, minute, mun = number(t.str[:2]), number(t.str[2:4]), number(c.mun)
        P.append(
            pd.DataFrame(
                dict(
                    d=pd.to_datetime(c.d.str.strip().str.zfill(8), format="%d%m%Y", errors="coerce"),
                    m=(hour * 60 + minute).where(hour.between(0, 23) & minute.between(0, 59)),
                    mun=mun.where(mun < 1e6, mun // 10),
                    cause=c.cause.str.strip().str.upper().str[:3],
                    age=number(c.age) - 400,
                    sex=number(c.sex),
                    scene=number(c.site).isin([4, 5]),
                )
            )
        )  # 4 public road, 5 other
    return pd.concat(P).dropna(subset=["d", "m", "mun"])


def brazil():
    """Road deaths by the death certificate, 2006 to 2024 (earlier files hold no hour)"""
    with ProcessPoolExecutor(5) as pool:
        X = pd.concat(pool.map(_sim, range(2006, 2025)), ignore_index=True)
    X = X.join(pd.read_parquet(DERIVED / "places_brazil.parquet"), on="mun").dropna(subset=["tz", "lat"])
    X.to_parquet(DERIVED / "brazil.parquet")
    print(f"brazil: {len(X):,} road deaths with a time and a place")


# ---------------------------------------------------------------- police records of Mexico's cities, Brazil's highways, California
def _atus(y):
    b = zipfile.ZipFile(RAW / "atus/atus_anual_csv_1997_2025.zip").open(
        f"conjunto_de_datos/atus_anual_{y}.csv"
    )
    wanted = {
        "CVE_ENT",
        "CVE_MUN",
        "ANIO",
        "MES",
        "ID_HORA",
        "ID_MINUTO",
        "ID_DIA",
        "PEATMUERTO",
        "PEATHERIDO",
    }
    clean = lambda c: c.replace("\ufeff", "").strip().upper()
    X = pd.read_csv(
        b,
        dtype=str,
        encoding="utf8",
        encoding_errors="replace",
        on_bad_lines="skip",
        usecols=lambda c: clean(c) in wanted or clean(c).endswith(("MUERTO", "HERIDO")),
    )
    X.columns = [clean(c) for c in X.columns]
    n = {c: number(X[c].str.strip()) for c in X.columns}
    total = lambda s: sum(n[c].fillna(0).clip(lower=0) for c in X.columns if c.endswith(s))
    d = pd.to_datetime(
        dict(year=n["ANIO"], month=n["MES"], day=n["ID_DIA"].where(n["ID_DIA"] < 32)), errors="coerce"
    )
    m = (n["ID_HORA"] * 60 + n["ID_MINUTO"]).where(
        n["ID_HORA"].between(0, 23) & n["ID_MINUTO"].between(0, 59)
    )
    return pd.DataFrame(
        dict(
            d=d,
            m=m.where(m > 0),
            mun=n["CVE_ENT"] * 1000 + n["CVE_MUN"],
            dead=total("MUERTO"),
            hurt=total("HERIDO"),
            foot=n["PEATMUERTO"].fillna(0).clip(lower=0) + n["PEATHERIDO"].fillna(0).clip(lower=0),
        )
    ).dropna(subset=["d", "m", "mun"])


def mexico_cities():
    """Crashes in urban and suburban areas, 1997 to 2025"""
    with ProcessPoolExecutor(5) as pool:
        X = pd.concat(pool.map(_atus, range(1997, 2026)), ignore_index=True)
    X = X.join(pd.read_parquet(DERIVED / "places_mexico.parquet")[["lat", "lon", "tz"]], on="mun").dropna(
        subset=["tz"]
    )
    X.to_parquet(DERIVED / "mexico_cities.parquet")
    print(f"mexico_cities: {len(X):,} crashes, {int(((X.dead > 0) | (X.hurt > 0)).sum()):,} with a casualty")


UF = {
    "RO": 11,
    "AC": 12,
    "AM": 13,
    "RR": 14,
    "PA": 15,
    "AP": 16,
    "TO": 17,
    "MA": 21,
    "PI": 22,
    "CE": 23,
    "RN": 24,
    "PB": 25,
    "PE": 26,
    "AL": 27,
    "SE": 28,
    "BA": 29,
    "MG": 31,
    "ES": 32,
    "RJ": 33,
    "SP": 35,
    "PR": 41,
    "SC": 42,
    "RS": 43,
    "MS": 50,
    "MT": 51,
    "GO": 52,
    "DF": 53,
}


def _prf(y):
    z = zipfile.ZipFile(RAW / f"prf/{y}.zip")
    b = z.read(next(n for n in z.namelist() if n.lower().endswith("csv")))
    head = b[:300].decode("latin1")
    X = pd.read_csv(
        io.BytesIO(b),
        sep=";" if head.count(";") > head.count(",") else ",",
        encoding="latin1",
        dtype=str,
        on_bad_lines="skip",
    )
    s = X.data_inversa.str.strip()
    d = pd.to_datetime(s, format="%Y-%m-%d", errors="coerce")
    for f in ("%d/%m/%Y", "%d/%m/%y"):
        d = d.fillna(pd.to_datetime(s, format=f, errors="coerce"))
    t = X.horario.str.extract(r"^\s*(\d{1,2}):(\d{2})").astype(float)
    n = lambda c: number(X[c]).fillna(0).astype("int16")
    m = t[0] * 60 + t[1]
    return pd.DataFrame(
        dict(
            d=d,
            m=m.where(m > 0),
            state=X.uf.str.strip().map(UF),
            dead=n("mortos"),
            bad=n("feridos_graves"),
            light=n("feridos_leves"),
        )
    )


def brazil_highways():
    """Crashes on federal highways, Federal Highway Police, 2007 to 2026; positions by state"""
    with ProcessPoolExecutor(5) as pool:
        X = pd.concat(pool.map(_prf, range(2007, 2027)), ignore_index=True)
    X.to_parquet(DERIVED / "brazil_highways.parquet")
    print(f"brazil_highways: {len(X):,} crashes, {int(X.dead.sum()):,} deaths")


def california():
    """Crashes reported to the police, 2001 to 2020 (SWITRS)"""
    base = RAW / "switrs/switrs.sqlite"
    if not base.exists():
        with gzip.open(str(base) + ".gz") as a, open(base, "wb") as b:
            shutil.copyfileobj(a, b, 1 << 24)
    c = sqlite3.connect(f"file:{base}?mode=ro", uri=True)
    q = pd.read_sql_query(
        "select collision_date d, collision_time t, county_city_location place, killed_victims dead, "
        "injured_victims hurt, latitude lat, longitude lon from collisions",
        c,
    )
    h = q.t.astype(str).str.extract(r"^(\d{1,2}):(\d{2})").astype(float)
    X = pd.DataFrame(
        dict(
            d=pd.to_datetime(q.d, errors="coerce"),
            m=h[0] * 60 + h[1],
            county=q.place.astype(str).str.zfill(4).str[:2],
            dead=number(q.dead).fillna(0),
            hurt=number(q.hurt).fillna(0),
            lat=number(q.lat),
            lon=-number(q.lon).abs(),
        )
    )
    X.to_parquet(DERIVED / "california.parquet")
    print(f"california: {len(X):,} crashes")


# ---------------------------------------------------------------- Russia, Kazakhstan, Uruguay, Australia
def _russian_region(path):
    from timezonefinder import TimezoneFinder

    z = zipfile.ZipFile(path)
    rows = []
    for q in json.loads(z.read(z.namelist()[0]))["features"]:
        p = q["properties"]
        point = p.get("point") or {}
        rows.append(
            (
                p["datetime"],
                point.get("lat"),
                point.get("long"),
                p.get("dead_count") or 0,
                p.get("injured_count") or 0,
                p.get("category"),
                p.get("light"),
            )
        )
    X = pd.DataFrame(rows, columns=["t", "lat", "lon", "dead", "hurt", "kind", "light"])
    region = path.name.split(".")[0]
    good = X.lat.between(41, 82) & (X.lon.between(19, 180) | (X.lon < -168))
    tf = TimezoneFinder()
    P = X.loc[good, ["lat", "lon"]].drop_duplicates()
    zones = pd.Series(
        [tf.timezone_at(lng=b, lat=a) for a, b in P.sample(min(200, len(P)), random_state=0).values]
    ).value_counts()
    X["tz"], X["area"] = (
        zones.index[0],
        region,
    )  # the most frequent zone of 200 crashes; by place in the two regions with several zones
    if zones.iloc[0] < 0.97 * zones.sum() and ("sakha" in region or "sakhalin" in region):
        m = {(a, b): tf.timezone_at(lng=b, lat=a) for a, b in P.values}
        X["tz"] = [m.get((a, b), zones.index[0]) for a, b in X[["lat", "lon"]].values]
    X.loc[~good, "lat"], X.loc[~good, "lon"] = X.lat.median(), X.lon.median()
    return X


def russia():
    """All crashes with a casualty, 2015 to January 2026. Crimea and Sevastopol are not used; the file for
    Sirius is empty"""
    files = [
        p
        for p in (RAW / "world/ru").glob("*.zip")
        if not any(k in p.name for k in ("krym", "sevastopol", "sirius"))
    ]
    with ProcessPoolExecutor(4) as pool:
        X = pd.concat(
            pool.map(_russian_region, sorted(files, key=lambda p: -p.stat().st_size)), ignore_index=True
        )
    t = pd.to_datetime(X.t, errors="coerce")
    X["d"], X["m"] = t.dt.normalize(), (t.dt.hour * 60 + t.dt.minute).astype(float)
    X["foot"] = X.kind.str.contains("Наезд на пешехода", na=False).astype(int)  # hitting a person on foot
    X["daylight"] = X.light.str.contains("Светлое", na=False)  # light noted by the police
    X = X.dropna(subset=["d", "m", "lat"])
    X[["area", "tz", "d", "m", "lat", "lon", "dead", "hurt", "foot", "daylight"]].to_parquet(
        DERIVED / "russia.parquet"
    )
    print(f"russia: {len(X):,} crashes in {X.area.nunique()} regions, {int(X.dead.sum()):,} deaths")


KZ_ZONES = {
    "1915": "Asia/Aqtobe",
    "1923": "Asia/Atyrau",
    "1927": "Asia/Oral",
    "1947": "Asia/Aqtau",
    "1943": "Asia/Qyzylorda",
    "1939": "Asia/Qostanay",
}


def _kazakh(X):
    X = X.drop_duplicates("objectid")
    t = X.fd1r05p1.str.split(":")
    Y = pd.DataFrame(
        dict(
            area="KZ " + X.area_code,
            tz=X.area_code.map(KZ_ZONES).fillna("Asia/Almaty"),
            d=(
                pd.to_datetime(X.rta_date, unit="ms") + pd.Timedelta(hours=6)
            ).dt.normalize(),  # the server keeps midnight at UTC+6
            m=number(t.str[0]) * 60 + number(t.str[1]),
            lat=X.lat,
            lon=X.lon,
            dead=X.fd1r13p2.fillna(0).astype(int),
            hurt=X.fd1r13p1.fillna(0).astype(int),
            foot=(X.fd1r08p1 == "05").astype(int),
        )
    )  # code list of the service: 01 collision, 05 person on foot hit
    return Y[Y.lat.between(40, 56) & Y.lon.between(46, 88)].dropna(subset=["d", "m"])


def kazakhstan():
    """Crashes with a death, and all recorded crashes"""
    X = _kazakh(pd.read_parquet(RAW / "world/kz_fatal.parquet"))
    X.to_parquet(DERIVED / "kazakhstan.parquet")
    parts = sorted((RAW / "world/kz_all").glob("*.parquet"))
    if parts:
        _kazakh(pd.concat([pd.read_parquet(p) for p in parts])).to_parquet(DERIVED / "kazakhstan_all.parquet")
    print(
        f"kazakhstan: {len(X):,} fatal crashes, {int(X.dead.sum()):,} deaths; {len(parts)} parts with all crashes"
    )


def uruguay():
    """People killed on the road, 2013 to 2019; places in metres (UTM zone 21 south); one row a crash (same
    minute and place)"""
    import pyproj

    P = []
    for y in range(2013, 2020):
        q = pd.read_csv(RAW / f"world/uy/{y}.csv", encoding="latin1")
        q.columns = [
            "t",
            "department",
            "town",
            "road",
            "kind",
            "vehicle",
            "role",
            "age",
            "sex",
            "days",
            "other",
            "place",
            "X",
            "Y",
        ][: len(q.columns)]
        q["t"] = pd.to_datetime(q.t, dayfirst="/" in str(q.t.iloc[0]), format="mixed", errors="coerce")
        P.append(q[q.t.dt.year == y])
    X = pd.concat(P)
    metres = [number(X[k].astype(str).str.replace(",", ".")) for k in ("X", "Y")]
    X["lon"], X["lat"] = pyproj.Transformer.from_crs(32721, 4326, always_xy=True).transform(
        *(v.values for v in metres)
    )
    X.loc[~(X.lat.between(-35.3, -30) & X.lon.between(-58.8, -53)), ["lat", "lon"]] = [-33.6, -56.0]
    X["foot"] = X.role.str.upper().str.startswith("PEAT").astype(int)
    g = X.groupby(["t", "lat", "lon"])
    X["dead"], X["foot"] = g.t.transform("size"), g.foot.transform("max")
    X = X.drop_duplicates(["t", "lat", "lon"])
    X = X.assign(
        d=X.t.dt.normalize(),
        m=(X.t.dt.hour * 60 + X.t.dt.minute).astype(float),
        area="Uruguay",
        tz="America/Montevideo",
    )
    X[["area", "tz", "d", "m", "lat", "lon", "dead", "foot"]].to_parquet(DERIVED / "uruguay.parquet")
    print(f"uruguay: {len(X):,} fatal crashes, {int(X.dead.sum()):,} deaths")


AUSTRALIA = {
    "NSW": ("Australia/Sydney", -33.2, 150.4),
    "VIC": ("Australia/Melbourne", -37.5, 145.0),
    "QLD": ("Australia/Brisbane", -25.0, 151.2),
    "SA": ("Australia/Adelaide", -34.8, 138.8),
    "WA": ("Australia/Perth", -31.8, 116.6),
    "TAS": ("Australia/Hobart", -42.1, 147.0),
    "NT": ("Australia/Darwin", -14.8, 132.3),
    "ACT": ("Australia/Sydney", -35.3, 149.1),
}


def australia():
    """People killed on the road; one row a crash. The number of a crash holds its day (state, year, month,
    day, count) until 2014; it is used where it agrees with the month, year and weekday given. Places are
    known by state only"""
    X = pd.read_excel(RAW / "world/au_fatalities_sep2026.xlsx", header=4, dtype=str)
    X.columns = [c.strip() for c in X.columns]
    crash = X["Crash ID"].str.strip()
    d = pd.to_datetime(crash.str[1:9], format="%Y%m%d", errors="coerce")
    agrees = (
        (d.dt.month == number(X.Month))
        & (d.dt.year == number(X.Year))
        & (d.dt.day_name() == X.Dayweek.str.strip())
    )
    t = X.Time.astype(str).str.extract(r"(\d+):(\d+)")
    X = X.assign(
        crash=crash,
        d=d.where(agrees),
        m=number(t[0]) * 60 + number(t[1]),
        area="AU " + X.State,
        foot=(X["Road User"].str.strip() == "Pedestrian").astype(int),
    )
    for i, k in enumerate(("tz", "lat", "lon")):
        X[k] = X.State.map({s: v[i] for s, v in AUSTRALIA.items()})
    g = X.groupby("crash")
    X["dead"], X["foot"] = g.crash.transform("size"), g.foot.transform("max")
    X = X.drop_duplicates("crash")
    X[["area", "tz", "d", "m", "lat", "lon", "dead", "foot"]].to_parquet(DERIVED / "australia.parquet")
    print(f"australia: {len(X):,} fatal crashes, {int(X.d.notna().sum()):,} with a day")


def _british(kind):
    """The columns needed from one of the two British files (1.5 and 1.0 GB), read in pieces"""
    use = {
        "collisions": [
            "collision_index",
            "location_easting_osgr",
            "location_northing_osgr",
            "collision_severity",
            "date",
            "time",
            "light_conditions",
            "local_authority_district",
            "speed_limit",
        ],
        "casualties": ["collision_index", "casualty_severity", "casualty_type"],
    }[kind]
    pieces = pd.read_csv(
        RAW / f"world/gb/{kind}_1979_latest.csv",
        usecols=use,
        chunksize=1500000,
        low_memory=False,
        dtype={"collision_index": str, "date": str, "time": str},
    )
    if kind == "collisions":
        return pd.concat(pieces, ignore_index=True)
    return pd.concat(
        [c[(c.casualty_type == 0) | (c.casualty_severity == 1)] for c in pieces], ignore_index=True
    )  # people on foot (0), killed (1)


def great_britain():
    """All crashes with a casualty reported to the police since 1979 (STATS19). Severity 1 fatal, 2 serious, 3
    slight; light 4 dark, lights lit, 5 lights unlit, 6 no lighting (code list of the ministry). Crashes
    without a place get the centre of their district (0.2 %)"""
    import pyproj

    with ProcessPoolExecutor(2) as pool:
        X, C = pool.map(_british, ("collisions", "casualties"))
    e, n = X.location_easting_osgr.astype(float), X.location_northing_osgr.astype(float)
    bad = ~(e.between(1, 700000) & n.between(1, 1300000))
    centre = pd.DataFrame(dict(e=e, n=n))[~bad].groupby(X.local_authority_district[~bad]).median()
    e[bad], n[bad] = (
        X.local_authority_district[bad].map(centre.e),
        X.local_authority_district[bad].map(centre.n),
    )
    X["lon"], X["lat"] = pyproj.Transformer.from_crs(27700, 4326, always_xy=True).transform(
        e.values, n.values
    )
    X["d"], X["m"] = (
        pd.to_datetime(X.date, format="%d/%m/%Y", errors="coerce"),
        number(X.time.str[:2]) * 60 + number(X.time.str[3:5]),
    )
    X["foot"] = X.collision_index.isin(set(C.collision_index[C.casualty_type == 0])).astype("int8")
    X["dead"] = (
        X.collision_index.map(C[C.casualty_severity == 1].groupby("collision_index").size())
        .fillna(0)
        .astype("int16")
    )
    X["lit"] = (X.light_conditions == 4).where(X.light_conditions.isin([4, 5, 6])).astype("float32")
    X["place"] = (
        X.local_authority_district.astype(int).astype(str) + np.where(X.speed_limit <= 40, " slow", " fast")
    ).astype("category")
    X["severity"], X["area"], X["tz"] = X.collision_severity.astype("int8"), "Great Britain", "Europe/London"
    X = X.dropna(subset=["d", "m", "lat", "lon"])
    X[["area", "tz", "d", "m", "lat", "lon", "dead", "foot", "severity", "lit", "place"]].to_parquet(
        DERIVED / "great_britain.parquet"
    )
    print(
        f"great_britain: {len(X):,} crashes, {int((X.severity == 1).sum()):,} fatal, {int(X.dead.sum()):,} deaths; {100 * bad.mean():.1f} % without a place"
    )


def _french_table(kind, year):
    """One of the yearly files; separators, quotes and the byte order mark differ between the years"""
    path = RAW / f"world/fr/{kind}_{year}.csv"
    with open(path, encoding="latin1") as file:
        head = file.readline()
    X = pd.read_csv(path, sep=max(";,\t", key=head.count), encoding="latin1", dtype=str, on_bad_lines="skip")
    X.columns = [c.replace("\u00ef\u00bb\u00bf", "").replace('"', "").strip().lower() for c in X.columns]
    X = X.rename(columns={"accident_id": "num_acc"})
    return X.assign(num_acc=X.num_acc.str.strip())


def _french_year(year):
    C, U = _french_table("caract", year), _french_table("usagers", year)
    figure = lambda s: number(s.astype(str).str.replace(",", ".").str.strip())
    injury, person = figure(U.grav), figure(U.catu)
    P = pd.DataFrame(dict(dead=injury == 2, bad=injury == 3, foot=person == 3)).groupby(U.num_acc).sum()
    y = figure(C.an)
    d = pd.to_datetime(
        dict(year=y.where(y > 100, 2000 + y), month=figure(C.mois), day=figure(C.jour)), errors="coerce"
    )
    clock = C.hrmn.str.strip()
    colon = clock.str.contains(":", na=False)
    hhmm = figure(clock.where(~colon))
    m = (figure(clock.str.split(":").str[0]) * 60 + figure(clock.str.split(":").str[1])).where(
        colon, hhmm // 100 * 60 + hhmm % 100
    )
    lat, lon = figure(C.lat), figure(C.long)
    if year < 2019:  # degrees times 100,000, departments times 10 (Corsica 201, 202)
        lat, lon = lat / 1e5, lon / 1e5
    department = C.dep.str.strip().str.upper()
    if year < 2019:
        department = department.map(
            lambda s: {"201": "2A", "202": "2B"}.get(s, s if s.startswith("97") else s[:-1].zfill(2))
        )
    X = pd.DataFrame(
        dict(
            num_acc=C.num_acc,
            d=d,
            m=m,
            lat=lat,
            lon=lon,
            department=department.str.zfill(2),
            light=figure(C.lum),
            town=figure(C["agg"]) == 2,
        )
    )
    return X.merge(P, left_on="num_acc", right_index=True)


def france():
    """All crashes with a casualty reported to the police (BAAC) in metropolitan France since 2005. Killed
    within 30 days (grav 2), in hospital for more than 24 hours (3), slightly hurt (4); on foot catu 3; light
    3 night without street lamps, 4 lamps not lit, 5 lamps lit (code list of the ministry). Crashes without a
    place get the middle of their department"""
    with ProcessPoolExecutor(6) as pool:
        X = pd.concat(pool.map(_french_year, range(2005, 2026)), ignore_index=True)
    X = X[~X.department.str.match("9[78]") & X.d.notna() & X.m.notna()]
    known = X.lat.between(41, 51.6) & X.lon.between(-5.6, 9.8)
    middle = X[known].groupby("department")[["lat", "lon"]].median()
    for k in ("lat", "lon"):
        X[k] = X[k].where(known, X.department.map(middle[k]))
    X["severity"] = np.select([X.dead > 0, X.bad > 0], [1, 2], 3).astype("int8")
    X["foot"], X["lit"] = (
        (X.foot > 0).astype("int8"),
        (X.light == 5).where(X.light.isin([3, 4, 5])).astype("float32"),
    )
    X["place"] = (X.department + np.where(X.town, " in towns", " outside towns")).astype("category")
    X["area"], X["tz"] = "France", "Europe/Paris"
    X[["area", "tz", "d", "m", "lat", "lon", "dead", "foot", "severity", "lit", "place"]].to_parquet(
        DERIVED / "france.parquet"
    )
    print(
        f"france: {len(X):,} crashes, {int((X.severity == 1).sum()):,} fatal, {int(X.dead.sum()):,} deaths; {100 * (1 - known.mean()):.0f} % without a place"
    )


# Records with a person killed or badly hurt: name, time zone, words for a street with and without lamps lit;
# middle of the parts of a country where the place is not on record
TOWNS = {"slovakia": "SK"}  # records with the name of the district only; land in GeoNames
EUROPE = {
    "belgium": (
        "Belgium",
        "Europe/Brussels",
        ["Nuit, éclairage public allumé"],
        ["Nuit sans éclairage public"],
    ),
    "catalonia": (
        "Catalonia",
        "Europe/Madrid",
        ["De nit, il·luminació artificial suficient", "De nit, il·luminació artificial insuficient"],
        ["De nit, sense llum artificial"],
    ),
    "madrid": ("Madrid", "Europe/Madrid", [], []),
    "poland": ("Poland", "Europe/Warsaw", [], []),
    "czechia": ("Czechia", "Europe/Prague", [], []),
    "slovakia": ("Slovakia", "Europe/Bratislava", [], []),
    "slovenia": ("Slovenia", "Europe/Ljubljana", [], []),
    "estonia": ("Estonia", "Europe/Tallinn", [], []),
    "lithuania": ("Lithuania", "Europe/Vilnius", [], []),
    "portugal": ("Portugal", "Europe/Lisbon", [], []),
    "rome": ("Rome", "Europe/Rome", [], []),
    "israel": ("Israel", "Asia/Jerusalem", [], []),
}


def _plain(name):
    """The name of a town in small letters without accents; an article behind a comma goes to the front,
    additions for the parts of a town are left out"""
    s = " ".join(reversed(name.lower().rsplit(", ", 1)))
    s = re.sub(r"\bm\.\s*(st\.)?| - okolie| - \d$", " ", s).replace(" n/", " nad ").replace("ł", "l")
    return re.sub(
        r"[^a-z]+", " ", "".join(c for c in unicodedata.normalize("NFD", s) if not unicodedata.combining(c))
    ).strip()


def _towns(land):
    """Latitude and longitude of the towns of a country by name; of several with one name the largest"""
    G = pd.read_csv(
        RAW / "world/geonames/cities500.zip",
        sep="\t",
        header=None,
        usecols=[1, 3, 4, 5, 8, 14],
        quoting=3,
        keep_default_na=False,
    )
    G = G[G[8] == land].sort_values(14)
    other = {_plain(n): (y, x) for names, y, x in zip(G[3], G[4], G[5]) for n in names.split(",")}
    return other | {_plain(n): (y, x) for n, y, x in zip(G[1], G[4], G[5])}


def europe():
    """Single crashes of further countries whose law did not change in the years on record. Where only the
    hour is known the crash is put into its middle: the evening hour then is the clock hour that lies in it
    for the most part. Crashes without coordinates get the middle of the crashes in the same town or district,
    else the place of the town, else the middle of the county, the region or the country"""
    for name, (country, tz, with_lamps, without) in EUROPE.items():
        path = RAW / f"world/europe/{name}"
        X = (
            pd.read_parquet(path.with_suffix(".parquet"))
            if path.with_suffix(".parquet").exists()
            else pd.read_csv(path.with_suffix(".csv"), low_memory=False)
        )
        n = len(X)
        if (
            "list_ok" in X
        ):  # Portugal: lists whose dates contradict the tables of the same report are left out
            X = X[X.list_ok == 1].reset_index(drop=True)
        d, value = pd.to_datetime(X.date), lambda s: number(s).astype(float)
        m = (
            value(X["minute" if "minute" in X else "minute_of_day"])
            if "minute" in X or "minute_of_day" in X
            else pd.Series(np.nan, X.index)
        )
        if "hour" in X:
            m = m.fillna(value(X.hour) * 60 + 30)
        if "time_step" in X:
            m += 30 * (value(X.time_step) == 60)
        lat, lon = (value(X[c]) if c in X else pd.Series(np.nan, X.index) for c in ("lat", "lon"))
        region = X.region.fillna("").astype(str) if "region" in X else pd.Series("", X.index)
        part = X.province.astype(str) if "province" in X else region
        part = part.where(part.str.strip() != "", region)
        town = (
            next((X[c] for c in ("municipality", "district") if c in X), part)
            .fillna("")
            .astype(str)
            .map(_plain)
        )
        known = lat.notna()
        near = part + "|" + town.where(town != "", "?" + X.index.astype(str))
        lat, lon = (c.fillna(c.groupby(near).transform("median")) for c in (lat, lon))
        if name in TOWNS:
            table = _towns(TOWNS[name])
            lat, lon = (
                c.fillna(town.map({k: v[i] for k, v in table.items()})) for c, i in ((lat, 0), (lon, 1))
            )
        by_town = lat.notna()
        for level in ([X.county.astype(str)] if "county" in X else []) + [part, pd.Series("", X.index)]:
            lat, lon = (c.fillna(c.groupby(level).transform("median")) for c in (lat, lon))
        light = X.light if "light" in X else pd.Series("", X.index)
        lit = pd.Series(np.select([light.isin(with_lamps), light.isin(without)], [1.0, 0.0], np.nan), X.index)
        kind = X.built_up.astype(str) if "built_up" in X else X.zone.astype(str) if "zone" in X else ""
        bad = (
            value(X.badly_hurt) > 0 if name != "lithuania" else pd.Series(False, X.index)
        )  # few and uneven over the years in the Lithuanian file
        Z = pd.DataFrame(
            dict(
                area=country,
                tz=tz,
                d=d,
                m=m,
                lat=lat,
                lon=lon,
                dead=value(X.killed).fillna(0).astype(int),
                foot=(value(X.on_foot) > 0).astype("int8"),
                severity=np.select([value(X.killed) > 0, bad], [1, 2], 3).astype("int8"),
                lit=lit.astype("float32"),
                place=((X.municipality.astype(str) if "municipality" in X else part) + " " + kind),
            )
        )
        Z["place"] = Z.place.astype("category")
        Z = Z[Z.d.notna() & Z.m.notna()]
        Z.to_parquet(DERIVED / f"{name}.parquet")
        print(
            f"{name}: {len(Z):,} crashes of {n:,}, {int((Z.severity == 1).sum()):,} fatal, {int(Z.dead.sum()):,} deaths, {Z.d.min().year} to {Z.d.max().year}; {100 * Z.foot[Z.severity == 1].mean():.0f} % of the fatal ones with somebody on foot; "
            f"place: {100 * known.mean():.0f} % by coordinates, {100 * (by_town & ~known).mean():.0f} % by town or district, {100 * (~by_town).mean():.0f} % by county or region"
        )


def norway():
    """All crashes with somebody hurt or killed, 1977 to 2025, road database of the Norwegian Public Roads
    Administration; how many were killed is not public. Crashes without a point (most of those before 2002)
    get the centre of the crashes in the same municipality"""
    import pyproj

    field = {5055: "date", 5056: "time", 11903: "municipality", 11913: "foot", 5080: "light", 5123: "point"}
    rows, seen = [], set()
    for path in sorted((RAW / "world/norway").glob("crashes_*.json.gz")):
        for crash in json.load(gzip.open(path))["objekter"]:
            if crash["id"] not in seen:
                seen.add(crash["id"])
                rows.append({field[e["id"]]: e.get("verdi") for e in crash["egenskaper"] if e["id"] in field})
    X = pd.DataFrame(rows, columns=list(field.values()))
    xy = X.point.str.extract(r"POINT\s*Z?\s*\(([-\d.]+) ([-\d.]+)").astype(float)
    X["lon"], X["lat"] = pyproj.Transformer.from_crs(25833, 4326, always_xy=True).transform(
        xy[0].values, xy[1].values
    )
    known = X.lat.notna()
    centre = X[known].groupby("municipality")[["lat", "lon"]].median()
    for c in ("lat", "lon"):
        X[c] = X[c].fillna(X.municipality.map(centre[c]))
    X["d"], X["m"] = (
        pd.to_datetime(X.date, errors="coerce"),
        number(X.time.str[:2]) * 60 + number(X.time.str[3:5]),
    )
    X["area"], X["tz"], X["foot"] = "Norway", "Europe/Oslo", (number(X.foot) > 0).astype("int8")
    X["light"] = X.light.map(
        {
            "Dagslys": "daylight",
            "Tussmørke, skumring": "twilight",
            "Mørkt med vegbelysning": "dark",
            "Mørkt uten vegbelysning": "dark",
        }
    )
    n, X = len(X), X.dropna(subset=["d", "m", "lat"])
    X[["area", "tz", "d", "m", "lat", "lon", "foot", "light"]].to_parquet(DERIVED / "norway.parquet")
    print(
        f"norway: {len(X):,} crashes of {n:,}, {X.d.min().year} to {X.d.max().year}, {int(X.foot.sum()):,} with somebody on foot; {100 * known.mean():.0f} % with a point"
    )


def norway_traffic():
    """Hours with at least 95 % of the time counted; time is that of the legal clock, offset its minutes from
    universal time"""
    X = pd.read_csv(RAW / "world/norway/traffic.csv")
    X = X[(X.coverage >= 95) & X.volume.notna()].drop_duplicates(["station", "from"])
    X["time"], X["offset"], X["n"] = (
        pd.to_datetime(X["from"].str[:19]),
        X["from"].str[20:22].astype(int) * 60,
        X.volume.astype(int),
    )
    X = X.merge(pd.read_csv(RAW / "world/norway/stations.csv"), on="station")
    X[["station", "lat", "lon", "time", "offset", "n"]].to_parquet(DERIVED / "norway_traffic.parquet")
    print(
        f"norway_traffic: {X.n.sum():,} vehicles, {X.station.nunique()} stations, {X.time.dt.normalize().nunique()} days"
    )


SOURCES = [
    places,
    united_states,
    mexico,
    brazil,
    mexico_cities,
    brazil_highways,
    california,
    russia,
    kazakhstan,
    uruguay,
    australia,
    great_britain,
    france,
    europe,
    norway,
    norway_traffic,
]

if __name__ == "__main__":
    wanted = sys.argv[1:]
    for source in SOURCES:
        if not wanted or source.__name__ in wanted:
            source()
