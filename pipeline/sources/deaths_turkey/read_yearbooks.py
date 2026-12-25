"""Deaths by month from the TÜİK yearbooks (text layer): table 3.1 (police area; 2013 whole country) and table
8.1 (gendarmerie area). Writes raw/yearbooks/months.csv and compares with ITF."""

import os
import pathlib
import re
import subprocess

import pandas as pd

# working folder with the downloaded originals
SOURCES = os.environ.get("CLOCK_LAWS_SOURCES", "data/raw/sources")

B = pathlib.Path(SOURCES + "/deaths_turkey/raw/yearbooks")
PDF = re.compile
MON = [
    "january",
    "february",
    "march",
    "april",
    "may",
    "june",
    "july",
    "august",
    "september",
    "october",
    "november",
    "december",
]


def text(y):
    f = B / f"{y}.txt"
    if not f.exists():
        subprocess.run(["pdftotext", "-layout", str(B / f"{y}.pdf"), str(f)], stderr=subprocess.DEVNULL)
    return f.read_text(errors="replace").split("\n")


def nums(s):
    s = re.sub(r"\s-\s", "  ", s)
    return [
        int(re.sub(r"\D", "", x))
        for x in re.findall(r"(?<![\d,.])\d{1,3}(?:[ .]\d{3})+(?![\d,.])|(?<![\d,.])\d+(?![\d,.])", s)
    ]


def table(L, i, col):
    out = {}
    tot = None
    for l in L[i : i + 75]:
        k = l.lower()
        a = re.split(r"(?:-|–)\s*(?:total|" + "|".join(MON) + r")\b", k, maxsplit=1)
        if len(a) < 2:
            continue
        n = nums(l[len(a[0]) :])
        w = re.search(r"(?:-|–)\s*(total|" + "|".join(MON) + r")\b", k).group(1)
        if len(n) <= col:
            continue
        if w == "total" and tot is None and len(n) >= 5:
            tot = n[col]
        if w in MON and w not in out:
            out[w] = n[col]
        if len(out) == 12:
            break
    return tot, out


if __name__ == "__main__":
    r = []
    for y in range(2003, 2014):
        L = text(y)
        for name, pat, col in (
            ("police", r"^\s*3\.1\.?\s.*[Aa]ylara", 4 if y < 2008 else 3),
            ("gendarmerie", r"^\s*8\.1\.?\s.*[Aa]ylara ve", 3),
        ):
            hit = [
                i
                for i, l in enumerate(L)
                if re.search(pat, l) and not re.search(r"by months?\b.*\d{4}\s*$|\s\d{2,3}\s{3,}", l)
            ]
            for i in hit:
                t, o = table(L, i, col)
                if len(o) == 12:
                    r.append(
                        dict(year=y, part=name, total=t, **{str(k + 1): o[m] for k, m in enumerate(MON)})
                    )
                    break
            else:
                print(y, name, "NOT PARSED", hit)
    d = pd.DataFrame(r)
    d["sum"] = d[[str(k) for k in range(1, 13)]].sum(axis=1)
    print(d.to_string())
    d.to_csv(B / "months.csv", index=False)
    I = pd.read_csv("data/raw/registers/itf_road_deaths_short_term.csv", low_memory=False)
    I = I[(I.REF_AREA == "TUR") & (I.FREQ == "M") & (I.MEASURE == "FATALITIES")]
    itf = {(int(a[:4]), int(a[5:])): v for a, v in zip(I.TIME_PERIOD, I.OBS_VALUE)}
    bad = d[d.total != d["sum"]]
    print("tables whose months do not add to the printed total:", len(bad))
    for y, g in d.groupby("year"):
        s = g[[str(k) for k in range(1, 13)]].sum()
        df = [(m, int(s[str(m)]), int(itf[(y, m)])) for m in range(1, 13) if s[str(m)] != itf[(y, m)]]
        print(
            y,
            list(g.part),
            "police+gendarmerie",
            int(s.sum()),
            "ITF",
            int(sum(itf[(y, m)] for m in range(1, 13))),
            "months that differ",
            df,
        )
