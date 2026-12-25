"""Turkey: road deaths by month from the saved sources, with a check of every sum."""

import os
import pathlib
import sys

import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
# working folder with the downloaded originals
SOURCES = os.environ.get("CLOCK_LAWS_SOURCES", "data/raw/sources")

B = pathlib.Path(SOURCES + "/deaths_turkey")
sys.path.insert(0, HERE)
import jstat
from typed_tables import T

LIB = "https://kutuphane.tuik.gov.tr/pdf/%s.pdf"
ITFU = "https://sdmx.oecd.org/public/rest/data/OECD.ITF,DSD_ST@DF_STFAT,1.0/all?dimensionAtObservation=AllDimensions&format=csvfilewithlabels"
DB = "https://databrowser2.tuik.gov.tr/#/tr/tuik/TR,DF_TRAFIK_KAZA_OLUM_YARALANMA_KAZA_OLU_YARALI_V1,1.0"
COL = ["country", "region", "year", "month", "day", "hour", "killed", "definition", "source_url", "how"]
T[1993] = dict(T=[6457, 448, 263, 398, 462, 603, 541, 740, 729, 654, 693, 482, 444])
assert sum(T[1993]["T"][1:]) == 6457
SRC = {
    1978: "0015871",
    1979: "0015871",
    1980: "0015871",
    1981: "0012874",
    1982: "0012904",
    1983: "0012980",
    1984: "0012980",
    1985: "0013054",
    1986: "0013271",
    1987: "0013298",
    1988: "0013314",
    1989: "0013361",
    1990: "0013383",
    1991: "0013443",
    1992: "0013584",
    1993: "0013655",
    1994: "0013704",
    1995: "0013868",
    1996: "0014041",
    1997: "0014139",
}


def d(y):
    return "killed at the scene of the crash; " + (
        "accident form used until 1985" + ("; provisional yearly volume" if y >= 1978 else "")
        if y < 1986
        else "accident form used from 1986"
        if y < 1998
        else "police and gendarmerie, gendarmerie compiled separately from 1998"
    )


rows = []
parts = []
for y in range(1978, 1998):
    v = T[y]
    assert sum(v["T"][1:]) == v["T"][0]
    for m in range(1, 13):
        rows.append(
            [
                "Turkey",
                "",
                y,
                m,
                "",
                "",
                v["T"][m],
                d(y),
                LIB % SRC[y],
                "typed from scan (text layer and page image), months add to the printed total",
            ]
        )
        if "A" in v:
            assert v["A"][m] + v["B"][m] == v["T"][m]
            for r, k in (("inside built-up areas", "A"), ("outside built-up areas", "B")):
                parts.append(
                    [
                        "Turkey",
                        r,
                        y,
                        m,
                        "",
                        "",
                        v[k][m],
                        d(y),
                        LIB % SRC[y],
                        "typed from scan, inside + outside = total in every month",
                    ]
                )
I = pd.read_csv("data/raw/registers/itf_road_deaths_short_term.csv", low_memory=False)
I = I[(I.REF_AREA == "TUR") & (I.FREQ == "M") & (I.MEASURE == "FATALITIES")]
itf = {(int(a[:4]), int(a[5:])): int(v) for a, v in zip(I.TIME_PERIOD, I.OBS_VALUE)}
for y in range(1998, 2015):
    for m in range(1, 13):
        rows.append(
            [
                "Turkey",
                "",
                y,
                m,
                "",
                "",
                itf[(y, m)],
                d(y) + ("; equal month by month to TÜİK yearbook tables" if 2004 <= y <= 2013 else ""),
                ITFU,
                "file",
            ]
        )
Y = pd.read_csv(B / "raw/yearbooks/months.csv")
num = {
    2004: "0016302",
    2005: "0016350",
    2006: "0018234",
    2007: "0018589",
    2008: "0019930",
    2009: "0020690",
    2010: "0020943",
    2011: "0021509",
    2012: "0021861",
}
for _, r in Y.iterrows():
    if r.year in num:
        for m in range(1, 13):
            parts.append(
                [
                    "Turkey",
                    f"{r.part} area",
                    r.year,
                    m,
                    "",
                    "",
                    r[str(m)],
                    "killed at the scene of the crash, area of responsibility of the " + r.part,
                    LIB % num[r.year],
                    "file (text layer), police + gendarmerie = national figure of ITF in every month",
                ]
            )
