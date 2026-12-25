"""Lithuania: police register EIIS (data.gov.lt dataset 509, CC BY 4.0). One row per crash with a person
killed or injured."""

import glob
import json
import os
import subprocess

import numpy as np
import pandas as pd
from pyproj import Transformer

HERE = os.path.dirname(os.path.abspath(__file__))
# working folder with the downloaded originals
SOURCES = os.environ.get("CLOCK_LAWS_SOURCES", "data/raw/sources")

R = SOURCES + "/czechia_estonia_lithuania_poland_slovakia_slovenia/raw/lt/"
SRC = {
    l.split()[2]: f"https://web.archive.org/web/{l.split()[0]}/{l.split()[1]}"
    for l in open(os.path.join(HERE, "archived_files.txt"))
    if l.strip()
}


def stage():
    for f in sorted(glob.glob(R + "ei_20*.json")):
        o = f.replace(".json", ".parquet")
        if os.path.exists(o):
            continue
        j = json.load(open(f, encoding="utf-8-sig"))
        rows = []
        for r in j:
            k = r.get("zuvusiuSkaicius") or 0
            h = r.get("suzeistuSkaicius") or 0
            if k + h == 0:
                continue
            P = r.get("eismoDalyviai") or []
            dead = lambda p: p.get("bukle") in ("Žuvo", "Mirė nuo sužalojimų")
            rows.append(
                dict(
                    crash_id=r["registrokodas"],
                    t=r["dataLaikas"],
                    counted=r.get("iskaitinis"),
                    killed=k,
                    hurt_any=h,
                    badly_hurt=sum(
                        (p.get("suzalojimoMastas") == "Sunkus sveikatos sutrikdymas") and not dead(p)
                        for p in P
                    ),
                    in_hospital=sum(p.get("detaliBukle") == "Gydomas stacionare" and not dead(p) for p in P),
                    on_foot=int(
                        any(p.get("kategorija") == "Pėsčiasis" for p in P)
                        or r.get("rusis") == "Užvažiavimas ant pėsčiojo"
                    ),
                    n_dead_persons=sum(map(dead, P)),
                    kind=r.get("rusis"),
                    region=r.get("savivaldybe"),
                    x=r.get("ilguma"),
                    y=r.get("platuma"),
                    light=r.get("parosMetas"),
                )
            )
        D = pd.DataFrame(rows)
        D["source_url"] = SRC["lt/" + os.path.basename(f)]
        D["n_all"] = len(j)
        D.to_parquet(o)
        subprocess.run(["gzip", "-9", f])
        print(
            os.path.basename(f),
            "records",
            len(j),
            "kept",
            len(D),
            "killed",
            D.killed.sum(),
            "killed counted",
            D[D.counted == 1].killed.sum(),
            "persons marked dead",
            D.n_dead_persons.sum(),
            D.t.str[:4].value_counts().to_dict(),
            flush=True,
        )


def load():
    D = pd.concat([pd.read_parquet(f) for f in sorted(glob.glob(R + "ei_20*.parquet"))], ignore_index=True)
    print(
        "LT duplicates between files",
        D.crash_id.duplicated().sum(),
        "no time",
        D.t.isna().sum(),
        "not counted: killed",
        D[D.counted != 1].killed.sum(),
    )
    D = D.drop_duplicates("crash_id", keep="last")
    D = D[D.t.notna()]
    D["date"] = D.t.str[:10]
    print("dropped: dated 2012 (late entries only, year not covered)", (D.date < "2013").sum())
    D = D[D.date >= "2013"].copy()
    print("dropped: dated 2022 (that file is only archived cut off)", (D.date.str[:4] == "2022").sum())
    D = D[D.date.str[:4] != "2022"].copy()
    h = pd.to_numeric(D.t.str[11:13], errors="coerce")
    D["hour"] = h
    D["minute_of_day"] = h * 60 + pd.to_numeric(D.t.str[14:16], errors="coerce")
    x = pd.to_numeric(D.x, errors="coerce").astype(float)
    y = pd.to_numeric(D.y, errors="coerce").astype(float)
    N = np.maximum(x, y)
    E = np.minimum(x, y)
    ok = N.between(5960000, 6270000) & E.between(290000, 690000)
    lo, la = Transformer.from_crs(3346, 4326, always_xy=True).transform(
        E.where(ok).values, N.where(ok).values
    )
    D["lat"] = np.where(ok, la, np.nan)
    D["lon"] = np.where(ok, lo, np.nan)
    return D


if __name__ == "__main__":
    stage()
