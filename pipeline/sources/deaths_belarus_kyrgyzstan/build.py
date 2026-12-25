"""belarus_monthly.csv, kyrgyzstan_monthly.csv (police figures reported to UNECE) and the all-country extract
of the text volumes"""

import collections
import csv
import os
import sys

# working folder with the downloaded originals
SOURCES = os.environ.get("CLOCK_LAWS_SOURCES", "data/raw/sources")

C = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, C)
import read_un_volumes

O = SOURCES + "/deaths_belarus_kyrgyzstan/"
IA = "https://archive.org/details/"
SRC = {
    "RAS_2007": "https://web.archive.org/web/20121012134039/http://www.unece.org/fileadmin/DAM/trans/main/wp6/pdfdocs/RAS_2007.pdf",
    "RAS_2011b": "https://web.archive.org/web/20111027072330/http://www.unece.org:80/fileadmin/DAM/trans/main/wp6/pdfdocs/RAS_2011_Final_Version.pdf",
    "RAS-2015": "https://www.unece.org/fileadmin/DAM/trans/main/wp6/publications/RAS-2015.pdf",
    "RAS-FINAL-2015-r": "http://www.unece.org/fileadmin/DAM/trans/main/wp6/publications/RAS-FINAL-2015-r.pdf",
    "RAS-2017": "https://unece.org/fileadmin/DAM/trans/main/wp6/publications/RAS-2017.pdf",
    "RAS-2019": "https://unece.org/DAM/trans/main/wp6/publications/2020_INLAND_TRANSPORT_STATISTICS.pdf",
    "RAS_LVI": "https://unece.org/sites/default/files/2022-01/2113621_E_pdf_web.pdf",
    "RAS-2023": "https://unece.org/sites/default/files/2024-05/2325852_E_pdf_web.pdf",
}
ORDER = [
    "RAS_2007",
    "RAS_2011b",
    "RAS-2015",
    "RAS-2017",
    "RAS-2019",
    "RAS_LVI",
    "RAS-2023",
]  # later volume wins
# typed from the scanned volumes (microfiche, archive.org); (printed total, twelve months, volume, pdf page)
T = {
    "Belarus": {
        1993: (
            1759,
            [153, 128, 97, 100, 132, 143, 152, 189, 166, 225, 132, 142],
            "micro_IA41948440_0273",
            21,
        ),
        1994: (
            1670,
            [101, 93, 69, 104, 120, 135, 161, 174, 185, 188, 195, 145],
            "micro_IA41948440_0273",
            150,
        ),
        1995: (
            1781,
            [92, 109, 111, 117, 110, 169, 199, 203, 202, 198, 140, 131],
            "micro_IA41948440_0273",
            150,
        ),
        1996: (1727, [72, 70, 80, 81, 124, 172, 165, 212, 201, 203, 195, 152], "micro_IA41948446_0291", 24),
        1997: (1726, [81, 103, 116, 88, 114, 149, 175, 199, 208, 203, 166, 124], "micro_IA41948449_0253", 24),
        1998: (
            1843,
            [123, 102, 104, 102, 135, 164, 166, 208, 196, 213, 167, 163],
            "micro_IA41948452_0229",
            24,
        ),
        1999: (
            1764,
            [116, 103, 121, 89, 133, 151, 178, 166, 160, 189, 175, 183],
            "micro_IA41948452_0229",
            24,
        ),
        2000: (1594, [90, 105, 89, 104, 115, 131, 141, 132, 200, 159, 162, 166], "micro_IA40706409_0264", 34),
        2001: (1594, [103, 72, 82, 101, 101, 125, 157, 181, 168, 184, 185, 135], "micro_IA40706413_0009", 32),
        2002: (
            1728,
            [90, 102, 125, 106, 119, 125, 142, 172, 196, 177, 216, 158],
            "micro_IA40706413_0009",
            182,
        ),
    },
    "Kyrgyzstan": {
        1994: (622, [20, 24, 38, 34, 34, 41, 60, 45, 92, 64, 93, 77], "micro_IA41948440_0273", 159),
        1995: (627, [46, 42, 44, 39, 48, 40, 72, 69, 53, 66, 64, 44], "micro_IA41948440_0273", 159),
        1996: (663, [31, 36, 32, 21, 40, 59, 82, 90, 55, 66, 69, 82], "micro_IA41948446_0291", 34),
        1997: (685, [25, 28, 51, 38, 57, 59, 81, 62, 65, 84, 78, 57], "micro_IA41948449_0253", 34),
        1998: (585, [29, 26, 48, 36, 39, 46, 53, 63, 57, 73, 62, 53], "micro_IA41948452_0229", 33),
        1999: (585, [29, 28, 43, 34, 36, 59, 69, 46, 54, 69, 65, 53], "micro_IA40706406_0274", 33),
        2000: (611, [50, 35, 45, 32, 42, 47, 67, 74, 57, 69, 55, 38], "micro_IA40706409_0264", 43),
        2001: (703, [46, 30, 31, 49, 87, 55, 67, 65, 63, 94, 70, 46], "micro_IA40706413_0009", 42),
        2002: (725, [37, 36, 58, 31, 50, 49, 62, 91, 66, 107, 77, 61], "micro_IA40706413_0009", 191),
    },
}
D = "persons killed in road traffic accidents with personal injury, police count reported to UNECE (killed outright or died within 30 days)"
vol = {}
for v in ORDER:
    b, o = read_un_volumes.run(read_un_volumes.R + v + ".pdf")
    for (c, y), d in o.items():
        n = len(y) // (4 if len(y) == 8 else 3)
        ys = y[:n]
        off = 2 * n if len(y) == 4 * n else n  # accidents, (casualties,) killed, injured
        for j, yy in enumerate(ys):
            r = [d[m][0][off + j] if m in d and len(d[m][0]) == len(y) else None for m in range(0, 13)]
            vol.setdefault((c, yy), {})[v] = r
