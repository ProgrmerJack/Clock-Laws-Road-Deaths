"""The end of daylight saving time in Mexico (2022) and Brazil (2019): deaths, year by year.

Mexico: April to October (first Sunday of April to last Sunday of October) against the rest of the year, 2004
to 2025. Brazil: 5 November to 14 February against 1 April to 30 September, 2006 to 2024.

deaths     deaths in the hour that turned dark and in the hour that turned light -> results/end_of_dst.json
choices    the same under other choices -> results/end_of_dst_choices.json (Extended Data Table 4)
balance    extra deaths of the evening hour minus deaths spared in the morning ->
           results/end_of_dst_balance.json
places     Mexico against all places with an unchanged summer clock -> results/mexico_places.json
police     crashes in Mexico's cities, on Brazil's highways, in California 2007 -> results/police.json
since      United States 2007, Mexico and Brazil by years since the law -> results/since_the_law.json
usage: 09_mexico_brazil.py [mode ...] (default: all)"""

import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from paths import DERIVED
import clocks
import light
from crashes import write
from estimate import before_after, say

FIRST = {"Mexico": 2023, "Brazil": 2019}  # first season without DST
ENDED_MX = ["Mexico_City", "Monterrey", "Merida", "Mazatlan", "Bahia_Banderas"]
SAME_MX = ["Hermosillo", "Cancun", "Tijuana", "Matamoros", "Ciudad_Juarez"]
STATES_DST = [31, 32, 33, 35, 41, 42, 43, 50, 51, 52, 53]
STATES_ONE = [11, 14, 15, 16, 21, 22, 23, 24, 25, 26, 27, 28]
OFFSET_MX = dict(
    Mexico_City=-360,
    Monterrey=-360,
    Merida=-360,
    Mazatlan=-420,
    Bahia_Banderas=-360,
    Hermosillo=-420,
    Cancun=-300,
    Tijuana=-480,
    Matamoros=-360,
    Ciudad_Juarez=-420,
    Chihuahua=-420,
)  # standard time of the summers compared


def season_mexico(d):
    y = d.dt.year
    lo, hi = (
        y.map({v: clocks.nth_sunday(v, m, k) for v in sorted(y.unique())}) for m, k in ((4, 0), (10, -1))
    )
    return np.where((d > lo) & (d < hi), 1, np.where((d < lo) | (d > hi), 0, -1))


def season_brazil(d):
    """season and year (the season belongs to the year in which it began)"""
    k = d.dt.month * 100 + d.dt.day
    s = np.where((k >= 1105) | (k <= 214), 1, np.where((k >= 401) & (k <= 930), 0, -1))
    s = np.where(k.isin([1224, 1225, 1231, 101]), -1, s)
    return s, np.where(d.dt.month >= 4, d.dt.year, d.dt.year - 1)


def sun_times(X):
    rise, sets = light.sun(X.lat.values, X.lon.values, X.offset.values.astype(float), X.d.dt.dayofyear.values)
    return X.assign(after_sunset=X.m - sets, after_sunrise=X.m - rise)


def windows(X):
    """the two hours, the unchanged hours, and two hours away from the change for comparison"""
    e = X.after_sunset
    w = light.window(e, X.after_sunrise)
    w = np.where((e >= -180) & (e < -120), "2 to 3 h before sunset", w)
    return np.where((e >= 180) & (e < 240), "3 to 4 h after sunset", w)


def mexico():
    X = pd.read_parquet(DERIVED / "mexico.parquet")
    X = X[(X.d >= "2004-01-01") & (X.d < "2026-01-01") & (X.m > 0)]
    X["zone"] = X.tz.str.split("/").str[-1]
    X = X[X.zone.isin(ENDED_MX + SAME_MX) & ~((X.zone == "Cancun") & (X.d < "2015-04-01"))]
    X["offset"] = X.zone.map(OFFSET_MX).astype(float)
    X.loc[(X.zone == "Bahia_Banderas") & (X.d < "2010-04-04"), "offset"] = -420.0
    X["ended"], X["dst_season"], X["year"] = X.zone.isin(ENDED_MX), season_mexico(X.d), X.d.dt.year
    return sun_times(X[X.dst_season >= 0])


def brazil():
    X = pd.read_parquet(DERIVED / "brazil.parquet")
    X = X[
        X.state.isin(STATES_DST + STATES_ONE)
        & ~X.tz.isin(["America/Santarem", "America/Noronha"])
        & (X.m > 0)
    ]
    X["offset"] = np.where(X.state.isin([50, 51, 11, 14]), -240.0, -180.0)
    X["ended"] = X.state.isin(STATES_DST)
    X["dst_season"], X["year"] = season_brazil(X.d)
    return sun_times(X[X.dst_season >= 0])


