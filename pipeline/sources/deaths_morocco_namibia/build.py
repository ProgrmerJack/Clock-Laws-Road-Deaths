"""Morocco and Namibia: road deaths by month from the downloaded reports; every table is checked against its
printed total."""

import csv
import json
import os
import re
import subprocess

# working folder with the downloaded originals
SOURCES = os.environ.get("CLOCK_LAWS_SOURCES", "data/raw/sources")

R = SOURCES + "/deaths_morocco_namibia/raw/"
O = SOURCES + "/deaths_morocco_namibia/"
HEAD = "country,region,year,month,day,hour,killed,definition,source_url,how".split(",")


def txt(f):
    return subprocess.run(["pdftotext", "-layout", R + f, "-"], capture_output=True, text=True).stdout


def num(s):
    return int(s.replace(" ", "").replace("'", ""))


# ---------- Morocco: annual "Recueil" (definitive)
DEF_MA = "killed = died within 30 days of the crash (definition as printed in the 2011 and 2015 reports); definitive figures from the forms of police and gendarmerie (Recueil)"
DEF_L = "killed; definitive figures from the forms of police and gendarmerie (Recueil); same series in the ten-year tables of the reports, but the online edition of this year prints no definition"
PRINTED = {
    2011: 4222,
    2012: 4167,
    2013: 3832,
    2014: 3489,
    2015: 3776,
    2016: 3785,
    2018: 3736,
    2019: 3622,
    2020: 3005,
    2021: 3685,
    2022: 3499,
    2023: 3819,
    2024: 4024,
}
rows = []
ma = {}
split = {}
pat = re.compile(r"^\s*(JANV|FEV|MARS|AVR|MAI|JUIN|JUIL|AOUT|SEPT|OCT|NOV|DEC)[A-Z]*\s+(.*)$")
U = {y: f"https://www.cner.ma/Recueils-Accidents/Recueil-{y}.pdf" for y in range(2018, 2025)}
U[2011] = (
    "https://web.archive.org/web/20150510155113/http://www.mtpnet.gov.ma/routier/Infrastructures-Routieres/Reseau-Routier-du-Royaume/Documents/accident2011.pdf"
)
EQ = "http://www.equipement.gov.ma/AR/Infrastructures-routieres/Reseau-Routier-du-Maroc/Documents/"
U[2014] = (
    "https://web.archive.org/web/20240521055004/"
    + EQ.replace("http:", "https:")
    + "Recueil%20des%20accidents%20de%202014.pdf"
)
U[2015] = (
    "https://web.archive.org/web/20240521082702/"
    + EQ.replace("http:", "https:")
    + "Recueil%20des%20accidents%20de%202015%20VF.pdf"
)
U[2016] = (
    "https://web.archive.org/web/20200620200134/" + EQ + "Recueil%20des%20accidents%20de%202016%20VF.pdf"
)
acc = {}


def fix2016(
    t,
):  # October to December are printed on two half lines (towns+outside above, month and totals below)
    L = t.split("\n")
    out = []
    for i, l in enumerate(L):
        m = re.match(r"^(OCTOBRE|NOVEMBRE|DECEMBRE)\s+(\d.*)$", l.strip())
        if m and len(m.group(2).split()) == 7:
            j = i - 1
            while not L[j].strip():
                j -= 1
            out.append(m.group(1) + " " + L[j].strip() + " " + m.group(2))
        else:
            out.append(l)
    return "\n".join(out)


for y in [2011, 2014, 2016] + list(range(2018, 2025)):
    t = txt("ma_acc2011.pdf" if y == 2011 else f"ma_{y}.pdf")
    if y == 2016:
        t = fix2016(t)
    i = [m.start() for m in re.finditer(r"VICTIMES PAR MOIS ET TRIMESTRES " + str(y), t)][-1]
    got = []
    for line in t[i:].split("\n"):
        m = pat.match(line)
        if m:
            s = re.sub(r"(?<=\d) (?=\d{3}(\s|$))", "", m.group(2)) if y == 2020 else m.group(2)
            v = [int(x) for x in s.split()]
            assert len(v) == 17, (y, line, len(v))
            # out: nm,mort,T,BL,BG | in: nm,mort,T,BL,BG | tot: nm,mort,acc,T,BL,BG,B
            assert v[2] + v[7] == v[13], (y, line)
            assert v[1] + v[6] == v[11]
            assert v[0] + v[5] == v[10]
            assert v[10] + v[11] == v[12]
            assert v[14] + v[15] == v[16]
            got.append(v)
        if len(got) == 12:
            break
    ma[y] = [v[13] for v in got]
    acc[y] = [v[12] for v in got]
    assert sum(ma[y]) == PRINTED[y], (y, sum(ma[y]))
    for k in range(12):
        rows.append(["Morocco", "", y, k + 1, "", "", ma[y][k], DEF_MA if y < 2018 else DEF_L, U[y], "file"])
