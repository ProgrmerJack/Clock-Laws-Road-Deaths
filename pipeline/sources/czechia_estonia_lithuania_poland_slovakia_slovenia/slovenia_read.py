"""Slovenia: police yearly files -> one row per crash (all crashes with a death or a severe injury kept)."""

import io
import os
import re
import zipfile

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
# working folder with the downloaded originals
SOURCES = os.environ.get("CLOCK_LAWS_SOURCES", "data/raw/sources")

B = SOURCES + "/czechia_estonia_lithuania_poland_slovakia_slovenia/raw/"
Q = {}
for f in ("archived_files.txt",):
    for l in open(os.path.join(HERE, f)):
        a = l.split()
        if len(a) == 3 and a[2].startswith("si/"):
            Q[int(a[2][5:9])] = f"https://web.archive.org/web/{a[0]}/{a[1]}"
UE = None


def fixed(y, z):
    global UE
    n = {k.lower(): k for k in z.namelist()}
    p = [k for k in n if re.match(r"pn\d", k.split("/")[-1])][0]
    o = [k for k in n if "pnose" in k][0]
    s = [k for k in n if "sifrant" in k]
    ue = dict(re.findall(r"^(55\d\d)\s+(.+?)\s*$", z.read(n[s[0]]).decode("cp1250"), re.M)) if s else {}
    P = []
    bad = 0
    for l in z.read(n[p]).decode("cp852", errors="replace").splitlines():
        if len(l) < 30:
            bad += 1
            continue
        P.append((l[:9], l[9], l[10:14], l[14:24], l[24:29], l))
    P = pd.DataFrame(P, columns="id cl ue date time raw".split())
    O = pd.DataFrame(
        [
            (l[:9], l[22:23], l[23:25])
            for l in z.read(n[o]).decode("cp852", errors="replace").splitlines()
            if len(l) > 22
        ],
        columns="id inj kind".split(),
    )
    g = O.groupby("id").agg(
        killed=("inj", lambda s: (s == "S").sum()),
        badly_hurt=("inj", lambda s: (s == "H").sum()),
        on_foot=("kind", lambda s: int((s == "PE").any())),
    )
    D = P.merge(g, left_on="id", right_index=True, how="left")
    D["region"] = D.ue.map(ue)
    D["pp"] = D.raw.str.contains("PLACEHOLDER")
    print(
        y,
        "bad lines",
        bad,
        "persons without crash",
        (~O.id.isin(P.id)).sum(),
        "crashes class S",
        (D.cl == "S").sum(),
        "with S person",
        (D.killed > 0).sum(),
        "inj codes",
        O.inj.value_counts().to_dict(),
    )
    D["gx"] = np.nan
    D["gy"] = np.nan
    return D


def csvy(y, d):
    d.columns = [c.strip() for c in d.columns]
    c = list(d.columns)
    k = c[0]
    inj = [x for x in c if x.startswith("Poskodba")][0]
    kind = [x for x in c if x.startswith("VrstaUdel")][0]
    d["S"] = d[inj].eq("SMRT")
    d["H"] = d[inj].eq("HUDA TELESNA POŠKODBA")
    d["PE"] = d[kind].eq("PEŠEC")
    f = (
        d.groupby(k)
        .agg(
            killed=("S", "sum"),
            badly_hurt=("H", "sum"),
            on_foot=("PE", lambda s: int(s.any())),
            cl=("KlasifikacijaNesrece", "first"),
            region=("UpravnaEnotaStoritve", "first"),
            date=("DatumPN", "first"),
            time=("UraPN", "first"),
            gx=("GeoKoordinataX", "first"),
            gy=("GeoKoordinataY", "first"),
            nd=("DatumPN", "nunique"),
            nt=("UraPN", "nunique"),
        )
        .reset_index()
        .rename(columns={k: "id"})
    )
    print(
        y,
        "crashes with >1 date/time",
        (f.nd > 1).sum(),
        (f.nt > 1).sum(),
        "class SMRT",
        f.cl.str.contains("SMRTN").sum(),
        "with death",
        (f.killed > 0).sum(),
        d[kind].value_counts().head(3).to_dict(),
    )
    return f