def count(X):
    return X[X.window != ""].groupby(["year", "dst_season", "window"]).size().rename("n").reset_index()


def deaths():
    out = {}
    for country, X in (("Mexico", mexico()), ("Brazil", brazil())):
        X["window"] = windows(X)
        for who, q in (("road", X.m > 0), ("on foot", X.cause.str[:2] == "V0")):
            for where, s in (("at the scene", X.scene), ("all places", X.m > 0)):
                for area, a in (("ended", X.ended), ("no change", ~X.ended)):
                    T = count(X[q & s & a])
                    for w in ("evening", "morning", "2 to 3 h before sunset", "3 to 4 h after sunset"):
                        out[f"{country}, {who}, {where}, {area}, {w}"] = r = before_after(
                            T, w, FIRST[country]
                        )
                        print(
                            f"{country}, {who}, {where}, {area}, {w}: {say(r)}; n {r['n_before']:,} before, {r['n_after']:,} after",
                            flush=True,
                        )
    write("end_of_dst", out)


def choices():
    out = {}
    for country, X in (("Mexico", mexico()), ("Brazil", brazil())):
        X, first = X[X.ended], FIRST[country]
        X["window"] = light.window(X.after_sunset, X.after_sunrise)
        Z = X[X.scene]
        wd, e, r, kind, un = (
            Z.d.dt.weekday,
            Z.after_sunset,
            Z.after_sunrise,
            Z.cause.str[:2],
            Z.window == "unchanged",
        )
        S = {
            "main estimate": Z,
            "one count a crash": Z.drop_duplicates(["mun", "d", "m"]),
            "all places of death": X,
            "without 2020 and 2021": Z[~Z.year.isin([2020, 2021])],
            "only eight years before": Z[Z.year >= first - 8],
            "only the first year after": Z[Z.year <= first],
            "Monday to Thursday": Z[wd < 4],
            "Friday to Sunday": Z[wd >= 4],
            "times not at a full hour": Z[Z.m % 60 != 0],
            "compared with dark hours only": Z[~un | (e >= 90)],
            "compared with light hours only": Z[~un | ((r >= 90) & (e < -30))],
            "25 to 85 minutes after sunset, 25 before to 35 after sunrise": Z.assign(
                window=light.window(e, r, (25, 85), (-25, 35))
            ),
            "municipalities under 100,000": Z[Z.people < 1e5],
            "municipalities above 100,000": Z[Z.people >= 1e5],
            "on foot": Z[kind == "V0"],
            "on a motorcycle": Z[kind == "V2"],
            "others or not stated": Z[~kind.isin(["V0", "V2"])],
        }
        for name, Q in S.items():
            T = count(Q)
            out[f"{country}, {name}"] = {w: before_after(T, w, first) for w in ("evening", "morning")}
            print(
                f"{country}, {name}: evening {say(out[f'{country}, {name}']['evening'])}; morning {say(out[f'{country}, {name}']['morning'])}",
                flush=True,
            )
        L = [before_after(count(Z[Z.state != s]), "evening", first)["log"] for s in sorted(Z.state.unique())]
        out[f"{country}, one state left out, evening"] = [float(min(L)), float(max(L))]
    write("end_of_dst_choices", out)


def balance():
    """a season of the old law; Brazil's window of 102 days is scaled to the 119 days of a season. The season
    of 2024/25 is on record for 57 days"""
    out, rng = {}, np.random.default_rng(0)
    for country, X, seasons, scale in (
        ("Mexico", mexico(), 3.0, 1.0),
        ("Brazil", brazil(), 5 + 57 / 102, 119 / 102),
    ):
        X = X[X.ended]
        X["window"] = light.window(X.after_sunset, X.after_sunrise)
        for where, Z in (("all places", X), ("at the scene", X[X.scene])):
            T = count(Z)
            r = {w: before_after(T, w, FIRST[country]) for w in ("evening", "morning")}
            extra = lambda k, log: k["n_after"] / seasons * scale * (1 - np.exp(-log))
            draws = {w: extra(k, rng.normal(k["log"], k["se"], 20000)) for w, k in r.items()}
            net = sum(draws.values())
            out[f"{country}, {where}"] = {
                w: dict(deaths=float(extra(k, k["log"])), range=np.percentile(draws[w], [2.5, 97.5]).tolist())
                for w, k in r.items()
            } | {
                "both": dict(
                    deaths=float(sum(extra(k, k["log"]) for k in r.values())),
                    range=np.percentile(net, [2.5, 97.5]).tolist(),
                )
            }
            b = out[f"{country}, {where}"]
            print(
                f"{country}, {where}: evening {b['evening']['deaths']:+.0f}, morning {b['morning']['deaths']:+.0f}, both {b['both']['deaths']:+.0f} ({b['both']['range'][0]:.0f} to {b['both']['range'][1]:.0f}) deaths a season"
            )
    write("end_of_dst_balance", out)


