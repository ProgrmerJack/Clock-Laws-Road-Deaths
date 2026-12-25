"""Slovakia: 'Topografická zostava' pages -> one row per crash with a death or severe injury."""

import html
import json
import os
import re

import pandas as pd

# working folder with the downloaded originals
SOURCES = os.environ.get("CLOCK_LAWS_SOURCES", "data/raw/sources")

R = SOURCES + "/czechia_estonia_lithuania_poland_slovakia_slovenia/raw/sk/"
L = {}
for f in ("topor_list.json", "topor_list_1213.json"):
    if not os.path.exists(R + f):
        continue
    for y, u in json.load(open(R + f)).items():
        for x in u:
            L[(int(y), x.rsplit("/", 1)[1])] = x
rows = []
info = []
for (y, fn), u in sorted(L.items()):
    p = f"{R}{y}/{fn}"
    if not os.path.exists(p):
        continue
    t = open(p, encoding="utf-8", errors="replace").read()
    m = re.search(r"Územný okres:\s*([^<]*)<", t)
    dist = html.unescape(m[1]).strip() if m else None
    m = re.search(r"Za obdobie od ([^<]*?)\. ?Územ", t)
    per = m[1] if m else None
    road = None
    n = 0
    if dist is None:
        m = re.search(r"pre územný okres:\s*([^<,]*)", t)
        dist = html.unescape(m[1]).strip() if m else None
        m = re.search(r"za obdobie od (.*?) pre", t)
        per = m[1] if m else None
        t = re.sub(r"<p>Topografická[^<]*cesta č\.:\s*([^<]*)</p>", r"<h3>\1</h3>", t)
    for part in re.split(r"(<h3>.*?</h3>)", t, flags=re.S):
        if part.startswith("<h3>"):
            road = html.unescape(re.sub("<[^>]*>", "", part)).replace("Cesta č.:", "").strip()
            continue
        for tb in re.findall(r"<table.*?</table>", part, re.S):
            tr = re.findall(r"<tr.*?</tr>", tb, re.S)
            if not tr:
                continue
            cell = lambda r: [
                re.sub(r"\s+", "", html.unescape(re.sub("<[^>]*>", "", c)))
                for c in re.findall(r"<t[dh].*?</t[dh]>", r, re.S)
            ]
            head = cell(tr[0])
            for r in tr[1:]:
                c = cell(r)
                if len(c) != len(head):
                    info.append((y, fn, "width", len(c), len(head)))
                    continue
                d = dict(zip(head, c))
                d.update(id=c[0], year=y, road=road, region=dist, source_url=u, period=per)
                rows.append(d)
                n += 1
    info.append((y, fn, n))
D = pd.DataFrame(rows)
D.to_parquet(SOURCES + "/czechia_estonia_lithuania_poland_slovakia_slovenia/raw/sk/all_rows.parquet")
print(len(D))
print(D.groupby("year").size())
print([i for i in info if len(i) > 3][:10])
print(D.columns.tolist())
if len(D):
    print(D.period.value_counts().head(20))
    print(D["02"].str.len().value_counts())