S13 = "https://www.slideshare.net/slideshow/2014-48578609/48578609"
ma[2013] = [305, 264, 243, 284, 288, 286, 314, 509, 352, 408, 299, 280]
pct = [0.66, -5.38, -24.77, -16.96, -16.76, -18.75, -18.02, 18.10, -20.54, 13.02, -0.99, -7.28]
ma[2012] = []
for v, p in zip(ma[2013], pct):
    c = [n for n in range(100, 900) if abs(100 * (v / n - 1) - p) <= 0.00501]
    assert len(c) == 1, (v, p, c)
    ma[2012].append(c[0])
assert sum(ma[2013]) == 3832 and sum(ma[2012]) == 4167
# 2015: the pages are drawn as pictures; page 65 typed by eye, outside towns + inside towns = total, sums to
# the printed totals
o15 = [160, 131, 176, 246, 177, 173, 282, 284, 269, 209, 232, 208]
i15 = [108, 73, 91, 85, 100, 90, 93, 120, 139, 122, 96, 112]
ma[2015] = [268, 204, 267, 331, 277, 263, 375, 404, 408, 331, 328, 320]
acc[2015] = [5488, 4989, 5889, 6127, 6544, 6404, 7673, 7397, 7316, 6803, 6574, 6799]
assert (
    [a + b for a, b in zip(o15, i15)] == ma[2015]
    and sum(o15) == 2547
    and sum(i15) == 1229
    and sum(ma[2015]) == 3776
    and sum(acc[2015]) == 78003
)
acc[2013] = [5066, 4674, 5027, 5399, 5866, 5602, 5769, 6916, 6066, 6211, 5448, 5882]
assert sum(acc[2013]) == 67926
# second check: deaths per 100 crashes as printed one year later
R13 = [6.02, 5.65, 4.83, 5.26, 4.91, 5.11, 5.44, 7.36, 5.80, 6.57, 5.49, 4.76]
R15 = [4.88, 4.09, 4.53, 5.40, 4.23, 4.11, 4.89, 5.46, 5.58]
for y, r in ((2013, R13), (2015, R15)):
    for k, x in enumerate(r):
        assert abs(100 * ma[y][k] / acc[y][k] - x) <= 0.0051, (y, k, 100 * ma[y][k] / acc[y][k], x)
print("rates printed in the 2014 and 2016 reports agree with the 2013 and 2015 months")
for k in range(12):
    rows.append(
        [
            "Morocco",
            "",
            2012,
            k + 1,
            "",
            "",
            ma[2012][k],
            DEF_MA
            + "; whole number recovered from the printed 2013 figure and its printed change against 2012 (two decimals; only one whole number fits; year sums to the printed 4167)",
            S13 + " (slide 15)",
            "typed",
        ]
    )
    rows.append(
        [
            "Morocco",
            "",
            2013,
            k + 1,
            "",
            "",
            ma[2013][k],
            DEF_MA + "; labels of a bar chart of the road safety committee (CNPAC)",
            S13 + " (slide 15)",
            "typed",
        ]
    )
    rows.append(["Morocco", "", 2015, k + 1, "", "", ma[2015][k], DEF_MA, U[2015] + " (page 65)", "typed"])
