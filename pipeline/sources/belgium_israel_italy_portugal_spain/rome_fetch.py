"""Rome: monthly files of the city police (one row a person). Keeps the rows of crashes with a death or a
'prognosi riservata' and the number of rows read; the big files are not kept."""

import io
import json
import os
import time
import urllib.request

import pandas as pd

# working folder with the downloaded originals
SOURCES = os.environ.get("CLOCK_LAWS_SOURCES", "data/raw/sources")

R = SOURCES + "/belgium_israel_italy_portugal_spain/raw/it/"
L = json.load(open(R + "roma_csv.json"))
out = []
log = []
for i, (y, n, u) in enumerate(L):
    for k in range(3):
        try:
            b = urllib.request.urlopen(
                urllib.request.Request(u, headers={"User-Agent": "research-script"}), timeout=80
            ).read()
            break
        except Exception as e:
            print("retry", y, n, e, flush=True)
            time.sleep(5)
    else:
        log.append((y, n, "failed"))
        continue
    try:
        s = b.decode("utf-8")
    except UnicodeDecodeError:
        s = b.decode("cp1252", errors="replace")
    try:
        d = pd.read_csv(
            io.StringIO(s), sep=";", dtype=str, keep_default_na=False, on_bad_lines="skip", index_col=False
        )
        d = d.rename(columns={"Longitude": "Longitudine", "Latitude": "Latitudine"})
        num = lambda c: pd.to_numeric(d[c], errors="coerce").fillna(0)
        k = d[
            (num("NUM_MORTI") > 0)
            | (num("NUM_RISERVATA") > 0)
            | (num("Deceduto") != 0)
            | d.Tipolesione.str.contains("eced|riserv", case=False)
        ].copy()
        k["file"] = n
        k["year"] = y
        k["url"] = u
        out.append(k)
        log.append(
            (y, n, len(d), d.Protocollo.nunique(), len(s.splitlines()) - 1, d.DataOraIncidente.iloc[0])
        )
    except Exception as e:
        log.append((y, n, "bad " + repr(e)[:150]))
    print(i, log[-1], flush=True)
    time.sleep(1.1)
    if i % 20 == 19 or i == len(L) - 1:
        pd.concat(out).to_parquet(R + "roma_kept.parquet", index=False)
        json.dump(log, open(R + "roma_log.json", "w"))
