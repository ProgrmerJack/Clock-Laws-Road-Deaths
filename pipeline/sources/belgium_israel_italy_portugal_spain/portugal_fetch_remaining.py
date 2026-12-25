"""Portugal: the 15 district reports (Santarem ... Viseu; 2018, and 30 days 2017) that are neither on GitHub
nor given by the ANSR site to scripts, from the Internet Archive."""

import json
import os
import re
import time
import urllib.request

# working folder with the downloaded originals
SOURCES = os.environ.get("CLOCK_LAWS_SOURCES", "data/raw/sources")

R = SOURCES + "/belgium_israel_italy_portugal_spain/raw/pt/"
src = json.load(open(R + "ia_src.json"))
L = []
for y, d, q, u, t in json.load(open(R + "ia_list.json")):
    w = "30d" if re.search("30 DIAS|30 dias", q) else "24h"
    if y == "2018" or (y == "2017" and w == "30d"):
        L.append(
            (
                (y != "2018", w != "24h"),
                f"{d.replace('Viana', 'Viana-do-Castelo').replace(' ', '-')}-{y}-{w}.pdf",
                f"https://web.archive.org/web/{t}id_/{u}",
            )
        )
for _, n, a in sorted(L):
    f = R + "pdf/" + n
    src[n] = a
    if os.path.exists(f):
        continue
    for k in range(4):
        time.sleep(20)
        try:
            b = urllib.request.urlopen(
                urllib.request.Request(a, headers={"User-Agent": "research-script"}), timeout=80
            ).read()
            if b[:4] == b"%PDF":
                open(f, "wb").write(b)
                print(n, len(b), flush=True)
                break
            print("not a pdf", n, b[:60], flush=True)
            break
        except Exception as e:
            print("retry", n, e, flush=True)
            time.sleep(280)
    json.dump(src, open(R + "ia_src.json", "w"))
print("done")
