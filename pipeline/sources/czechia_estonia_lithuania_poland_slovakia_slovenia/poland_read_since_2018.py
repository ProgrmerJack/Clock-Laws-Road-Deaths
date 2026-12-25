"""Poland: stream the SEWIK XML files out of the tar.xz; one row per event with a death or severe injury
(police 'wypadek'). Birth dates and other personal fields in the source are never written out."""

import collections
import json
import os
import re
import tarfile
import xml.etree.ElementTree as ET

import pandas as pd

# working folder with the downloaded originals
SOURCES = os.environ.get("CLOCK_LAWS_SOURCES", "data/raw/sources")

R = SOURCES + "/czechia_estonia_lithuania_poland_slovakia_slovenia/"
rows = []
cnt = collections.Counter()
files = []
role = collections.Counter()


def gps(s):
    m = re.match(r"^\s*(\d+)\*(\d+)'(\d+)\s*$", s or "")
    return None if not m else int(m[1]) + int(m[2]) / 60 + int(m[3]) / 10 / 3600


tf = tarfile.open(R + "raw/pl/sewik_xml.tar.xz", "r|xz")
for m in tf:
    if not m.isfile():
        continue
    f = tf.extractfile(m)
    if not m.name.lower().endswith(".xml"):
        files.append((m.name, m.size, "skipped"))
        print(m.name, m.size, flush=True)
        continue
    n = 0
    k = 0
    root = None
    hdr = {}
    for ev, e in ET.iterparse(f, events=("start", "end")):
        if root is None and ev == "start":
            root = e
            hdr = dict(e.attrib)
        if ev == "end" and e.tag == "ZDARZENIE":
            n += 1
            inj = collections.Counter()
            foot = 0
            footk = 0
            for o in e.iter("OSOBA"):
                s = (o.findtext("STUC_KOD") or "").strip()
                r = (o.findtext("SSRU_KOD") or "").strip()
                inj[s] += 1
                role[(r, s)] += 1
                if r == "I":
                    foot = 1
                    footk += s in ("ZM", "ZC")
            d = e.findtext("DATA_ZDARZ")
            g = e.findtext("GODZINA_ZDARZ")
            y = (d or "")[:4]
            cnt[(y, "n")] += 1
            cnt[(y, "h", (g or "None")[:2])] += 1
            if inj["ZM"] + inj["ZC"] + inj["RC"] > 0:
                rows.append(
                    (
                        e.findtext("ID"),
                        d,
                        g,
                        inj["ZM"],
                        inj["ZC"],
                        inj["RC"],
                        inj["RL"],
                        foot,
                        footk,
                        e.findtext("WSP_GPS_X"),
                        e.findtext("WSP_GPS_Y"),
                        e.findtext("GPS_X_GUS"),
                        e.findtext("GPS_Y_GUS"),
                        e.findtext("WOJ"),
                        e.findtext("POWIAT"),
                        e.findtext("DATA_ZDARZENIA"),
                        m.name,
                    )
                )
                k += 1
            e.clear()
            root.clear() if n % 2000 == 0 else None
    files.append(
        (
            m.name,
            m.size,
            n,
            k,
            hdr.get("DataOd"),
            hdr.get("DataDo"),
            hdr.get("LiczbaZdarzen"),
            hdr.get("DataZrzutu"),
        )
    )
    print(files[-1], flush=True)
D = pd.DataFrame(
    rows, columns="id date time zm zc rc rl foot foot_killed gx gy cx cy woj powiat dt file".split()
)
D.to_parquet(R + "raw/pl/sewik_rows.parquet")
json.dump(
    {
        "files": files,
        "cnt": {"|".join(k): v for k, v in cnt.items()},
        "role": {"|".join(k): v for k, v in role.items()},
    },
    open(R + "raw/pl/sewik_info.json", "w"),
)
