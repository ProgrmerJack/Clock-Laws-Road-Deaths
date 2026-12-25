"""Rome (city police): persons -> crashes with a death or a 'prognosi riservata', January 2006 to August 2022."""

import glob
import io
import json
import os
import re

import pandas as pd

# working folder with the downloaded originals
SOURCES = os.environ.get("CLOCK_LAWS_SOURCES", "data/raw/sources")

O = SOURCES + "/belgium_israel_italy_portugal_spain/"
R = O + "raw/it/"
L = json.load(open(R + "roma_csv.json"))
K = [pd.read_parquet(R + "roma_kept.parquet")]
for f in sorted(glob.glob(R + "late/*.csv")):
    y, i = re.search(r"(\d{4})_(\d+)\.csv", f).groups()
    b = open(f, "rb").read()
    try:
        s = b.decode("utf-8")
    except UnicodeDecodeError:
        s = b.decode("cp1252", errors="replace")
    d = pd.read_csv(
        io.StringIO(s), sep=";", dtype=str, keep_default_na=False, on_bad_lines="skip", index_col=False
    ).rename(columns={"Longitude": "Longitudine", "Latitude": "Latitudine"})
    n = lambda c: pd.to_numeric(d[c], errors="coerce").fillna(0)
    k = d[
        (n("NUM_MORTI") > 0)
        | (n("NUM_RISERVATA") > 0)
        | (n("Deceduto") != 0)
        | d.Tipolesione.str.contains("eced|riserv", case=False)
    ].copy()
    k["file"] = L[int(i)][1]
    k["year"] = y
    k["url"] = L[int(i)][2]
    K.append(k)
d = pd.concat(K, ignore_index=True).fillna("")
t = d.DataOraIncidente.str.extract(r"(\d\d)/(\d\d)/(\d{4})(?:\s+(\d\d):(\d\d))?")
d["date"] = t[2] + "-" + t[1] + "-" + t[0]
d["minute"] = pd.to_numeric(t[3]) * 60 + pd.to_numeric(t[4])
print(
    "rows",
    len(d),
    "no hour",
    d.minute.isna().sum(),
    d[d.minute.isna()].drop_duplicates("Protocollo").groupby("year").size().to_dict(),
)
MON = {
    m: i + 1
    for i, m in enumerate(
        "gennaio febbraio marzo aprile maggio giugno luglio agosto settembre ottobre novembre dicembre".split()
    )
}
fm = d.file.str.lower().str.extract("(" + "|".join(MON) + ")")[0].map(MON)
x = (fm != t[1].astype(int)) | (d.year != t[2])
print("rows dated outside the month of their file", x.sum(), d[x].groupby("file").size().to_dict())
scene = d.Tipolesione.str.startswith("Deceduto")
later = d.DecedutoDopo.str.startswith("DECEDUTO")
far = d.DecedutoDopo.str.contains(r"[2-9] MESI|SEI MESI|ANNO|OLTRE", regex=True)
print(d.DecedutoDopo[later].value_counts().to_dict())
print(pd.crosstab(d.Tipolesione, [d.Deceduto, later]).to_string())
d["dead"] = scene | (later & ~far)
d["dead_any"] = scene | later | (d.Deceduto == "-1")
d["res"] = d.Tipolesione.eq("Prognosi riservata") & ~d.dead
d["foot"] = d.TipoPersona.str.startswith("Pedone") | d.NaturaIncidente.str.contains("pedone", case=False)
pk = ["Protocollo", "Progressivo", "TipoPersona", "Sesso", "Tipolesione", "DecedutoDopo", "TipoVeicolo"]
print("repeated person rows among the dead", d[d.dead].duplicated(pk + ["date"]).sum())
d["nm"] = pd.to_numeric(d.NUM_MORTI, errors="coerce").fillna(0)
for c in ("Longitudine", "Latitudine"):
    d[c] = pd.to_numeric(d[c].str.replace(",", "."), errors="coerce")
