"""Rosstat table 3.4a: registered deaths from transport accidents and from road accidents by region,
cumulative from January, this and the previous year."""

import glob
import os
import re

import openpyxl
import pandas as pd
import xlrd
from read_police_tables import canon

# working folder with the downloaded originals
SOURCES = os.environ.get("CLOCK_LAWS_SOURCES", "data/raw/sources")

B = SOURCES + "/deaths_russia/"
MN = [
    "январ",
    "феврал",
    "март",
    "апрел",
    "ма[йя]",
    "июн",
    "июл",
    "август",
    "сентябр",
    "октябр",
    "ноябр",
    "декабр",
]


def grid(f):
    if f.endswith("x"):
        ws = openpyxl.load_workbook(f, data_only=True).worksheets[0]
        return [[("" if c is None else c) for c in r] for r in ws.iter_rows(values_only=True)]
    ws = xlrd.open_workbook(f).sheet_by_index(0)
    return [ws.row_values(i) for i in range(ws.nrows)]


def main():
    out = []
    for f in sorted(glob.glob(B + "raw/gks/*4a.xls*")):
        b = os.path.basename(f)
        try:
            G = grid(f)
        except Exception as e:
            print(b, "ERR", str(e)[:80])
            continue
        head = " ".join(" ".join(str(c) for c in r) for r in G[:5]).lower()
        head = " ".join(head.split())
        y = int(re.search(r"(20\d\d) года", head)[1])
        per = re.search(r"за (.*?)20\d\d года", head)[1]
        ms = [i + 1 for i, m in enumerate(MN) if re.search(m, per)]
        first, last = (min(ms), max(ms))
        col = {}
        for r in G[:18]:
            for j, c in enumerate(r):
                s = " ".join(str(c).lower().split())
                if "дорожно" in s:
                    col.setdefault("road", j)
                elif "транспортн" in s:
                    col.setdefault("transport", j)
        D = {}
        bad = []
        for r in G:
            n = " ".join(str(r[0]).split())
            if not n or not any(isinstance(x, (int, float)) for x in r[1:]):
                continue
            c = canon(n)
            if c is None and re.search("федеральный округ", n):
                continue
            if re.search(r"в том числе|без авт|Тюменская область без|Архангельская область без", n):
                bad.append(n)
            if c is None:
                bad.append(n)
                continue
            if c.startswith("DISTRICT"):
                continue
            if c in D:
                bad.append("DOUBLE " + n)
                continue
            D[c] = r
        msg = []
        for k, j in col.items():
            for o, yy in ((0, y), (1, y - 1)):
                nat = D["RUSSIA"][j + o]
                v = {c: r[j + o] for c, r in D.items() if c != "RUSSIA"}
                s = sum(x for x in v.values() if isinstance(x, (int, float)))
                # Nenets is part of Arkhangelsk, Khanty-Mansi and Yamal are part of Tyumen in Rosstat's rows
                sub = sum(
                    v.get(c, 0) or 0
                    for c in ("Nenets", "Khanty-Mansi", "Yamalo-Nenets")
                    if isinstance(v.get(c, 0), (int, float))
                )
                msg.append(f"{k}{yy}: nat {nat:.0f} sum-sub {s - sub - nat:+.0f}")
                for c, x in {**v, "RUSSIA": nat}.items():
                    out.append(
                        dict(
                            region=c,
                            year=yy,
                            first=first,
                            to_month=last,
                            kind=k,
                            deaths=x if isinstance(x, (int, float)) else 0,
                            role="own" if o == 0 else "year before",
                            file=b,
                        )
                    )
        print(b, y, first, last, len(D), msg, bad[:8])
    pd.DataFrame(out).to_csv(B + "work/rosstat_region_cum.csv", index=False)


if __name__ == "__main__":
    main()
