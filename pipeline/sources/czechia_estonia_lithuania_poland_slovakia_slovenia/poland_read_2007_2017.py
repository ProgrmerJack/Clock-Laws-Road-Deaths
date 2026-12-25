"""Poland 2007-2017 from http://mocniak.pl/sewik/ : download one archive, stream-parse, delete it, go on. No
personal field is written out."""

import collections
import hashlib
import html
import json
import os
import re
import subprocess
import sys
import time
import urllib.parse
import xml.etree.ElementTree as ET

import pandas as pd

# working folder with the downloaded originals
SOURCES = os.environ.get("CLOCK_LAWS_SOURCES", "data/raw/sources")

R = SOURCES + "/czechia_estonia_lithuania_poland_slovakia_slovenia/raw/pl/"
B = "http://mocniak.pl/sewik/"


def parse(f, name, url, rows, cnt, role):
    n = 0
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
                role[r + "|" + s] += 1
                if r == "I":
                    foot = 1
                    footk += s in ("ZM", "ZC")
            g = lambda k: e.findtext(k)
            d = g("DATA_ZDARZ")
            t = g("GODZINA_ZDARZ")
            cnt[(d or "")[:4] + "|n"] += 1
            cnt[(d or "")[:4] + "|h|" + (t or "None")[:2]] += 1
            if inj["ZM"] + inj["ZC"] + inj["RC"] > 0:
                rows.append(
                    (
                        g("ID"),
                        d,
                        t,
                        inj["ZM"],
                        inj["ZC"],
                        inj["RC"],
                        inj["RL"],
                        foot,
                        footk,
                        g("WSP_GPS_X"),
                        g("WSP_GPS_Y"),
                        g("GPS_X_GUS"),
                        g("GPS_Y_GUS"),
                        g("WOJ"),
                        g("POWIAT"),
                        g("DATA_ZDARZENIA"),
                        name,
                        url,
                    )
                )
            e.clear()
            if n % 2000 == 0:
                root.clear()
    return n, hdr


def year(y):
    out = f"{R}old_{y}.parquet"
    if os.path.exists(out):
        return
    if y == 2017:
        L = ["SEWiK_2017.zip"]
    else:
        L = [
            f"SEWiK_{y}/" + html.unescape(x)
            for x in re.findall(
                r'href="([^"?/][^"]*\.(?:zip|rar|7z|xml|gz))"',
                open(f"{R}d{y}.html", encoding="latin-1").read(),
                re.I,
            )
        ]
    rows = []
    cnt = collections.Counter()
    role = collections.Counter()
    info = []
    print(y, len(L), "archives", flush=True)
    for x in L:
        a = f"{R}tmp_{y}" + os.path.splitext(x)[1]
        url = B + x
        for k in range(3):
            r = subprocess.run(
                [
                    "curl",
                    "-sSL",
                    "-f",
                    "-A",
                    "research-script",
                    "--max-time",
                    "3000",
                    "--max-filesize",
                    "600000000",
                    "-o",
                    a,
                    url,
                ],
                capture_output=True,
                text=True,
            )
            time.sleep(1.5)
            if r.returncode == 0:
                break
            time.sleep(20)
        else:
            print("FAILED", url, r.stderr[:200], flush=True)
            info.append((x, "failed"))
            continue
        h = hashlib.sha256(open(a, "rb").read()).hexdigest()
        l = subprocess.run(
            ["7z", "l", "-slt", "-ba", a], capture_output=True, text=True, errors="surrogateescape"
        ).stdout
        mem = [m for m in re.findall(r"^Path = (.*)$", l, re.M) if m.lower().endswith(".xml")]
        oth = [m for m in re.findall(r"^Path = (.*)$", l, re.M) if not m.lower().endswith(".xml")]
        if x.lower().endswith(".gz"):
            mem = [urllib.parse.unquote(os.path.basename(x), "cp1250")]
            oth = []
        if oth:
            print("  other members", oth[:6], flush=True)
        for i, m in enumerate(mem):
            if x.lower().endswith(".gz"):
                p = subprocess.Popen(["gzip", "-dc", a], stdout=subprocess.PIPE)
            elif len(mem) == 1:
                p = subprocess.Popen(["7z", "x", "-so", a], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
            else:
                p = subprocess.Popen(
                    ["7z", "x", "-so", a, m], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL
                )
            try:
                n, hd = parse(p.stdout, m.encode("utf-8", "replace").decode(), url, rows, cnt, role)
                info.append(
                    (
                        x,
                        m.encode("utf-8", "replace").decode(),
                        n,
                        hd.get("DataOd"),
                        hd.get("DataDo"),
                        hd.get("LiczbaZdarzen"),
                        hd.get("DataZrzutu"),
                        h,
                    )
                )
            except Exception as ex:
                info.append((x, m.encode("utf-8", "replace").decode(), "ERROR", str(ex)[:200], h))
                p.kill()
            print("  ", info[-1][:7], flush=True)
        os.remove(a)
    D = pd.DataFrame(
        rows, columns="id date time zm zc rc rl foot foot_killed gx gy cx cy woj powiat dt file url".split()
    )
    json.dump({"info": info, "cnt": cnt, "role": role}, open(f"{R}old_{y}.json", "w"))
    D.to_parquet(out)
    print(
        y,
        "events",
        sum(v for k, v in cnt.items() if k.endswith("|n")),
        "rows",
        len(D),
        "killed",
        int((D.zm + D.zc).sum()),
        flush=True,
    )


if __name__ == "__main__":
    for y in map(int, sys.argv[1:]):
        year(y)