def places():
    """Summers only, without the rest of the year: main area against Sonora, Quintana Roo, border cities and
    Chihuahua"""
    X = pd.read_parquet(DERIVED / "mexico.parquet")
    X = X[(X.d >= "2004-01-01") & (X.d < "2026-01-01")]
    X["zone"] = X.tz.str.split("/").str[-1]
    X = X[X.zone.isin([*ENDED_MX, *SAME_MX, "Chihuahua"]) & ~((X.zone == "Cancun") & (X.d < "2015-04-01"))]
    X["offset"] = X.zone.map(OFFSET_MX).astype(float)
    X.loc[(X.zone == "Bahia_Banderas") & (X.d < "2010-04-04"), "offset"] = -420.0
    X = sun_times(X[(season_mexico(X.d) == 1) & X.scene])
    X["window"], X["year"], X["ended"] = (
        light.window(X.after_sunset, X.after_sunrise),
        X.d.dt.year,
        X.zone.isin(ENDED_MX),
    )

    def change(Q):
        T = Q[Q.window != ""].groupby(["year", "window"]).size().unstack(fill_value=0)
        v, w = np.log(T.evening / T.unchanged), 1 / (1 / T.evening.clip(lower=1) + 1 / T.unchanged)
        after = v.index >= 2023
        mean = lambda q: (w[q] * v[q]).sum() / w[q].sum()
        scatter = np.sqrt((w * (v - np.where(after, mean(after), mean(~after))) ** 2).sum() / (len(v) - 2))
        return dict(
            log=float(mean(after) - mean(~after)),
            se=float(np.sqrt(1 / w[after].sum() + 1 / w[~after].sum()) * max(scatter, 1)),
            n_after=int(T.evening[after].sum()),
        )

    a, b = change(X[X.ended]), change(X[~X.ended])
    out = dict(
        main=a, unchanged=b, difference=dict(log=a["log"] - b["log"], se=float(np.hypot(a["se"], b["se"])))
    )
    for k, r in out.items():
        print(f"Mexico, summers, evening hour, {k}: {say(r)}")
    write("mexico_places", out)


