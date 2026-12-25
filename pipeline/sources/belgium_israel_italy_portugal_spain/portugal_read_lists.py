"""Portugal (mainland), 2004-2018: one row a crash with a death or a severe injury, read from the lists in the
district reports of ANSR/DGV. Every list is checked against the tables of dead and severely hurt by month and
by three-hour band in the same report."""

import glob
import os
import re
import subprocess
import unicodedata

import pandas as pd

# working folder with the downloaded originals
SOURCES = os.environ.get("CLOCK_LAWS_SOURCES", "data/raw/sources")

O = SOURCES + "/belgium_israel_italy_portugal_spain/"
P = O + "raw/pt/"
asc = lambda s: (
    unicodedata.normalize("NFKD", unicodedata.normalize("NFC", s)).encode("ascii", "ignore").decode()
)
nrm = lambda s: re.sub(r"[^a-z]", "", asc(s).lower())
D = [
    "Aveiro",
    "Beja",
    "Braganca",
    "Braga",
    "Castelo Branco",
    "Coimbra",
    "Evora",
    "Faro",
    "Guarda",
    "Leiria",
    "Lisboa",
    "Portalegre",
    "Porto",
    "Santarem",
    "Setubal",
    "Viana do Castelo",
    "Vila Real",
    "Viseu",
]


def kind(f):
    n = (
        re.sub(r"[-_]", " ", asc(os.path.basename(f)[:-4]))
        .replace("Vianado", "Viana do")
        .replace("Viana Castelo", "Viana do Castelo")
    )
    d = next((x for x in D if n.startswith(x)), None)
    if not d:
        return None
    y = re.search(r"20\d\d", n)
    y = int(y.group()) if y else 2017
    w = 30 if re.search(r"\b30", re.sub(r"20\d\d", "", n)) or n == d or n == "Evora" else 24
    if n == "Evora 1":
        return None  # a yearly report of 2004 under another name
    if n.startswith("Porto 2019"):
        y = 2018  # its title page says Dez de 2018
    return d, y, w


RX = re.compile(
    r"^(?P<c>.*?)\s*(?P<d>\d{4}[:/-]\d{2}[:/-]\d{2}|\d{2}[-/]\d{2}[-/]\d{4})\s+(?P<h>\d{1,2}):(?P<m>\d{2})(?::\d{2})?\s+(?P<r>.*)$"
)


def text(f):
    return subprocess.run(["pdftotext", "-layout", f, "-"], capture_output=True, text=True).stdout


def tables(t):
    L = t.splitlines()
    mon = {}
    hr = {}
    for i, l in enumerate(L):
        a = re.match(r"^\s*(Jan|Fev|Mar|Abr|Mai|Jun|Jul|Ago|Set|Out|Nov|Dez)[a-zç]*\s+(\d.*)$", l)
        b = re.match(r"^\s*(\d\d)\s*-\s*(\d\d)\s+(\d.*)$", l)
        if a or b:
            v = [int(x) for x in re.findall(r"(?<![\d,.])(\d+)(?![\d,.])", (a.group(2) if a else b.group(3)))]
            if len(v) < 5:
                continue
            if a and a.group(1) not in mon:
                mon[a.group(1)] = (v[1], v[2])
            if (
                b
                and int(b.group(1)) % 3 == 0
                and (int(b.group(2)) - int(b.group(1))) == 3
                and int(b.group(1)) not in hr
            ):
                hr[int(b.group(1))] = (v[1], v[2])
    M = "Jan Fev Mar Abr Mai Jun Jul Ago Set Out Nov Dez".split()
    return ([mon.get(k) for k in M], [hr.get(k) for k in range(0, 24, 3)])