if __name__ == "__main__":
    rows = []
    for c in ("Belarus", "Kyrgyzstan"):
        have = {}
        for y, (tot, m, v, p) in T[c].items():
            assert sum(m) == tot, (c, y, sum(m), tot)
            have[y] = (
                m,
                IA + v,
                f"typed from the scanned volume, PDF page {p}; twelve months add up to the printed total {tot}",
            )
        for (cc, y), d in sorted(vol.items()):
            if cc != c:
                continue
            for v in ORDER:
                r = d.get(v)
                if r and None not in r[1:]:
                    t = r[0]
                    s = sum(r[1:])
                    if y in have:
                        print(c, y, v, "same" if have[y][0] == r[1:] else ("DIFFERS", have[y][0], r[1:]))
                    have[y] = (
                        r[1:],
                        SRC[v],
                        f"file (text of the PDF); twelve months add up to {s}"
                        + (f", printed total {t}" if t is not None else ", no total read"),
                    )
                    if t is not None and t != s:
                        print("SUM", c, y, v, s, t)
        for y in sorted(have):
            for i, k in enumerate(have[y][0]):
                rows.append([c, y, i + 1, k, have[y][1], have[y][2]])
        print(
            c,
            {
                y: (sum(have[y][0]), sum(have[y][0][i] for i in (0, 1, 10, 11)), sum(have[y][0][3:9]))
                for y in sorted(have)
            },
        )
        with open(O + c.lower() + "_monthly.csv", "w", newline="") as f:
            w = csv.writer(f)
            w.writerow("country,region,year,month,day,hour,killed,definition,source_url,how".split(","))
            for r in rows:
                if r[0] == c:
                    w.writerow([c, "", r[1], r[2], "", "", r[3], D, r[4], r[5]])
    n = collections.Counter()
    with open(O + "unece_killed_by_month_all_countries.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(
            ["country", "year", "volume", "source_url", "printed_total", "sum_of_months"]
            + [f"m{i}" for i in range(1, 13)]
        )
        for (c, y), d in sorted(vol.items()):
            for v, r in d.items():
                if None in r[1:]:
                    continue
                w.writerow([c, y, v, SRC[v], r[0] if r[0] is not None else "", sum(r[1:])] + r[1:])
                n["ok" if r[0] == sum(r[1:]) else ("no total" if r[0] is None else "sum differs")] += 1
    print(n)
