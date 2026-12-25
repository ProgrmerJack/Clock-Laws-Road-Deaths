"""Portugal: the reports of five districts from the Internet Archive's copies of ansr.pt (the new site stopped
answering scripts)."""

import json
import os
import re
import time
import urllib.request

# working folder with the downloaded originals
SOURCES = os.environ.get("CLOCK_LAWS_SOURCES", "data/raw/sources")

R = SOURCES + "/belgium_israel_italy_portugal_spain/raw/pt/"
os.makedirs(R + "pdf", exist_ok=True)
src = json.load(open(R + "ia_src.json")) if os.path.exists(R + "ia_src.json") else {}
for y, d, q, u, t in json.load(open(R + "ia_list.json")):
    w = "30d" if re.search("30 DIAS|30 dias", q) else "24h"
    n = f"{d.replace('Viana', 'Viana-do-Castelo').replace(' ', '-')}-{y}-{w}.pdf"
    f = R + "pdf/" + n
    a = f"https://web.archive.org/web/{t}id_/{u}"
    src[n] = a
    if os.path.exists(f):
        continue
    for k in range(6):
        try:
            b = urllib.request.urlopen(
                urllib.request.Request(a, headers={"User-Agent": "research-script"}), timeout=80
            ).read()
            if b[:4] == b"%PDF":
                open(f, "wb").write(b)
                print(n, len(b), flush=True)
                break
            print("not a pdf", n, b[:60], flush=True)
        except Exception as e:
            print("retry", n, e, flush=True)
        time.sleep(70)
    time.sleep(6)
    json.dump(src, open(R + "ia_src.json", "w"))
json.dump(src, open(R + "ia_src.json", "w"))
print("done")
