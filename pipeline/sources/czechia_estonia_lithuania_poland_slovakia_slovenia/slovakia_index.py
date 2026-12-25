"""Slovakia: addresses of the police's yearly lists of crashes on main roads, 2012-2026."""

import json
import os
import re
import subprocess
import time

# working folder with the downloaded originals
SOURCES = os.environ.get("CLOCK_LAWS_SOURCES", "data/raw/sources")

R = SOURCES + "/czechia_estonia_lithuania_poland_slovakia_slovenia/raw/sk/"


def g(u, o):
    r = subprocess.run(
        [
            "curl",
            "-sSL",
            "-f",
            "-A",
            "research-script",
            "--max-time",
            "60",
            "--max-filesize",
            "30000000",
            "-o",
            R + o,
            "-w",
            "%{http_code}",
            u,
        ],
        capture_output=True,
        text=True,
    )
    time.sleep(1.1)
    return r.stdout


D = {}
for y in range(2012, 2027):
    m = 9 if y == 2026 else 12
    print(y, g(f"https://www.minv.sk/?statistika-1&rok={y}&mesiac={m}", f"s{y}.html"), end=" ")
    t = open(R + f"s{y}.html", encoding="utf-8", errors="replace").read()
    p = re.search(r'src="(/lnisdn/[^"]*)"', t)
    if not p:
        print("no frame")
        continue
    p = "https://www.minv.sk" + p[1]
    print(p, g(p, f"i{y}.html"), end=" ")
    t = open(R + f"i{y}.html", encoding="utf-8", errors="replace").read()
    base = p.rsplit("/", 1)[0] + "/"
    L = sorted(set(re.findall(r"href=['\"]([^'\"]*topor[^'\"]*)['\"]", t)))
    print(len(L), L[:1])
    D[y] = [base + x for x in L if not x.startswith("#")]
json.dump(D, open(R + "topor_list.json", "w"), indent=0)
