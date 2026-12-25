"""Poland: parse archives already fetched by poland_fetch_2013_2017.sh (raw/pl/a<year>.*) with parse() of
poland_read_2007_2017.py; control bytes that XML forbids are read as spaces. Usage:
poland_read_saved_archives.py 2014 ... | poland_read_saved_archives.py 2007pk (puts the full Podkarpackie file
into old_2007)"""

import collections
import glob
import hashlib
import json
import os
import re
import subprocess
import sys

import pandas as pd
from poland_read_2007_2017 import B, R, parse

T = bytes(32 if (i < 32 and i not in (9, 10, 13)) else i for i in range(256))


class Clean:
    def __init__(s, f):
        s.f = f
        s.changed = 0

    def read(s, n=65536):
        b = s.f.read(n)
        c = b.translate(T)
        s.changed += sum(x != y for x, y in zip(b, c)) if b != c else 0
        return c


# 2017: a2017.zip is the member "Luty 2018/Zrzut roczny 2017.zip" of SEWiK_2017.zip
U = {
    "2013": "SEWiK_2013/SEWIK_EXP_XML_02.7z",
    "2014": "SEWiK_2014/sewik_2014.xml.rar",
    "2015": "SEWiK_2015/xml2015.rar",
    "2016": "SEWiK_2016/Zrzut%20roczny%202016.zip",
    "2017": "SEWiK_2017.zip",
    "2007pk": "SEWiK_2007/SEWIK_EXP_XML_02_2007_WOJ_PODKARPACKIE.xml.gz",
}
COLS = "id date time zm zc rc rl foot foot_killed gx gy cx cy woj powiat dt file url".split()


def sha(a):
    h = hashlib.sha256()
    with open(a, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


for y in sys.argv[1:]:
    x = U[y]
    url = B + x
    a = glob.glob(R + ("a2007_podkarpackie.xml.gz" if y == "2007pk" else f"a{y}.[7rz]*"))
    a = [i for i in a if not i.endswith(".part")][0]
    h = sha(a)
    rows = []
    cnt = collections.Counter()
    role = collections.Counter()
    info = []
    if a.endswith(".gz"):
        mem = [os.path.basename(x)]
    else:
        l = subprocess.run(
            ["7z", "l", "-slt", "-ba", a], capture_output=True, text=True, errors="surrogateescape"
        ).stdout
        al = re.findall(r"^Path = (.*)$", l, re.M)
        mem = [m for m in al if m.lower().endswith(".xml")]
        print(y, "members", len(al), "not xml:", [m for m in al if m not in mem][:20], flush=True)
    for m in mem:
        nm = m.encode("utf-8", "replace").decode()
        cmd = (
            ["gzip", "-dc", a]
            if a.endswith(".gz")
            else ["7z", "x", "-so", a] + ([] if len(mem) == 1 else [m])
        )
        p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
        c = Clean(p.stdout)
        if y == "2007pk":
            import io

            b, na = re.subn(rb"&(?!amp;|lt;|gt;|quot;|apos;|#)", b"&amp;", p.stdout.read())
            print("bare & escaped:", na)
            c = Clean(io.BytesIO(b))  # house number 'A&K'
        try:
            n, hd = parse(c, nm, url, rows, cnt, role)
            rc = p.wait()
            info.append(
                (
                    x,
                    nm,
                    n,
                    hd.get("DataOd"),
                    hd.get("DataDo"),
                    hd.get("LiczbaZdarzen"),
                    hd.get("DataZrzutu"),
                    "unpack rc %s, control bytes blanked %s" % (rc, c.changed),
                    h,
                )
            )
        except Exception as ex:
            info.append((x, nm, "ERROR", str(ex)[:200], h))
            p.kill()
        print("  ", info[-1][:8], flush=True)
    D = pd.DataFrame(rows, columns=COLS)
    if y == "2007pk":
        O = pd.read_parquet(R + "old_2007.parquet")
        f = info[0][1]
        print("Podkarpackie rows before", (O.file == f).sum(), "after", len(D))
        assert info[0][2] != "ERROR"
        J = json.load(open(R + "old_2007.json"))
        J["info"] = [list(info[0]) if i[1] == f else i for i in J["info"]]
        J["cnt_podkarpackie"] = dict(cnt)
        json.dump(J, open(R + "old_2007.json", "w"))
        D = pd.concat([O[O.file != f], D], ignore_index=True)
        D.to_parquet(R + "old_2007.parquet")
    else:
        json.dump({"info": info, "cnt": cnt, "role": role}, open(f"{R}old_{y}.json", "w"))
        D.to_parquet(f"{R}old_{y}.parquet")
    print(
        y,
        "events",
        {k: v for k, v in cnt.items() if k.endswith("|n")},
        "rows",
        len(D),
        "dup ids",
        D.id.duplicated().sum(),
        "killed",
        int((D.zm + D.zc).sum()),
        flush=True,
    )