for y in range(2004, 2013):
    g = Y[Y.year == y]
    assert len(g) == 2 and all(g[str(m)].sum() == itf[(y, m)] for m in range(1, 13))
t, _ = jstat.load(B / "raw/tuik_killed_by_month.json")
t = t[t.TRAFIK_KAZA_GOSTERGE == "Ölü Sayısı"]
AY = [
    "Ocak",
    "Şubat",
    "Mart",
    "Nisan",
    "Mayıs",
    "Haziran",
    "Temmuz",
    "Ağustos",
    "Eylül",
    "Ekim",
    "Kasım",
    "Aralık",
]
q = {(a, int(y), m): int(v) for a, m, y, v in zip(t.KAZA_OLUM_DURUM, t.AY, t.TIME_PERIOD, t.value)}
d30 = []
for y in range(2015, 2026):
    for k in ("Kaza Yerinde", "Kaza Sonrası (30 Gün)", "Toplam"):
        assert sum(q[(k, y, a)] for a in AY) == q[(k, y, "Toplam")]
    for m, a in enumerate(AY, 1):
        assert q[("Kaza Yerinde", y, a)] + q[("Kaza Sonrası (30 Gün)", y, a)] == q[("Toplam", y, a)]
        rows.append(
            [
                "Turkey",
                "",
                y,
                m,
                "",
                "",
                q[("Kaza Yerinde", y, a)],
                'killed at the scene of the crash ("kaza yerinde"), printed apart since deaths within 30 days are also followed (2015)',
                DB,
                "file",
            ]
        )
        d30.append(
            [
                "Turkey",
                "",
                y,
                m,
                "",
                "",
                q[("Toplam", y, a)],
                "killed at the scene or dead within 30 days",
                DB,
                "file",
            ]
        )
        if (y, m) in itf and itf[(y, m)] != q[("Toplam", y, a)]:
            print("30 days: TÜİK", q[("Toplam", y, a)], "ITF", itf[(y, m)], y, m)
for m in range(1, 7):
    rows.append(
        [
            "Turkey",
            "",
            2026,
            m,
            "",
            "",
            itf[(2026, m)],
            "killed at the scene of the crash (level shows it: 973 in six months), PROVISIONAL police figures",
            ITFU,
            "file",
        ]
    )


def out(n, r):
    x = pd.DataFrame(r, columns=COL)
    assert not x.duplicated(["region", "year", "month"]).any()
    x.to_csv(B / n, index=False)
    print(n, len(x), "rows", int(x.killed.sum()), "deaths", x.year.min(), x.year.max())
    return x


a = out("turkey_killed_scene_1978_2026.csv", rows)
out("turkey_killed_scene_parts.csv", parts)
out("turkey_killed_30days_2015_2025.csv", d30)
C = {
    1971: [26783, 1497, 1481, 2114, 1766, 2081, 2393, 2706, 2875, 2542, 2726, 2448, 2154],
    1972: [29891, 2152, 2037, 2162, 2204, 2516, 2486, 2990, 3175, 2939, 2651, 2136, 2443],
    1973: [35254, 2360, 2014, 2146, 2726, 2858, 2986, 3606, 3570, 3453, 3360, 3147, 3028],
    1974: [40674, 2558, 2822, 2855, 3134, 3386, 3416, 3642, 4137, 3671, 3856, 3691, 3506],
    1975: [46643, 3398, 3162, 3508, 3605, 3804, 3978, 4561, 4264, 4258, 4462, 3531, 4112],
    1976: [50475, 3655, 3553, 3940, 3999, 4182, 4116, 4821, 4746, 4310, 4605, 4308, 4240],
    1977: [56467, 4065, 3835, 4389, 4556, 4773, 4963, 5496, 5590, 5260, 4827, 4239, 4474],
    1978: [51853, 4292, 3768, 4574, 4167, 4381, 4314, 4661, 4722, 4401, 4188, 4211, 4174],
    1979: [41356, 3902, 3490, 3562, 3307, 3199, 3366, 3906, 3914, 3554, 3324, 2783, 3049],
    1980: [36071, 3085, 2858, 2681, 2522, 2777, 2798, 3245, 3297, 3245, 3234, 3101, 3228],
    1981: [40538, 3076, 2600, 2873, 3068, 3273, 3385, 3708, 4180, 3830, 3885, 3316, 3344],
    1982: [46298, 3119, 2682, 3260, 3407, 3739, 3593, 4513, 4861, 4500, 4579, 4013, 4032],
    1983: [55252, 3882, 3059, 3567, 3884, 4502, 4430, 5860, 5889, 5452, 5366, 4878, 4483],
    1984: [60823, 4442, 4004, 4322, 4442, 4977, 4550, 6123, 6232, 5663, 5473, 5416, 5179],
    1985: [63468, 4630, 3775, 4302, 4756, 5240, 5285, 5917, 6567, 6387, 5881, 5408, 5320],
}
cs = {
    1971: "0015567",
    1972: "0015567",
    1973: "0015567",
    1974: "0015738",
    1975: "0015738",
    1976: "0015752",
    1977: "0015752",
}
o = []
for y, v in C.items():
    s = sum(v[1:])
    print("crashes", y, "printed", v[0], "sum", s, "" if s == v[0] else "<<<< DIFFERS")
    for m in range(1, 13):
        o.append(
            [
                "Turkey",
                "",
                y,
                m,
                v[m],
                "all recorded road crashes, damage-only ones included; NOT deaths",
                LIB % cs.get(y, SRC.get(y)),
                "typed from scan",
            ]
        )