def dollar(y, z):
    # 2001-2004: fields separated by $, clock time given as the hour only
    n = {k.split("/")[-1].lower(): k for k in z.namelist()}
    yy = f"{y % 100:02d}"
    ue = dict(re.findall(r"^(55\d\d)\s+(.+?)\s*$", z.read(n["sifrant.txt"]).decode("cp1250"), re.M))
    P = pd.DataFrame(
        [
            l.split("$")[:5]
            for l in z.read(n[f"pn{yy}.txt"]).decode("cp1250").splitlines()
            if l.count("$") > 10
        ],
        columns="id cl ue date time".split(),
    )
    O = pd.DataFrame(
        [
            [c[0], c[6], c[7]]
            for c in (l.split("$") for l in z.read(n[f"pno{yy}.txt"]).decode("cp1250").splitlines())
            if len(c) > 8
        ],
        columns="id inj kind".split(),
    )
    g = O.groupby("id").agg(
        killed=("inj", lambda s: (s == "S").sum()),
        badly_hurt=("inj", lambda s: (s == "H").sum()),
        on_foot=("kind", lambda s: int((s == "PE").any())),
    )
    D = P.merge(g, left_on="id", right_index=True, how="left")
    D["region"] = D.ue.map(ue)
    D["gx"] = np.nan
    D["gy"] = np.nan
    D["time"] = D.time.str.strip() + ".??"
    print(
        y,
        "persons without crash",
        (~O.id.isin(P.id)).sum(),
        "dup",
        P.id.duplicated().sum(),
        "class S",
        (D.cl == "S").sum(),
        "with S person",
        (D.killed > 0).sum(),
        O.inj.value_counts().to_dict(),
        "hours",
        P.time.str.strip().value_counts().to_dict() if y == 2001 else "",
    )
    return D


out = []


def gh(y):
    # police files as re-issued in one CSV layout; copies in a public repository. 2001-2004: with minutes (the
    # older $-files hold the hour only); 2025-2026: hour only, part of the year
    f = f"{B}si/gh/pn{y}.csv"
    b = open(f, "rb").read()
    try:
        b.decode("utf-8-sig")
        e = "utf-8-sig"
    except UnicodeDecodeError:
        e = "cp1250"
    d = pd.read_csv(f, sep=";", dtype=str, encoding=e, keep_default_na=False)
    d["UraPN"] = d["UraPN"].str.strip().str.replace(r"^(\d{1,2})$", r"\1.??", regex=True)
    return d


for y in range(1995, 2027):
    src = Q.get(y)
    zf = f"{B}si/pn{y}.zip"
    if y in (2001, 2002, 2003, 2004, 2024, 2025, 2026):
        D = csvy(y, gh(y))
        src = f"https://www.policija.si/baza/pn{y}.zip (copy read at https://raw.githubusercontent.com/andrazmatkovic/traffic_accidents/main/data/pn{y}.csv)"
    elif os.path.exists(zf):
        z = zipfile.ZipFile(zf)
        nm = z.namelist()
        if any("pnose" in n.lower() for n in nm):
            D = fixed(y, z)
        elif any(re.search(r"/pno\d\d\.txt", n.lower()) for n in nm):
            D = dollar(y, z)
        else:
            n = [x for x in nm if x.lower().endswith(".csv") and re.search(r"pn\d{4}", x.lower())] or [
                x for x in nm if x.lower().endswith(".csv")
            ]
            D = csvy(
                y,
                pd.read_csv(
                    io.BytesIO(z.read(n[0])), sep=";", dtype=str, encoding="cp1250", keep_default_na=False
                ),
            )
            if len(n) > 1 or y < 2010:
                print("   members", nm)
    elif os.path.exists(f"{B}gh/pn{y}.csv"):
        D = csvy(
            y, pd.read_csv(f"{B}gh/pn{y}.csv", sep=";", dtype=str, encoding="cp1250", keep_default_na=False)
        )
        src = f"https://www.policija.si/baza/pn{y}.zip (copy read at https://github.com/TeamsInsane/PR25_3/blob/main/data/pn{y}.csv)"
    else:
        print(y, "missing")
        continue
    D["source_url"] = src
    D["fy"] = y
    out.append(D)
D = pd.concat(out, ignore_index=True)
D["date"] = D.date.str.replace(r"^(\d\d)\.(\d\d)\.(\d{4})$", r"\3-\2-\1", regex=True)
t = D.time.str.extract(r"^\s*(\d{1,2})[.:](\d{2}|\?\?)\s*$")
D["h"] = pd.to_numeric(t[0])
D["m"] = pd.to_numeric(t[1], errors="coerce")
print(
    "unparsed times",
    D[D.h.isna()].time.value_counts().head().to_dict(),
    "unparsed dates",
    (~D.date.str.match(r"^\d{4}-\d\d-\d\d$")).sum(),
)
print(
    D.groupby("fy")
    .agg(
        n=("id", "size"),
        k=("killed", "sum"),
        kc=("killed", lambda s: (s > 0).sum()),
        h=("badly_hurt", "sum"),
        foot=("on_foot", "sum"),
        z=("time", lambda s: (s.str.strip() == "00.00").sum()),
        y0=("date", "min"),
        y1=("date", "max"),
    )
    .to_string()
)
D.drop(columns=[c for c in ("raw", "pp", "nd", "nt") if c in D]).to_parquet(B + "si/si_all.parquet")