rows.sort(key=lambda r: (r[2], r[3]))
with open(O + "morocco_monthly_definitive.csv", "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(HEAD)
    w.writerows(rows)
print("Morocco definitive", len(rows))
[print(y, ma[y], sum(ma[y])) for y in sorted(ma)]
# ---------- Morocco: killed by hour of the clock and year
hr = {
    2015: [
        109,
        124,
        83,
        74,
        67,
        82,
        117,
        170,
        179,
        120,
        141,
        154,
        182,
        171,
        157,
        119,
        182,
        222,
        260,
        265,
        245,
        214,
        196,
        143,
    ]
}
for y in [2011, 2014, 2016] + list(range(2018, 2025)):
    t = txt("ma_acc2011.pdf" if y == 2011 else f"ma_{y}.pdf")
    g = {}
    for line in t.split("\n"):
        m = re.match(r"^\s*(\d\d) A (\d\d)\s+(\d.*)$", line)
        if m and int(m.group(2)) == int(m.group(1)) + 1 and int(m.group(1)) not in g:
            v = [int(x) for x in m.group(3).split()]
            if len(v) == 16:
                kd, a, b = v[13], v[2], v[7]
            elif len(v) == 18:
                kd, a, b = v[15], v[3], v[9]
            else:
                continue
            assert a + b == kd, (y, line)
            g[int(m.group(1))] = kd
    assert len(g) == 24, (y, sorted(g))
    hr[y] = [g[h] for h in range(24)]
rows = []
for y in sorted(hr):
    assert sum(hr[y]) == PRINTED[y], (y, sum(hr[y]), PRINTED[y])
    for h in range(24):
        rows.append(
            [
                "Morocco",
                "",
                y,
                "",
                "",
                h,
                hr[y][h],
                (DEF_MA if y < 2018 else DEF_L) + "; whole year by hour of the clock (hour 0 = 00 to 01)",
                U[y] + (" (page 70)" if y == 2015 else ""),
                "typed" if y == 2015 else "file",
            ]
        )
with open(O + "morocco_hour_by_year.csv", "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(HEAD)
    w.writerows(rows)
print("Morocco hours", len(rows), sorted(hr))
# ---------- Namibia: MVA Fund Crash and Claims Reports
DEF_NA = "killed = died within 30 days (WHO method, used by the MVA Fund since 2009); crashes with injury or death reported to the MVA Fund call centre, checked with police, ambulances and hospitals"
W = "https://web.archive.org/web/"
B = "http://www.mvafund.com.na/index.php/shortcode/accordion/"
NU = {
    2014: W + "20160331070421/" + B + "crash-and-claims-reports?download=41:crash-and-claims-report-2014",
    2016: W + "20180121071416/" + B + "tab?download=64:road-crash-and-claims-report-2016",
    2017: W + "20200227085300/" + B + "tab?download=101:road-crash-and-claims-report-2017",
    2021: "https://www.mvafund.com.na/download/mva-fund-road-crash-claims-report-2021/",
    2022: "https://www.mvafund.com.na/download/mva-fund-crash-claims-report-2022/",
    2023: "https://www.mvafund.com.na/download/mva-fund-crash-claims-report-2023/",
    2024: "https://www.mvafund.com.na/download/mva-fund-road-crash-claims-2024/",
}
MON = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
spec = {
    2014: ([2012, 2013, 2014], r"Month +2012 +2013 +2014", 0),
    2016: ([2012, 2013, 2014, 2015, 2016], r"Table 10: Fatalities per month \(2012", 0),
    2017: ([2013, 2014, 2015, 2016, 2017], r"Table 10: Fatalities per month \(2013", 1),
    2021: ([2017, 2018, 2019, 2020, 2021], r"Table 10: Fatalities per Month \(2017", 1),
    2022: ([2022, 2021, 2020, 2019, 2018], r"Table 10\. Fatalities per months \| 2018 - 2022\s+Month", 1),
    2023: ([2023, 2022, 2021, 2020, 2019], r"Table 10\. Fatalities per months 2019", 1),
    2024: ([2024, 2023, 2022, 2021, 2020], r"Table 10: Fatalities per months \| 2020", 1),
}
ed = {}
for e, (ys, p, pc) in spec.items():
    t = txt(f"na_ccr{e}.pdf")
    i = [m.start() for m in re.finditer(p, re.sub(r"(?<=\S)[ ]+(?=\|)", " ", t) if False else t)]
    if not i:
        i = [m.start() for m in re.finditer(p.replace(" ", r"\s+"), t)]
    i = i[-1]
    tab = {}
    tot = None
    for line in t[i : i + 9000].split("\n"):
        m = re.search(
            r"(?:^|\s)(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sept?|Oct|Nov|Dec|TOTAL|Total)\s+(\d.*)$", line
        )
        if not m:
            continue
        v = re.findall(r"(\d+)(%?)", m.group(2))
        v = (
            [int(a) for a, b in v if not b]
            if e in (2014, 2016, 2017, 2021, 2022, 2024)
            else [int(a) for a, b in v][::2]
        )
        v = v[: len(ys)]
        if m.group(1).lower() == "total":
            tot = v
            break
        k = MON.index(m.group(1)[:3])
        if k not in tab:
            tab[k] = v
    assert len(tab) == 12 and all(len(x) == len(ys) for x in tab.values()), (e, tab)
    for j, y in enumerate(ys):
        ser = [tab[k][j] for k in range(12)]
        ed[e, y] = (ser, tot[j])
        print(
            "Namibia edition",
            e,
            "year",
            y,
            ser,
            "sum",
            sum(ser),
            "printed",
            tot[j],
            "" if sum(ser) == tot[j] else "<<< DIFFERS",
        )
json.dump({f"{e}_{y}": v for (e, y), v in ed.items()}, open(O + "raw/na_editions.json", "w"))
latest = {
    2012: 2016,
    2013: 2017,
    2014: 2017,
    2015: 2017,
    2016: 2017,
    2017: 2021,
    2018: 2022,
    2019: 2023,
    2020: 2024,
    2021: 2024,
    2022: 2024,
    2023: 2024,
    2024: 2024,
}
rows = []
for y, e in latest.items():
    for k in range(12):
        rows.append(
            ["Namibia", "", y, k + 1, "", "", ed[e, y][0][k], DEF_NA + f"; report {e}", NU[e], "file"]
        )
with open(O + "namibia_monthly.csv", "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(HEAD)
    w.writerows(rows)
print("Namibia", len(rows))

# ---------- Namibia: police forms (National Road Safety Council), only years with winter time
NR = {
    2009: ("20161226120557", "25b_2009"),
    2010: ("20160531045431", "454_2010"),
    2011: ("20180827024727", "eac_2011"),
    2012: ("20180417183234", "51d_2012"),
}
rows = []
FULL = [
    "January",
    "February",
    "March",
    "April",
    "May",
    "June",
    "July",
    "August",
    "September",
    "October",
    "November",
    "December",
]
col = {2009: 2, 2010: 2, 2011: 1, 2012: 1}
pr = {2009: 278, 2010: 313, 2011: 400, 2012: 382}
nt = {
    2009: "not adjusted to 30 days",
    2010: "not adjusted to 30 days as far as the report says",
    2011: "report says adjusted to 30 days; 5 more deaths without month",
    2012: "report says raised by the factor 1.3 to 30 days; months sum to 383, printed total 382",
}
for y, (ts, name) in NR.items():
    t = txt(f"nrsc{y}.pdf")
    i = [
        m.start()
        for m in re.finditer(r"Table (9|11): (Crashes|Collisions) and [Ii]njury severity by month", t)
    ][-1]
    g = {}
    for line in t[i : i + 6000].split("\n"):
        m = re.match(r"^\s*(" + "|".join(FULL) + r")\s+(\d.*)$", line)
        if m and m.group(1) not in g:
            g[m.group(1)] = int(m.group(2).replace(",", "").split()[col[y]])
    ser = [g[m] for m in FULL]
    print("NRSC", y, ser, "sum", sum(ser), "printed", pr[y])
    for k in range(12):
        rows.append(
            [
                "Namibia",
                "",
                y,
                k + 1,
                "",
                "",
                ser[k],
                "killed according to police crash forms (National Road Safety Council); "
                + nt[y]
                + "; NOT comparable with the MVA Fund series",
                f"https://web.archive.org/web/{ts}/http://www.nrsc.org.na/files/downloads/{name}%20Road%20Accident%20Statistical%20Report.pdf",
                "file",
            ]
        )
with open(O + "namibia_police_2009_2012.csv", "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(HEAD)
    w.writerows(rows)
# ---------- Morocco 2025, provisional (NARSA note of February 2026, labels of the bar chart on page 3; the final total is 4786)
p25 = [358, 257, 296, 331, 382, 412, 378, 508, 402, 416, 420, 417]
assert sum(p25) == 4577
with open(O + "morocco_2025_provisional.csv", "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(HEAD)
    for k in range(12):
        w.writerow(
            [
                "Morocco",
                "",
                2025,
                k + 1,
                "",
                "",
                p25[k],
                "killed, PROVISIONAL monthly figures (sum 4577; definitive year total by press 4786); not to be joined to the definitive series",
                "https://web.archive.org/web/20260424162630/https://www.narsa.ma/sites/default/files/2026-02/Note%20statistiques%20provisoires%202025.pdf (page 3)",
                "typed",
            ]
        )
# ---------- winter sums for the notes
print("Morocco winters November to February")
for y in range(2011, 2024):
    if y in ma and y + 1 in ma:
        a = ma[y][10] + ma[y][11]
        b = ma[y + 1][0] + ma[y + 1][1]
        print(y, y + 1, a + b)
print("Namibia April to August")
for y, e in latest.items():
    s_ = ed[e, y][0]
    print(y, sum(s_[3:8]), "of", sum(s_), round(100 * sum(s_[3:8]) / sum(s_), 1))