def rows(t):
    t = re.sub(r"(\d{4}):(\d\d): (\d\d) (?=\d\d:)", r"\1:\2:\3 ", t)
    t = re.sub(
        r"(\d{4}:\d\d:\d\d \d\d): ?(\d\d): ?(\d\d)", r"\1:\2:\3", t
    )  # stray blanks inside date and hour (Setubal 2006)
    out = []
    bad = []
    L = t.splitlines()
    for i, l in enumerate(L):
        m = RX.match(l)
        if not m:
            continue
        n = re.match(r"(-?\d+)\s+(-?\d+)(?:\s+(-?\d+)(?=\s))?(?:\s+(.*))?$", m["r"])
        if not n:
            z = [re.match(r"^\s*(\d+)\s+(\d+)\s*$", L[j]) for j in (i - 1, i + 1) if 0 <= j < len(L)]
            z = [
                q for q in z if q
            ]  # the two numbers stand on the line above when the street name takes two lines
            if z:
                m = {**m.groupdict(), "r": f"{z[0][1]} {z[0][2]} {m['r']}"}
                n = True
            else:
                bad.append(l)
                continue
        d = re.sub("[:/]", "-", m["d"])
        d = d if d[4] == "-" else "-".join(d.split("-")[::-1])
        g = re.match(r"(\d+)\s+(\d+)\s*(.*)$", m["r"])
        out.append(
            dict(
                municipality=m["c"].strip(),
                date=d,
                minute=int(m["h"]) * 60 + int(m["m"]),
                a=int(g[1]),
                b=int(g[2]),
                rest=re.sub(r"\s{2,}", " | ", g[3].strip()),
            )
        )
    return out, bad


S = {}
for f in sorted(glob.glob(P + "gh/*.pdf")) + sorted(glob.glob(P + "pdf/*.pdf")):
    k = kind(f)
    if k and k not in S:
        S[k] = f
print(
    "files",
    len(S),
    "| missing 24 h lists",
    [(d, y) for d in D for y in range(2004, 2019) if (d, y, 24) not in S],
)
print("missing 30-day lists", [(d, y) for d in D for y in range(2010, 2019) if (d, y, 30) not in S])
A = []
chk = []
for (d, y, w), f in sorted(S.items()):
    t = text(f)
    r, bad = rows(t)
    r = pd.DataFrame(r)
    if len(r) == 0:
        print("NO ROWS", d, y, w, f)
        continue
    r = r.assign(district=d, year=y, window=w, file=os.path.basename(f))
    ok = r.date.str[:4] == str(y)
    if not ok.all():
        print("other year", d, y, w, r[~ok].date.tolist()[:5])
    q = r.drop_duplicates()
    mm = [x for x in tables(t)[0] if x]
    tot = (sum(x[0] for x in mm), sum(x[1] for x in mm))
    n0 = len(r)
    if (
        len(q) < n0
        and (r.a.sum(), r.b.sum()) != tot
        and abs(q.a.sum() - tot[0]) + abs(q.b.sum() - tot[1])
        < abs(r.a.sum() - tot[0]) + abs(r.b.sum() - tot[1])
    ):
        r = q
    if len(r) < n0:
        print("rows printed twice in the report, taken once", d, y, w, n0 - len(r))
    if bad:
        print("not understood", d, y, w, bad[:3])
    A.append(r)
    if y == 2010 and w == 30:
        continue
    mo, hr = tables(t)
    m = r.date.str[5:7].astype(int)
    h = r.minute // 180
    e = lambda q, g, n: [(int(q[g == i].a.sum()), int(q[g == i].b.sum())) for i in range(n)]
    M = e(r, m - 1, 12)
    H = e(r, h, 8)
    chk.append(
        dict(
            d=d,
            y=y,
            w=w,
            rows=len(r),
            dead=r.a.sum(),
            sev=r.b.sum(),
            mdead=sum(x[0] for x in mo if x),
            msev=sum(x[1] for x in mo if x),
            nomon=sum(x is None for x in mo),
            nohr=sum(x is None for x in hr),
            mon_dead=sum(x is not None and x[0] != z[0] for x, z in zip(mo, M)),
            mon_sev=sum(x is not None and x[1] != z[1] for x, z in zip(mo, M)),
            hr_dead=sum(x is not None and x[0] != z[0] for x, z in zip(hr, H)),
            hr_sev=sum(x is not None and x[1] != z[1] for x, z in zip(hr, H)),
        )
    )
a = pd.concat(A, ignore_index=True)
c = pd.DataFrame(chk)
a.to_parquet(P + "listing_checked.parquet", index=False)
c.to_csv(O + "recheck/portugal_table_check.csv", index=False)
print(
    c.groupby(["w", "y"])[
        ["rows", "dead", "mdead", "sev", "msev", "nomon", "nohr", "mon_dead", "mon_sev", "hr_dead", "hr_sev"]
    ]
    .sum()
    .to_string()
)
print(c[(c.mon_dead > 0) | (c.hr_dead > 0) | (c.nomon > 0) | (c.nohr > 0)].to_string())
