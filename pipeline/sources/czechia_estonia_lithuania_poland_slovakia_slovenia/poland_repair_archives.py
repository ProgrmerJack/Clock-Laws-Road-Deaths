"""Re-read archives that expat refused: replace control bytes that XML forbids by spaces, then parse as in
poland_read_2007_2017.py."""

import collections
import glob
import json
import os
import subprocess
import time

import pandas as pd
from poland_read_2007_2017 import B, R, parse

T = bytes(32 if (i < 32 and i not in (9, 10, 13)) else i for i in range(256))


class Clean:
    def __init__(s, f):
        s.f = f

    def read(s, n=65536):
        return s.f.read(n).translate(T)


for f in sorted(glob.glob(R + "old_*.json")):
    J = json.load(open(f))
    y = f[-9:-5]
    ch = False
    for i, x in enumerate(J["info"]):
        if len(x) > 2 and x[2] == "ERROR":
            a = R + "tmp_fix" + os.path.splitext(x[0])[1]
            url = B + x[0]
            subprocess.run(
                ["curl", "-sSL", "-f", "-A", "research-script", "--max-time", "3000", "-o", a, url],
                check=True,
            )
            time.sleep(1.5)
            cmd = (
                ["gzip", "-dc", a]
                if a.endswith(".gz")
                else ["7z", "x", "-so", a]
                + ([x[1]] if "\ufffd" not in x[1] and not a.endswith(".rar") else [])
            )
            p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
            rows = []
            cnt = collections.Counter()
            role = collections.Counter()
            try:
                n, hd = parse(Clean(p.stdout), x[1], url, rows, cnt, role)
            except Exception as e:
                print("still failing", x[:2], e)
                p.kill()
                os.remove(a)
                continue
            D = pd.read_parquet(R + f"old_{y}.parquet")
            N = pd.DataFrame(rows, columns=D.columns)
            old = D[D.file == x[1]]
            D = pd.concat([D[D.file != x[1]], N], ignore_index=True).drop_duplicates("id")
            D.to_parquet(R + f"old_{y}.parquet")
            J["info"][i] = [x[0], x[1], n, "control bytes replaced by spaces"]
            J["role_" + x[1]] = dict(role)
            ch = True
            os.remove(a)
            print(
                y,
                x[1],
                "events",
                n,
                "rows",
                len(old),
                "->",
                len(N),
                "killed in year now",
                int((D.zm + D.zc).sum()),
                flush=True,
            )
    if ch:
        json.dump(J, open(f, "w"))
