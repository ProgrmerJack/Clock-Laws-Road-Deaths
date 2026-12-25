"""One table for all countries: data/derived/fatal_crashes.parquet, one row a fatal crash.

Mexico and Brazil: road deaths at the scene (street or another place outside home and hospital); deaths of the
same municipality, day and minute are counted as one crash. Mexico before 2004: all road deaths, the place is
not on record. season, time: groups of the free terms in the model (area and week of the year; area and year;
for changes that last all year, area and month, with the month of the study in Russia). mixed: weeks in which
the clock was switched (not used). Great Britain, and continental Europe with Israel, where no law changed the
clock in the years on record: the switch falls on another date every year, so that the same day of the year
has the clock ahead in some years and not in others. There, for every country, the terms are the day of the
year, the half-year, and the days of the week (in periods of six years, because the switch is always on a
Sunday); only the day of the switch itself is left out."""

import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from paths import DERIVED, RESULTS
import clocks
import light
from crashes import CONTINENT, COUNTRIES, EQUAL_DAYS

# areas of Brazil with one clock all year, some of which changed it for good; they share the terms for years
NORTH_BRAZIL = ["Rio_Branco", "Eirunepe", "Porto_Velho", "Manaus", "Boa_Vista", "Santarem", "Belem"]


def united_states():
    U = pd.read_parquet(DERIVED / "united_states.parquet")
    U = U[U.tz.str.contains("/", na=False) & (U.state != 2) & U.d.notna()]  # without Alaska
    U["area"] = U.tz.str.split("/").str[1:].str.join("/")
    return clocks.on_lower_clock(U, "United States", {z: clocks.january_offset(z) for z in U.tz.unique()})


def certificates(name, country, lower, keep):
    X = pd.read_parquet(DERIVED / f"{name}.parquet")
    X = X[keep(X)]
    X["area"] = X.tz.str.split("/").str[-1]
    X["foot"] = (X.cause.str[:2] == "V0").astype(int)
    g = X.groupby(["mun", "d", "m"])
    X["dead"], X["foot"] = g.m.transform("size"), g.foot.transform("max")
    return clocks.on_lower_clock(X.drop_duplicates(["mun", "d", "m"]), country, lower)


def crashes(name, country, first, last):
    X = pd.read_parquet(DERIVED / f"{name}.parquet")
    X = X[X.d.notna() & (X.d >= first) & (X.d < last) & (X.dead > 0) & X.area.notna()]
    return clocks.on_lower_clock(
        X,
        country,
        {
            z: float(
                clocks.offsets(
                    z, *((first, last) if country in ("Russia", "Kazakhstan") else (X.d.min(), X.d.max()))
                ).min()
            )
            for z in X.tz.unique()
        },
    )  # in the years on record


