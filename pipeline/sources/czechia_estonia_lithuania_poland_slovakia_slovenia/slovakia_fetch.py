"""Slovakia: downloads the pages listed by slovakia_index.py, one request at a time."""

import json
import os
import subprocess
import time

# working folder with the downloaded originals
SOURCES = os.environ.get("CLOCK_LAWS_SOURCES", "data/raw/sources")

R = SOURCES + "/czechia_estonia_lithuania_poland_slovakia_slovenia/raw/sk/"
import sys

D = json.load(open(R + (sys.argv[1] if len(sys.argv) > 1 else "topor_list.json")))
for y, L in D.items():
    if not L:
        continue
    os.makedirs(R + y, exist_ok=True)
    base = L[0].split("stvrtrocna")[0]
    bad = 0
    for u in L + ([base + "mesacna/dkvr/dkvr-SR.html"] if "stvrtrocna" in L[0] else []):
        o = R + y + "/" + u.rsplit("/", 1)[1]
        if os.path.exists(o) and os.path.getsize(o) > 500:
            continue
        for k in range(3):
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
                    o,
                    u,
                ],
                capture_output=True,
                text=True,
            )
            time.sleep(1.1)
            if r.returncode == 0:
                break
            time.sleep(15)
        else:
            bad += 1
            print("failed", u, r.stderr[:100], flush=True)
    print(y, len(os.listdir(R + y)), "bad", bad, flush=True)
