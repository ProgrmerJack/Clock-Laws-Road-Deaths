"""Catalonia: crashes with a death or a severe injury, 2010-2023 (Servei Català de Trànsit)."""

import os

import numpy as np
import pandas as pd

# working folder with the downloaded originals
SOURCES = os.environ.get("CLOCK_LAWS_SOURCES", "data/raw/sources")

O = SOURCES + "/belgium_israel_italy_portugal_spain/"
d = pd.read_csv(O + "raw/cat/catalonia.csv", dtype=str, keep_default_na=False)
h = pd.to_numeric(d.hor)
H = np.floor(h + 1e-9).astype(int)
M = ((h - H) * 100).round().astype(int)
assert M.max() < 60 and H.max() < 24
m = pd.DataFrame(
    dict(
        date=d.dat.str[:10],
        minute=H * 60 + M,
        killed=d.f_morts.astype(int),
        badly_hurt=d.f_ferits_greus.astype(int),
        on_foot=(d.f_vianants_implicades.astype(int) > 0).astype(int),
        municipality=d.nommun,
        county=d.nomcom,
        province=d.nomdem,
        road=d.via,
        km=d.pk,
        zone=d.zona,
        light=d.d_lluminositat,
        crash_type=d.d_subtipus_accident,
        source_url="https://analisi.transparenciacatalunya.cat/resource/rmgc-ncpb.csv",
    )
)
m["fatal"] = (m.killed > 0).astype(int)
m = m.sort_values(["date", "minute"])
m.to_parquet(O + "catalonia.parquet", index=False)
y = m.date.str[:4]
f = m[m.fatal == 1]
a = pd.read_csv(O + "raw/cat/dead30.csv")
num = [c for c in a if a[c].dtype != object and c not in ("any", "year")]
print(
    pd.DataFrame(
        dict(
            fatal=f.date.str[:4].value_counts(),
            dead=m.groupby(y).killed.sum(),
            foot=f[f.on_foot == 1].date.str[:4].value_counts(),
        )
    )
    .sort_index()
    .T.to_string()
)
print(a.groupby(a.iloc[:, 0].astype(str))[num].sum().sum(axis=1).to_dict())
sp = [
    str(max(x for x in pd.date_range(f"{k}-03-01", f"{k}-03-31") if x.weekday() == 6).date())
    for k in range(2010, 2024)
]
w = m[m.date.isin(sp)]
print("switch days, hours 0-5", (w.minute // 60).value_counts().reindex(range(6), fill_value=0).to_dict())
s = m[(pd.to_datetime(m.date).dt.weekday == 6) & ~m.date.isin(sp)]
print("other Sundays", (s.minute // 60).value_counts().reindex(range(6)).to_dict(), s.date.nunique())
