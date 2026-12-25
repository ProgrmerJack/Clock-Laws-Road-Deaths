"""UNECE "Statistics of Road Traffic Accidents in Europe and North America": killed by month, all countries,
all volumes at hand"""

import glob
import os
import re
import subprocess
import sys

# working folder with the downloaded originals
SOURCES = os.environ.get("CLOCK_LAWS_SOURCES", "data/raw/sources")

R = SOURCES + "/deaths_belarus_kyrgyzstan/raw/unece/"
MO = "January February March April May June July August September October November December".split()
NUM = r"(?:\d{1,3}(?: \d{3})+|\d+|…|\.\.\.|-|–|\(?[a-e]\))[a-e*]?"
CN = [
    "Albania",
    "Andorra",
    "Armenia",
    "Austria",
    "Azerbaijan",
    "Belarus",
    "Belgium",
    "Bosnia and Herzegovina",
    "Bulgaria",
    "Canada",
    "Croatia",
    "Cyprus",
    "Czech Republic",
    "Czechia",
    "Denmark",
    "Estonia",
    "Finland",
    "France",
    "Georgia",
    "Germany",
    "Greece",
    "Hungary",
    "Iceland",
    "Ireland",
    "Israel",
    "Italy",
    "Kazakhstan",
    "Kyrgyzstan",
    "Latvia",
    "Liechtenstein",
    "Lithuania",
    "Luxembourg",
    "Malta",
    "Monaco",
    "Montenegro",
    "Netherlands",
    "North Macedonia",
    "The former Yugoslav Republic of Macedonia",
    "FYR of Macedonia",
    "Norway",
    "Poland",
    "Portugal",
    "Republic of Moldova",
    "Moldova",
    "Romania",
    "Russian Federation",
    "San Marino",
    "Serbia and Montenegro",
    "Serbia",
    "Slovakia",
    "Slovenia",
    "Spain",
    "Sweden",
    "Switzerland",
    "Tajikistan",
    "Turkey",
    "Türkiye",
    "Turkmenistan",
    "Ukraine",
    "United Kingdom",
    "United States",
    "Uzbekistan",
]


def vals(s):
    return [x for x in re.split(r"\s{2,}", s.strip()) if x]


def num(x):
    x = re.sub(r"[*a-e()]", "", x).replace(" ", "").replace("\xa0", "").replace(",", "")
    return int(x) if x.isdigit() else (0 if x in ("-", "–") else None)


def run(f):
    b = os.path.basename(f)[:-4]
    p = R + b + ".txt"
    if not os.path.exists(p):
        subprocess.run(["pdftotext", "-layout", f, p])
    L = open(p, encoding="utf8", errors="replace").read().split("\n")
    out = {}
    ctry = None
    yrs = None
    for i, l in enumerate(L):
        s = l.strip()
        for c in CN:
            if (
                re.fullmatch(re.escape(c) + r"(\s*[-–]\s*.+)?(\s*\d|\*)?", s)
                or re.fullmatch(re.escape(c.replace(" ", "")) + r"(\(cont.*\))?\d?\*?", s.replace(" ", ""))
            ) and not re.search(r"\d{2,}", s):
                ctry = c
        y = re.findall(r"\b(?:19[89]\d|20[0-2]\d)\b", s)
        if len(y) >= 4 and re.fullmatch(r"[\d\s*]+", s):
            yrs = [int(v) for v in y]
        m = re.match(r"\s*(3(?:0[1-9]|1[0-2])|)\s*[-–]?\s*(" + "|".join(MO) + r")\b(.*)$", l)
        if m and ctry and yrs:
            v = [num(x) for x in vals(m.group(3))]
            out.setdefault((ctry, tuple(yrs)), {}).setdefault(MO.index(m.group(2)) + 1, (v, i + 1))
        m = re.match(r"\s*1?\s*All accidents\s*[-–]?\s*Total(.*)$", l)
        if m and ctry and yrs:
            out.setdefault((ctry, tuple(yrs)), {}).setdefault(0, ([num(x) for x in vals(m.group(1))], i + 1))
    return b, out


if __name__ == "__main__":
    for f in sorted(glob.glob(R + "*.pdf")):
        if os.path.getsize(f) < 10000:
            continue
        b, o = run(f)
        print("#####", b, len(o))
        for (c, y), d in o.items():
            if c in ("Belarus", "Kyrgyzstan") or "-v" in sys.argv:
                print(c, y, {k: v[0] for k, v in sorted(d.items())})
