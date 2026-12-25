"""Madrid (city): crashes with a death (24 h) or somebody in hospital for more than 24 h, 2010 - October 2026;
files of the city police, one row a person."""

import glob
import io
import os

import pandas as pd
import pyproj

# working folder with the downloaded originals
SOURCES = os.environ.get("CLOCK_LAWS_SOURCES", "data/raw/sources")

O = SOURCES + "/belgium_israel_italy_portugal_spain/"
U = {os.path.basename(u.strip()): u.strip() for u in open(O + "raw/mad/urls.txt")}
A = []
B = []
for f in sorted(glob.glob(O + "raw/mad/*.csv")):
    b = open(f, "rb").read()
    try:
        s = b.decode("utf-8-sig")
    except UnicodeDecodeError:
        s = b.decode("cp1252")
    d = pd.read_csv(io.StringIO(s), sep=";", dtype=str, keep_default_na=False, index_col=False)
    d.columns = [c.strip() for c in d.columns]
    d = d.map(str.strip)
    d["source_url"] = U[os.path.basename(f)]
    (B if "num_expediente" in d.columns else A).append(d)
a = pd.concat(A)
b = pd.concat(B)
print(a.LESIVIDAD.value_counts().to_dict())
print(a["TIPO PERSONA"].value_counts().to_dict())
print(a["RANGO HORARIO"].nunique(), a["RANGO HORARIO"].unique()[:4])
print(b.groupby(["cod_lesividad", "lesividad"]).size().to_string())
print(b.tipo_persona.value_counts().to_dict())
a = a[a.FECHA != ""]
a["date"] = pd.to_datetime(a.FECHA, format="%d/%m/%Y").dt.strftime("%Y-%m-%d")
a["minute"] = a["RANGO HORARIO"].str.extract(r"DE (\d+):")[0].astype(int) * 60
a["time_step"] = 60
# rows of the same role, sex and age are different persons, not repeats
a["k"] = a.LESIVIDAD == "MT"
a["s"] = a.LESIVIDAD == "HG"
a["p"] = (a["TIPO PERSONA"].str.contains("PEAT", case=False)) | (
    a["TIPO ACCIDENTE"].str.contains("ATROPELLO")
)
pc = [c for c in a.columns if c.startswith("Nº PARTE")][0]
# every row is one victim: rows = 'Nº VICTIMAS' in all 86,817 crashes with victims, so nothing may be taken
# out
a2 = a
ga = (
    a2.groupby([pc, "date", "minute"])
    .agg(killed=("k", "sum"), badly_hurt=("s", "sum"))
    .join(
        a.groupby([pc, "date", "minute"]).agg(
            on_foot=("p", "max"),
            rows_dead=("k", "sum"),
            crash_type=("TIPO ACCIDENTE", "first"),
            district=("DISTRITO", "first"),
            time_step=("time_step", "first"),
            source_url=("source_url", "first"),
        )
    )
    .reset_index()
    .rename(columns={pc: "crash_id"})
)
print("dead by rows", a.k.sum(), "dead after taking out repeats", a2.k.sum())
b["date"] = pd.to_datetime(b.fecha, format="%d/%m/%Y").dt.strftime("%Y-%m-%d")
h = b.hora.str.split(":")
b["minute"] = h.str[0].astype(int) * 60 + h.str[1].astype(int)
b["time_step"] = 1
cod = pd.to_numeric(b.cod_lesividad, errors="coerce")
b["k"] = cod == 4
b["s"] = cod == 3
b["p"] = b.tipo_persona.str.contains("Peat", case=False) | b.tipo_accidente.str.contains(
    "Atropello a persona", case=False
)
b["x"] = pd.to_numeric(
    b.coordenada_x_utm.str.replace(".", "", regex=False).str.replace(",", ".")
    if False
    else b.coordenada_x_utm.str.replace(",", "."),
    errors="coerce",
)
b["y"] = pd.to_numeric(b.coordenada_y_utm.str.replace(",", "."), errors="coerce")
gb = (
    b.groupby(["num_expediente", "date", "minute"])
    .agg(
        killed=("k", "sum"),
        badly_hurt=("s", "sum"),
        on_foot=("p", "max"),
        x=("x", "first"),
        y=("y", "first"),
        crash_type=("tipo_accidente", "first"),
        district=("distrito", "first"),
        time_step=("time_step", "first"),
        source_url=("source_url", "first"),
    )
    .reset_index()
    .rename(columns={"num_expediente": "crash_id"})
)
lon, lat = pyproj.Transformer.from_crs(25830, 4326, always_xy=True).transform(gb.x.values, gb.y.values)
ok = (pd.Series(lat).between(40.2, 40.7) & pd.Series(lon).between(-4, -3.4)).values
gb["lat"] = pd.Series(lat).where(ok).values
gb["lon"] = pd.Series(lon).where(ok).values
m = pd.concat([ga, gb])
m = m[(m.killed > 0) | (m.badly_hurt > 0)]
m["fatal"] = (m.killed > 0).astype(int)
m["on_foot"] = m.on_foot.astype(int)
m = m[
    [
        "date",
        "minute",
        "time_step",
        "killed",
        "badly_hurt",
        "on_foot",
        "fatal",
        "lat",
        "lon",
        "district",
        "crash_type",
        "crash_id",
        "source_url",
    ]
].sort_values(["date", "minute"])
m.to_parquet(O + "madrid_checked.parquet", index=False)
y = m.date.str[:4]
f = m[m.fatal == 1]
print(
    pd.DataFrame(
        dict(
            crashes=y.value_counts(),
            fatal=f.date.str[:4].value_counts(),
            dead=m.groupby(y).killed.sum(),
            severe=m.groupby(y).badly_hurt.sum(),
            foot_fatal=f[f.on_foot == 1].date.str[:4].value_counts(),
            noplace=m[m.lat.isna()].date.str[:4].value_counts(),
        )
    )
    .sort_index()
    .T.to_string()
)
print((f.minute // 60).value_counts().sort_index().to_dict())
sp = [
    str(max(x for x in pd.date_range(f"{k}-03-01", f"{k}-03-31") if x.weekday() == 6).date())
    for k in range(2010, 2027)
]
allb = pd.concat([a[["date", "minute"]], b[["date", "minute"]]])
w = allb[allb.date.isin(sp)]
print(
    "all persons, switch Sundays, hours 0-5",
    (w.minute // 60).value_counts().reindex(range(6), fill_value=0).to_dict(),
)
