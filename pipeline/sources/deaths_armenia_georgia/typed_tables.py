"""road deaths by month, Georgia and Armenia: 1993-2002 typed from the page images of the UN volumes, later
years from the text of the files"""

import os

import pandas as pd

# working folder with the downloaded originals
SOURCES = os.environ.get("CLOCK_LAWS_SOURCES", "data/raw/sources")

V = {
    "A": "https://archive.org/details/micro_IA41948440_0273",
    "B": "https://archive.org/details/micro_IA41948446_0291",
    "C": "https://archive.org/details/micro_IA41948449_0253",
    "D": "https://archive.org/details/micro_IA41948452_0229",
    "E": "https://archive.org/details/micro_IA40706406_0274",
    "F": "https://archive.org/details/micro_IA40706409_0264",
    "G": "https://archive.org/details/micro_IA40706413_0009",
}
T = {
    ("Armenia", 1993): ("A", 20, 318, [16, 14, 17, 25, 18, 29, 35, 38, 33, 34, 35, 24]),
    ("Armenia", 1994): ("A", 149, 262, [26, 7, 5, 23, 32, 25, 16, 25, 26, 25, 33, 19]),
    ("Armenia", 1995): ("A", 149, 299, [14, 18, 15, 14, 27, 26, 37, 34, 28, 31, 25, 30]),
    ("Armenia", 1996): ("B", 22, 359, [30, 19, 15, 15, 27, 32, 28, 42, 31, 23, 40, 57]),
    ("Armenia", 1997): ("C", 22, 261, [17, 19, 14, 13, 21, 20, 26, 30, 24, 27, 31, 19]),
    ("Armenia", 1998): ("C", 22, 316, [18, 11, 10, 23, 23, 30, 29, 41, 44, 29, 22, 36]),
    ("Armenia", 1999): ("E", 23, 229, [12, 28, 21, 11, 23, 14, 11, 20, 21, 23, 22, 23]),
    ("Armenia", 2000): ("F", 33, 214, [23, 9, 8, 7, 11, 16, 25, 35, 20, 15, 14, 31]),
    ("Armenia", 2001): (
        "G",
        31,
        237,
        [19, 11, 13, 20, 12, 138 - 122, 171 - 143, 41, 25, 19, 161 - 140, 131 - 119],
    ),
    ("Armenia", 2002): ("G", 180, 235, [15, 9, 12, 13, 17, 17, 15, 18, 50, 26, 29, 14]),
    ("Georgia", 1994): ("A", 155, 494, [43, 29, 17, 37, 32, 44, 52, 35, 47, 72, 49, 37]),
    ("Georgia", 1995): ("A", 155, 450, [42, 32, 35, 37, 34, 36, 29, 42, 31, 39, 55, 38]),
    ("Georgia", 1996): ("B", 29, 437, [31, 22, 37, 37, 35, 29, 40, 28, 42, 36, 43, 57]),
    ("Georgia", 1997): ("C", 29, 449, [37, 24, 15, 24, 25, 24, 58, 33, 28, 67, 54, 60]),
    ("Georgia", 1998): ("D", 29, 466, [34, 27, 36, 43, 23, 36, 39, 41, 44, 47, 48, 48]),
    ("Georgia", 1999): ("D", 29, 539, [57, 22, 45, 38, 36, 34, 48, 58, 43, 40, 63, 55]),
    ("Georgia", 2000): ("F", 39, 503, [45, 35, 42, 37, 40, 25, 40, 39, 44, 33, 74, 49]),
    ("Georgia", 2001): ("G", 37, 558, [50, 27, 49, 32, 37, 28, 66, 34, 49, 61, 64, 61]),
    ("Georgia", 2002): ("G", 37, 515, [43, 32, 37, 50, 20, 57, 45, 41, 43, 48, 52, 47]),
}
D = "persons killed in road traffic accidents with personal injury, police count reported to UNECE"
P = []
for (c, y), (v, p, total, m) in T.items():
    assert len(m) == 12 and sum(m) == total, (c, y, sum(m), total)
    how = (
        f"typed from the scanned volume, PDF page {p}; twelve months add up to the printed total {total}"
        + (
            "; June, July, November and December are the killed or injured minus the injured, the killed not printed"
            if (c, y) == ("Armenia", 2001)
            else ""
        )
    )
    P += [
        dict(country=c, region=None, year=y, month=i + 1, killed=k, definition=D, source_url=V[v], how=how)
        for i, k in enumerate(m)
    ]
U = pd.read_csv(SOURCES + "/deaths_belarus_kyrgyzstan/unece_killed_by_month_all_countries.csv")
U = U[U.country.isin(["Armenia", "Georgia"])]
for (c, y), g in U.groupby(["country", "year"]):
    rows = {tuple(r[[f"m{i}" for i in range(1, 13)]].astype(float)) for _, r in g.iterrows()}
    r = g.sort_values("volume").iloc[-1]
    s = sum(r[f"m{i}"] for i in range(1, 13))
    print(
        c,
        y,
        "volumes",
        list(g.volume),
        "identical" if len(rows) == 1 else "DIFFER",
        "| sum",
        int(s),
        "printed",
        r.printed_total,
        "" if s == r.printed_total else "<<<",
    )
    if (c, y) in T:
        continue
    P += [
        dict(
            country=c,
            region=None,
            year=int(y),
            month=i,
            killed=int(r[f"m{i}"]),
            definition=D,
            source_url=r.source_url,
            how=f"file {r.volume} (text of the PDF); twelve months add up to {int(s)}, printed total {'not read' if pd.isna(r.printed_total) else int(r.printed_total)}",
        )
        for i in range(1, 13)
    ]
X = pd.DataFrame(P)
for c in ("armenia", "georgia"):
    Z = X[X.country.str.lower() == c].sort_values(["year", "month"])
    Z.to_csv(SOURCES + f"/deaths_armenia_georgia/{c}_monthly.csv", index=False)
    print(c, len(Z), "months", Z.killed.sum(), "deaths", sorted(Z.year.unique()))