def add_groups(X):
    year, month = X.d.dt.year, X.d.dt.month
    south = X.country.isin(["Brazil", "Uruguay"]) & (month < 4) | (X.country == "Australia") & (month < 7)
    X["year"], X["month"], X["week"] = year - south, month, ((X.d.dt.dayofyear - 1) // 7).clip(upper=51)
    X["window"] = light.window(X.after_sunset, X.after_sunrise)
    X["mixed"] = X.groupby(["country", "area", "year", "week"]).ahead.transform("nunique") > 1
    y = X.year.astype(str)
    for_good = X.country.isin(["Russia", "Kazakhstan"])
    shared = X.area.where(~((X.country == "Brazil") & X.area.isin(NORTH_BRAZIL)), "north")
    X["season"] = np.where(for_good, X.area + "_m" + X.month.astype(str), X.area + "_w" + X.week.astype(str))
    X["time"] = np.where(
        X.country == "Russia",
        y + "_" + X.month.astype(str),
        np.where(X.country == "Kazakhstan", "all", shared + "_" + y),
    )
    X["cluster"] = np.where(X.country == "Uruguay", y + "_" + X.month.astype(str), X.area + y)
    X["weekdays"] = ""
    same_law = X.country.isin(EQUAL_DAYS)
    return pd.concat(
        [X[~same_law], *(equal_days(X[X.country == c].copy()) for c in EQUAL_DAYS if (X.country == c).any())]
    )


def equal_days(X):
    """Countries (areas) without a change of the law: terms for the comparison of equal days of the year"""
    d, half, name = X.d.dt, np.where(X.d.dt.month <= 6, "spring", "autumn"), X.area.astype(str)
    X["season"] = name + "_" + (d.dayofyear - (d.is_leap_year & (d.month > 2)).astype(int)).astype(str)
    X["time"] = X["cluster"] = name + "_" + d.year.astype(str) + half
    X["weekdays"] = (
        name
        + "_"
        + half
        + d.dayofweek.astype(str)
        + "_"
        + ((d.year - d.year.groupby(X.area).transform("min")) // 6).astype(str)
    )
    X["mixed"] = False
    for zone in X.tz.unique():
        clock = clocks.offsets(zone, X.d.min(), X.d.max())
        X["mixed"] |= (X.tz == zone) & X.d.isin(clock.index[clock.diff().abs() > 0])
    return X


def all_crashes_by_day(country):
    """All crashes with a casualty of a country without a change of the law, counted by day, hour window,
    severity, people on foot and share of lit streets of the place (districts with slow and fast roads apart,
    departments with towns and open country apart; share among the crashes in hours that are dark under either
    clock)"""
    P = []
    for table in EQUAL_DAYS[country]:
        X = pd.read_parquet(
            DERIVED / f"{table}.parquet",
            columns=["area", "d", "m", "tz", "lat", "lon", "severity", "foot", "lit", "place"],
        )
        P.append(
            _by_day(X[(X.m > 0) & (X.m < 1440) & (X.d < "2026-01-01")]).assign(
                country=country, area=X.area.iloc[0]
            )
        )
    T = equal_days(pd.concat(P, ignore_index=True))
    T.to_parquet(DERIVED / f"{'great_britain' if country == 'Great Britain' else 'continent'}_days.parquet")
    print(f"{country}: {int(T.n.sum()):,} crashes with a casualty in {len(T):,} rows")


def _by_day(X):
    zone = X.tz.iloc[0]
    lower = float(clocks.offsets(zone, X.d.min(), X.d.max()).min())
    rises, sets = light.sun(X.lat.values, X.lon.values, lower, X.d.dt.dayofyear.values)
    e, r = X.m.values - sets, X.m.values - rises
    X["window"], X["part"] = light.window(e, r), light.whole_day(e, r)
    dark = (X.window == "unchanged") & ((e >= 90) | (r < -30)) & X.lit.notna()
    share = X.lit[dark].groupby(X.place[dark], observed=True).agg(["mean", "size"])
    X["share_lit"] = X.place.map(share["mean"][share["size"] >= 30]).astype(float)
    X["lit_class"] = np.select(
        [X.share_lit < 0.25, X.share_lit < 0.5, X.share_lit < 0.75, X.share_lit >= 0.75],
        ["below 25%", "25 to 50%", "50 to 75%", "above 75%"],
        "",
    )
    g = X.groupby(["d", "window", "part", "severity", "foot", "lit_class"], observed=True)
    T = pd.DataFrame(dict(n=g.size(), share_lit=g.share_lit.mean())).reset_index()
    clock = clocks.offsets(zone, T.d.min(), T.d.max())
    return T.assign(ahead=(T.d.map(clock).values - lower) / 60, tz=zone, year=T.d.dt.year, month=T.d.dt.month)


if __name__ == "__main__":
    mexico = lambda X: (
        (X.d >= "1998-01-02")
        & (X.d < "2026-01-01")
        & ((X.d < "2004-01-01") | X.scene)
        & ~((X.tz == "America/Bahia_Banderas") & (X.d < "2010-04-04"))
    )
    brazil = lambda X: X.scene & (X.tz != "America/Noronha")
    X = pd.concat(
        [
            united_states(),
            certificates("mexico", "Mexico", clocks.LOWER_MEXICO, mexico),
            certificates("brazil", "Brazil", clocks.LOWER_BRAZIL, brazil),
            crashes("uruguay", "Uruguay", "2013-01-01", "2020-01-01"),
            crashes("australia", "Australia", "1989-01-01", "2015-01-01"),
            crashes("russia", "Russia", "2015-01-01", "2026-02-01"),
            crashes("kazakhstan", "Kazakhstan", "2013-01-01", "2026-12-20"),
            *(
                crashes(table, country, "1970-01-01", "2026-01-01")
                for country, tables in EQUAL_DAYS.items()
                for table in tables
            ),
        ],
        ignore_index=True,
    )
    X = add_groups(X)[
        [
            "country",
            "area",
            "tz",
            "d",
            "m",
            "after_sunset",
            "after_sunrise",
            "sunset",
            "sunrise",
            "ahead",
            "dead",
            "foot",
            "window",
            "year",
            "month",
            "week",
            "mixed",
            "season",
            "time",
            "cluster",
            "weekdays",
        ]
    ]
    X.to_parquet(DERIVED / "fatal_crashes.parquet")
    T = (
        X.groupby("country")
        .agg(
            crashes=("m", "size"),
            killed=("dead", "sum"),
            first=("d", "min"),
            last=("d", "max"),
            areas=("area", "nunique"),
        )
        .loc[COUNTRIES]
    )
    T["killed"] = T.killed.astype(int)
    T.to_csv(RESULTS / "table1_fatal_crashes.csv")
    for country in EQUAL_DAYS:
        all_crashes_by_day(country)
    C = (
        X[X.country == CONTINENT]
        .groupby("area")
        .agg(crashes=("m", "size"), killed=("dead", "sum"), first=("d", "min"), last=("d", "max"))
    )
    C.astype({"killed": int}).to_csv(RESULTS / "table1_continent.csv")
    print(C.to_string())
    print(T.to_string(), f"\ntogether: {len(X):,} fatal crashes, {int(X.dead.sum()):,} people killed")