g = (
    d.groupby("Protocollo")
    .agg(
        date=("date", "first"),
        minute=("minute", "first"),
        nd=("date", "nunique"),
        killed=("dead", "sum"),
        killed_any=("dead_any", "sum"),
        num_morti=("nm", "max"),
        reserved=("res", "sum"),
        on_foot=("foot", "max"),
        lat=("Latitudine", "first"),
        lon=("Longitudine", "first"),
        crash_type=("NaturaIncidente", "first"),
        road=("STRADA1", "first"),
        source_url=("url", "first"),
    )
    .reset_index()
)
print("two dates under one number", (g.nd > 1).sum())
y = g.date.str[:4]
print(
    g.groupby(y)
    .agg(
        crashes=("date", "size"),
        fatal=("killed", lambda s: (s > 0).sum()),
        dead=("killed", "sum"),
        dead_any=("killed_any", "sum"),
        num_morti=("num_morti", "sum"),
        fatal_nm=("num_morti", lambda s: (s > 0).sum()),
        reserved=("reserved", "sum"),
    )
    .T.to_string()
)
print("NUM_MORTI against persons", pd.crosstab(g.num_morti, g.killed_any).to_string())
g.to_parquet(O + "recheck/roma_stage.parquet", index=False)
lg = json.load(open(R + "roma_log.json"))
print(
    "crashes a month outside 1500-3900",
    [(a[0], a[1][-16:], a[3]) for a in lg if len(a) == 6 and not 1500 < a[3] < 3900],
)
m = g[(g.minute.notna()) | (g.killed > 0)].copy()
m = pd.DataFrame(
    dict(
        date=m.date,
        minute=m.minute.astype("Int64"),
        killed=m.killed.astype(int),
        killed_any=m.killed_any.astype(int),
        badly_hurt=m.reserved.astype(int),
        on_foot=m.on_foot.astype(int),
        fatal=(m.killed > 0).astype(int),
        lat=m.lat.where(m.lat.between(41.6, 42.2)),
        lon=m.lon.where(m.lon.between(12.1, 12.9)),
        road=m.road,
        crash_type=m.crash_type,
        crash_id=m.Protocollo,
        source_url=m.source_url,
    )
).sort_values(["date", "minute"])
m.to_parquet(O + "rome.parquet", index=False)
print("fatal without hour", (m[m.fatal == 1].minute.isna()).sum(), "placed", m.lat.notna().mean().round(2))
print(m[m.killed > 3][["date", "minute", "killed", "crash_type", "road"]].to_string())
sp = [
    str(max(z for z in pd.date_range(f"{k}-03-01", f"{k}-03-31") if z.weekday() == 6).date())
    for k in range(2006, 2023)
]
w = m[m.date.isin(sp)]
print("switch Sundays 0-5", (w.minute // 60).value_counts().reindex(range(6), fill_value=0).to_dict())
q = m[(pd.to_datetime(m.date).dt.weekday == 6) & ~m.date.isin(sp)]
print(
    "other Sundays, for 17 days",
    ((q.minute // 60).value_counts().reindex(range(6)) / q.date.nunique() * 17).round(1).to_dict(),
)
b = pd.read_csv(
    io.StringIO(open(glob.glob(R + "late/2014_098.csv")[0], "rb").read().decode("cp1252")),
    sep=";",
    dtype=str,
    on_bad_lines="skip",
    index_col=False,
).drop_duplicates("Protocollo")
s = b.DataOraIncidente
H = lambda dd: s[s.str[:10] == dd].str[11:13].value_counts().sort_index().to_dict()
print("all crashes 30.3.2014 by hour", H("30/03/2014"), "| 23.3.2014", H("23/03/2014"))
print("hour of fatal", (m[m.fatal == 1].minute // 60).value_counts().sort_index().to_dict())
print("minutes", (m.minute % 60).value_counts().head(6).to_dict())
