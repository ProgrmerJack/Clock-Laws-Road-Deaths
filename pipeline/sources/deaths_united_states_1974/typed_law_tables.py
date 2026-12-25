"""Two small tables typed from the sources: month of the 55 mph limit by state, and the clock by state or part
of a state from January 1974 to April 1975"""

import os

import pandas as pd

# working folder with the downloaded originals
SOURCES = os.environ.get("CLOCK_LAWS_SOURCES", "data/raw/sources")

B = SOURCES + "/deaths_united_states_1974/"
sp = {
    "1973-11": "Connecticut|Delaware|Hawaii|Massachusetts|New Jersey|New York|Oregon|Rhode Island|Vermont|Washington",
    "1973-12": "Alaska|Florida|Maryland|New Hampshire|North Carolina|North Dakota|Pennsylvania|Virginia|West Virginia",
    "1974-01": "Arizona|Arkansas|California|Idaho|Maine|Nevada|Texas|Utah|Wisconsin",
    "1974-02": "Colorado|Georgia|Kentucky|Louisiana|South Carolina",
    "1974-03": "Alabama|Illinois|Indiana|Iowa|Kansas|Michigan|Minnesota|Mississippi|Missouri|Montana|Nebraska|New Mexico|Ohio|Oklahoma|South Dakota|Tennessee|Wyoming",
}
R = [
    dict(
        country="United States",
        region=s,
        month_55mph_effective=m,
        source_url="https://rosap.ntl.bts.gov/view/dot/16505 (DOT-HS-805 684, table 1, printed page 12; copy read at web.archive.org/web/20250211184235/)",
        how="typed",
    )
    for m, q in sp.items()
    for s in q.split("|")
]
S = sorted(set(pd.read_csv(B + "usa_road_deaths_state_month_1968_1978.csv", usecols=["region"]).region))
assert len(R) == 50 and {r["region"] for r in R} == set(S) - {"District of Columbia"}
pd.DataFrame(R).sort_values("region").to_csv(B + "speed_limit_55mph_by_state.csv", index=False)
FR = "https://www.govinfo.gov/content/pkg/FR-1974-01-10/pdf/FR-1974-01-10.pdf (39 FR 1524-1526)"
SR = "https://www.fordlibrarymuseum.gov/library/document/0055/1668702.pdf (Senate Report 93-1162, September 1974)"
ES = "https://rosap.ntl.bts.gov/view/dot/92250 (DOT final report, July 1975, section 1.4.4)"
rule = "ahead 1974-01-06 to 1974-10-27; not ahead 1974-10-27 to 1975-02-23; ahead 1975-02-23 to 1975-10-26"
C = [
    ("all states and parts not named below", "yes", rule, SR + "; " + ES),
    (
        "Arizona",
        "no",
        "standard time throughout (exempted by the Secretary of Transportation, 4 January 1974)",
        FR,
    ),
    ("Hawaii", "no", "standard time throughout (own law, in force on 27 October 1973)", SR + "; " + ES),
    (
        "Indiana, eastern zone (80 counties)",
        "no",
        "standard time throughout (own law, in force on 27 October 1973)",
        SR,
    ),
    ("Indiana, central zone (6 counties in the north-west, 6 in the south-west)", "yes", rule, SR),
    (
        "Kentucky, eastern zone but the 12 counties below",
        "clock unchanged",
        "moved to the central zone for the time of the emergency act: central time put ahead is the same clock as eastern standard time, so nothing moved on 6 January 1974; back to the eastern zone on 27 October 1974",
        FR + "; " + ES,
    ),
    (
        "Kentucky, 12 north-eastern counties (Boone Kenton Campbell Grant Pendleton Bracken Mason Lewis Greenup Carter Boyd Lawrence)",
        "yes",
        rule,
        FR,
    ),
    ("Kentucky, west (central zone before 1974)", "yes", rule, FR),
    (
        "Idaho, mountain zone (south)",
        "from 3 February",
        "standard time to 1974-02-03, then ahead to 1974-10-27; exempt by state law from October 1974, repealed before 1975-02-23",
        FR + "; " + SR + "; " + ES,
    ),
    (
        "Oregon, Malheur County (north)",
        "from 3 or 24 February",
        "standard time at first; exemption to end on 1974-02-24 at the latest; the time zone database gives 1974-02-03",
        FR + "; https://github.com/eggert/tz/blob/main/northamerica",
    ),
    (
        "Michigan, eastern zone",
        "yes",
        "ahead 1974-01-06 to 1974-10-27; exempt by state law to 1975-04-27, so NOT ahead in February to April 1975",
        SR + "; " + ES,
    ),
]
pd.DataFrame(C, columns=["region", "clock_ahead_january_to_april_1974", "clock", "source_url"]).assign(
    country="United States", how="typed"
).to_csv(B + "clock_by_state_1974_1975.csv", index=False)
W = """1973-10-21 1006|1973-10-28 969|1973-12-30 571|1974-01-06 484|1974-10-20 818|1974-10-27 808|1974-12-29 692|1975-01-05 575|1975-02-16 596|1975-02-23 633""".split(
    "|"
)
W7 = """1973-11-18 5088|1974-01-06 3800|1974-02-24 4192|1974-11-17 5413|1975-01-05 4046|1975-02-23 4191""".split(
    "|"
)
D = (
    pd.read_csv(B + "usa_road_deaths_state_day_1972_1978.csv", usecols=["year", "month", "day", "killed"])
    .groupby(["year", "month", "day"])
    .killed.sum()
)
D.index = pd.to_datetime(["-".join(map(str, i)) for i in D.index])
for q, k in ((W, 7), (W7, 49)):
    for r in q:
        a, n = r.split()
        a = pd.Timestamp(a)
        c = D[a : a + pd.Timedelta(k - 1, "D")].sum()
        print(
            k // 7,
            "weeks from",
            a.date(),
            "study",
            n,
            "certificates",
            c,
            "study/certificates",
            round(int(n) / c, 3),
        )
M = (
    pd.read_csv(B + "usa_road_deaths_state_month_1968_1978.csv")
    .groupby(["year", "month"])
    .killed.sum()
    .unstack()
)
V = pd.read_csv(B + "vehicle_miles_us_month_1970_1979.csv").pivot(
    index="year", columns="month", values="vehicle_miles_million"
)
for a, b in ((1, 4), (5, 10), (11, 12)):
    print(
        "months",
        a,
        "to",
        b,
        "deaths",
        M.loc[1970:, a:b].sum(axis=1).to_dict(),
        "per billion miles",
        (M.loc[1970:, a:b].sum(axis=1) / V.loc[1970:1978, a:b].sum(axis=1) * 1000).round(2).to_dict(),
    )
print("1973 over 1972 by month", (M.loc[1973] / M.loc[1972] - 1).mul(100).round(1).to_dict())
print("1974 over 1973", (M.loc[1974] / M.loc[1973] - 1).mul(100).round(1).to_dict())