def police():
    out = {}

    def report(name, T, first):
        for w in ("evening", "morning"):
            out[f"{name}, {w}"] = r = before_after(T, w, first)
            print(f"{name}, {w}: {say(r)}; n {r['n_before']:,} before, {r['n_after']:,} after", flush=True)

    # Brazil's federal highways: position = mean place of the road deaths at the scene in the state
    D = pd.read_parquet(DERIVED / "brazil.parquet")
    middle = D[D.scene].groupby("state")[["lat", "lon"]].mean()
    X = pd.read_parquet(DERIVED / "brazil_highways.parquet")
    X = X[X.m.notna() & X.d.notna() & X.state.notna()].join(middle, on="state")
    X["offset"] = np.where(X.state.isin([50, 51, 11, 14, 13]), -240.0, -180.0)
    X["dst_season"], X["year"] = season_brazil(X.d)
    X = sun_times(X[(X.dst_season >= 0) & (X.year >= 2007)])
    X["window"] = light.window(X.after_sunset, X.after_sunrise)
    for area, states in (("states with DST until 2019", STATES_DST), ("states without DST", STATES_ONE)):
        for name, q in (
            ("somebody killed", X.dead > 0),
            ("killed or badly injured", (X.dead > 0) | (X.bad > 0)),
            ("any casualty", (X.dead > 0) | (X.bad > 0) | (X.light > 0)),
        ):
            report(f"Brazil's highways, {area}, {name}", count(X[q & X.state.isin(states)]), 2019)
    # Mexico's cities
    X = pd.read_parquet(DERIVED / "mexico_cities.parquet")
    X = X[((X.dead > 0) | (X.hurt > 0)) & (X.d >= "2004-01-01")]
    X["zone"] = X.tz.str.split("/").str[-1]
    X = X[X.zone.isin(ENDED_MX + SAME_MX) & ~((X.zone == "Cancun") & (X.d < "2015-04-01"))]
    X["offset"] = X.zone.map(OFFSET_MX).astype(float)
    X.loc[(X.zone == "Bahia_Banderas") & (X.d < "2010-04-04"), "offset"] = -420.0
    X["dst_season"], X["year"] = season_mexico(X.d), X.d.dt.year
    X = sun_times(X[X.dst_season >= 0])
    X["window"] = windows(X)
    for area, q0 in (
        ("DST until 2022", X.zone.isin(ENDED_MX)),
        ("places without a change", ~X.zone.isin(ENDED_MX)),
    ):
        for name, q in (
            ("somebody killed", X.dead > 0),
            ("hurt, nobody killed", X.dead == 0),
            ("any casualty", X.m > 0),
        ):
            report(f"Mexico's cities, {area}, {name}", count(X[q0 & q]), 2023)
    # California: days that got DST in 2007 against January, February and 10 November to 20 December
    X = pd.read_parquet(DERIVED / "california.parquet")
    C = X[X.lat.between(32.4, 42.1) & X.lon.between(-124.6, -114)].groupby("county")[["lat", "lon"]].mean()
    X = (
        X[X.m.notna() & (X.m > 0) & (X.d < "2020-01-01") & ((X.dead > 0) | (X.hurt > 0))]
        .drop(columns=["lat", "lon"])
        .join(C, on="county")
    )
    X["offset"], X["year"] = -480.0, X.d.dt.year
    k = X.d.dt.month * 100 + X.d.dt.day
    S = {
        n: X.year.map({v: clocks.nth_sunday(v, *a) for v in range(2001, 2021)})
        for n, a in dict(m=(3, 1), a=(4, 0), o=(10, -1), n=(11, 0)).items()
    }
    changed = ((X.d > S["m"]) & (X.d < S["a"])) | ((X.d > S["o"]) & (X.d < S["n"]))
    X["dst_season"] = np.where(changed, 1, np.where(k.between(102, 228) | k.between(1110, 1220), 0, -1))
    X = sun_times(X[X.dst_season >= 0])
    X["window"] = light.window(X.after_sunset, X.after_sunrise)
    for name, q in (("somebody killed", X.dead > 0), ("an injury", X.hurt > 0)):
        report(f"California 2007, {name}", count(X[q]), 2007)
    write("police", out)


def since():
    """by years since the law; in the United States the days that got DST in 2007 against January, February
    and 10 November to 20 December"""
    out = {}
    U = pd.read_parquet(DERIVED / "fatal_crashes.parquet", filters=[("country", "==", "United States")])
    U = U[
        U.d.dt.year.between(1987, 2024)
        & ~U.area.str.startswith("Indiana")
        & ~U.area.isin(["Phoenix", "Honolulu"])
    ]
    U["year"] = U.d.dt.year
    k = U.d.dt.month * 100 + U.d.dt.day
    S = {
        n: U.year.map({v: clocks.nth_sunday(v, *a) for v in range(1987, 2025)})
        for n, a in dict(m=(3, 1), a=(4, 0), o=(10, -1), n=(11, 0)).items()
    }
    changed = ((U.d > S["m"]) & (U.d < S["a"])) | ((U.d > S["o"]) & (U.d < S["n"]))
    U["dst_season"] = np.where(changed, 1, np.where(k.between(102, 228) | k.between(1110, 1220), 0, -1))
    U = U[U.dst_season >= 0]
    jobs = [("United States 2007", count(U), 2007, [(2007, 2010), (2011, 2014), (2015, 2018), (2019, 2024)])]
    for country, X, spans in (
        ("Mexico 2022", mexico(), [(2023, 2023), (2024, 2025)]),
        ("Brazil 2019", brazil(), [(2019, 2021), (2022, 2024)]),
    ):
        X = X[X.ended & X.scene]
        X["window"] = light.window(X.after_sunset, X.after_sunrise)
        jobs.append((country, count(X), FIRST[country.split()[0]], spans))
    for name, T, first, spans in jobs:
        for a, b in spans:
            for w in ("evening", "morning"):
                out[f"{name}, {a} to {b}, {w}"] = r = before_after(
                    T[(T.year < first) | T.year.between(a, b)], w, first
                )
                print(f"{name}, {a} to {b}, {w}: {say(r)}", flush=True)
    write("since_the_law", out)


if __name__ == "__main__":
    for mode in sys.argv[1:] or ["deaths", "choices", "balance", "places", "police", "since"]:
        globals()[mode]()