pd.DataFrame(
    o, columns=["country", "region", "year", "month", "crashes", "definition", "source_url", "how"]
).to_csv(B / "turkey_crashes_1971_1985.csv", index=False)
L = []
for f, c, n in (("tuik_killed_by_daylight.json", "GUN_ISIGI_DURUM", "GUN_ISIGI"),):
    x, _ = jstat.load(B / "raw" / f)
    x = x[x.TRAFIK_KAZA_GOSTERGE == "Ölü Sayısı"]
    e = {"Gündüz": "daylight", "Gece": "night", "Alacakaranlık": "twilight"}
    w = {
        "Kaza Yerinde": "killed at the scene of the crash",
        "Toplam": "killed at the scene or dead within 30 days",
    }
    for _, r in x.iterrows():
        if r[c] in e and r.KAZA_OLUM_DURUM in w:
            L.append(
                [
                    "Turkey",
                    "",
                    int(r.TIME_PERIOD),
                    e[r[c]],
                    int(r.value),
                    w[r.KAZA_OLUM_DURUM],
                    "https://databrowser2.tuik.gov.tr/#/tr/tuik/TR,DF_TRAFIK_KAZA_GUN_ISIGI_OLU_YARALI_V1,1.0",
                    "file",
                ]
            )
pd.DataFrame(
    L, columns=["country", "region", "year", "light", "killed", "definition", "source_url", "how"]
).to_csv(B / "turkey_killed_by_light_yearly_2015_2025.csv", index=False)
print("light", len(L))
J = pd.read_csv(B / "raw/jo_monthly.csv")
tt = pd.to_datetime(J.Date, format="%b-%y")
J["y"], J["m"] = tt.dt.year, tt.dt.month
G = pd.read_csv(B / "raw/jo_gov.csv").groupby("Year").Fatalities.sum()
A = pd.read_csv(B / "raw/jo_annual.csv").set_index("Year").Fatality
S = J.groupby("y").Fatalities.sum()
print(pd.DataFrame({"months": S, "governorates": G, "annual file": A.reindex(S.index)}).T.to_string())
ZEN = "https://zenodo.org/api/records/19743852/files/Monthly_Traffic_Data.csv/content"
j = []
bad = []
for _, r in J.iterrows():
    w = [
        "Jordan",
        "",
        r.y,
        r.m,
        "",
        "",
        int(r.Fatalities),
        "killed in road crashes as reported by the Public Security Directorate (rule on the time of death not stated in the file)",
        ZEN,
        "file (digitised from the yearly police reports by G. Sammour, CC BY 4.0)",
    ]
    if r.y == 2024:
        w[7] += "; NOT USABLE: months add to 592, the report gives 543"
        bad.append(w)
    else:
        j.append(w)
out("jordan_killed_1997_2023.csv", j)
out("jordan_killed_2024_NOT_USABLE.csv", bad)
