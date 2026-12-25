"""The hour after sunset and the hour after sunrise: how many fatal crashes when the law changes their light?

countries  every country and all together -> results/countries.json (Fig. 2a,b)
events     every change of a law by itself -> results/events.json (Extended Data Table 2)
years      the six largest changes year by year, without a model -> results/years.json (Extended Data Fig.
           2a-f)
profile    in steps of 20 minutes from sunset and sunrise -> results/profile.json (Fig. 2c,d, Extended Data
           Fig. 1)
checks     other reference hours, days and areas; time since the change -> results/checks.json (Extended Data
           Fig. 2g,h)
made_up    200 changes on paper in Russian regions whose clock stood still -> results/made_up.json
morocco    yearly tables of Morocco by hour of the clock, before and after the law of 2018: a description ->
           results/morocco_hours.json (Supplementary Note 8)
usage: 03_two_hours.py [mode ...] (default: all)"""

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import t as student

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from paths import RAW, RESULTS, TYPED
import clocks
from crashes import (
    COUNTRIES,
    HOURS,
    KAZAKHSTAN_WEST,
    RUSSIA_2016,
    RUSSIA_MOVED,
    by_country,
    enough,
    load,
    run,
    write,
)
from estimate import odds_model, percent, say, together
from light import part_of_day, sun, unchanged, window


def countries():
    X, out = load(), {}
    for w in HOURS:
        r = by_country(X, {w: (w, None)})[w]
        K = X[X.country == "Kazakhstan"]
        r["Kazakhstan against its unchanged regions"] = odds_model(K.assign(time=K.year.astype(str)), w)
        for c in COUNTRIES:
            r[f"without {c}"] = together([r[k] for k in COUNTRIES if k != c])
        print(
            f"   Kazakhstan against its unchanged regions {say(r['Kazakhstan against its unchanged regions'])}; without the United States {say(r['without United States'])}"
        )
        out[w] = r
    write("countries", out)


INDIANA = [
    "Indiana/" + k
    for k in ("Indianapolis", "Marengo", "Vevay", "Knox", "Petersburg", "Tell_City", "Vincennes", "Winamac")
]
CHIHUAHUA = ["Chihuahua", "Ciudad_Juarez", "Ojinaga"]
MEXICO_MAIN = ["Mexico_City", "Monterrey", "Merida", "Mazatlan", "Bahia_Banderas"]
BRAZIL_DST = ["Sao_Paulo", "Campo_Grande", "Cuiaba"]
BRAZIL_NORTH = ["Rio_Branco", "Eirunepe", "Porto_Velho", "Manaus", "Boa_Vista", "Santarem", "Belem"]
only, without = (lambda *a: ("only", list(a))), (lambda *a: ("without", list(a)))
# country, change, areas, years, areas that moved (where neighbours without a change are the comparison)
EVENTS = [
    ("United States", "1975: DST from 23 February, one year", without(*INDIANA), (1975, 1986), None),
    ("United States", "1987: from the first Sunday of April", without(*INDIANA), (1976, 2006), None),
    ("United States", "2006: DST in Indiana", only(*INDIANA), (1976, 2024), None),
    ("United States", "2007: from March to November", without(*INDIANA), (1987, 2024), None),
    ("Mexico", "1998: Chihuahua one hour back", only(*CHIHUAHUA), (1998, 2009), None),
    ("Mexico", "1999: Sonora without DST", only("Hermosillo"), (1998, 2009), None),
    ("Mexico", "1998: Quintana Roo one hour back", only("Cancun"), (1998, 2009), None),
    ("Mexico", "2001: shorter DST, one year", without("Hermosillo", "Tijuana", "Cancun"), (1999, 2009), None),
    (
        "Mexico",
        "2010: longer DST at the border",
        only("Tijuana", "Matamoros", "Ciudad_Juarez", "Ojinaga"),
        (2004, 2021),
        None,
    ),
    ("Mexico", "2015: Quintana Roo one hour ahead for good", only("Cancun"), (2004, 2025), None),
    ("Mexico", "2022: end of DST", only(*MEXICO_MAIN), (2004, 2025), None),
    ("Mexico", "2022: Chihuahua one hour ahead for good", only("Chihuahua"), (2004, 2025), None),
    (
        "Brazil",
        "2008 to 2013: Acre, western Amazonas ahead",
        only(*BRAZIL_NORTH),
        (2006, 2024),
        ["Rio_Branco", "Eirunepe"],
    ),
    ("Brazil", "2008: western Pará one hour ahead for good", only(*BRAZIL_NORTH), (2006, 2024), ["Santarem"]),
    ("Brazil", "2011/12: Bahia, one season of DST", only("Bahia"), (2006, 2024), None),
    ("Brazil", "2012/13: Tocantins, one season of DST", only("Araguaina"), (2006, 2024), None),
    ("Brazil", "2006, 2018: later start of DST", only(*BRAZIL_DST), (2006, 2018), None),
    ("Brazil", "2019: end of DST", only(*BRAZIL_DST), (2007, 2024), None),
    ("Uruguay", "2015: end of DST", without(), (2012, 2019), None),
    ("Australia", "1989 to 1992: trial in Queensland", only("AU QLD"), (1988, 2014), None),
    ("Australia", "1991/92, 2006 to 2009: trials in Western Australia", only("AU WA"), (1988, 2014), None),
    (
        "Australia",
        "1989 to 2008: longer DST in the south-east",
        only("AU NSW", "AU VIC", "AU SA", "AU TAS", "AU ACT"),
        (1988, 2014),
        None,
    ),
    (
        "Russia",
        "2016: ten regions one hour ahead for good",
        without("volgogradskaia-oblast"),
        (2015, 2026),
        None,
    ),
    ("Russia", "2018 to 2020: Volgograd ahead", without(*RUSSIA_2016), (2015, 2026), None),
    ("Kazakhstan", "2018: Kyzylorda one hour back for good", only("KZ 1943"), (2013, 2026), None),
    (
        "Kazakhstan",
        "2024: most of the country one hour back for good",
        without("KZ 1943"),
        (2013, 2026),
        None,
    ),
]


def in_areas(X, areas):
    how, names = areas
    return X.area.isin(names) if how == "only" else ~X.area.isin(names)


def one_event(X, i):
    country, _, areas, (first, last), movers = EVENTS[i]
    Z = X[(X.country == country) & X.year.between(first, last)]
    Z = Z[in_areas(Z, areas)]
    if movers:  # other areas that moved for good are no comparison
        Z = Z[Z.area.isin(movers) | ~Z.area.isin(["Rio_Branco", "Eirunepe", "Santarem"])]
        Z = Z[(Z.ahead == 0) | Z.area.isin(movers)]
    return {w: odds_model(Z, w) if enough(Z, w, 1) else None for w in HOURS}


def events():
    done = run(load(), {i: (one_event, i) for i in range(len(EVENTS))})
    out = {f"{EVENTS[i][0]}, {EVENTS[i][1]}": done[i] for i in range(len(EVENTS))}
    for k, r in out.items():
        print(k + ": " + "; ".join(f"{w} {say(v) if v else 'too few'}" for w, v in r.items()), flush=True)
    summary = {}
    for w in HOURS:
        L = [r[w] for r in out.values() if r[w] and r[w]["se"] < 1.5]  # as in Extended Data Table 2
        summary[w] = together(L) | dict(
            below=sum(v["log"] < 0 for v in L), above=sum(v["log"] > 0 for v in L)
        )
        print(
            f"{HOURS[w]}: {len(L)} estimates, {summary[w]['below']} below and {summary[w]['above']} above zero; together {say(summary[w])}; Q {summary[w]['Q']:.1f}"
        )
    write("events", dict(events=out, together=summary))


SIX = {  # the largest changes: country, areas, years
    "United States 1987": ("United States", without(*INDIANA), (1976, 2006)),
    "United States 2007": ("United States", without(*INDIANA), (1987, 2024)),
    "Brazil 2019": ("Brazil", only(*BRAZIL_DST), (2007, 2024)),
    "Mexico 2022": ("Mexico", only(*MEXICO_MAIN), (2004, 2025)),
    "Russia 2016": ("Russia", without("volgogradskaia-oblast"), (2015, 2025)),
    "Kazakhstan 2024": ("Kazakhstan", without("KZ 1943", *KAZAKHSTAN_WEST), (2013, 2026)),
}


def years():
    """log of crashes in the hour for each crash in unchanged hours. United States, Brazil, Mexico: weeks
    whose clock differed between years minus the other weeks of the same year; Russia: regions that moved
    minus the others; Kazakhstan: regions that moved. 0 = mean of the years with the clock not ahead. Errors
    by counting."""
    X, out = load(), {}
    for name, (country, areas, (first, last)) in SIX.items():
        Z = X[(X.country == country) & X.year.between(first, last)]
        Z = Z[in_areas(Z, areas)]
        alone = country == "Kazakhstan"
        if country == "Russia":
            Z = Z[Z.d.dt.year != 2016]  # the year of the change
            moved = Z.area.isin(RUSSIA_2016)
        elif alone:
            Z = Z[~((Z.d >= "2024-01-01") & (Z.d < "2024-03-01"))]
            moved = pd.Series(True, Z.index)
        else:
            moved = Z.groupby(["area", "week"]).ahead.transform("nunique") > 1
        for w in HOURS:
            count = lambda q, v: Z[q & (Z.window == v)].groupby("year").size()
            T = pd.DataFrame(
                dict(
                    a=count(moved, w),
                    b=count(moved, "unchanged"),
                    c=count(~moved, w),
                    d=count(~moved, "unchanged"),
                )
            ).fillna(0)
            T["ahead"] = Z[moved].groupby("year").ahead.mean().round()
            T = T[T.a > 0]
            v = np.log(T.a / T.b) - (0 if alone else np.log(T.c / T.d))
            e = np.sqrt(1 / T.a + 1 / T.b + (0 if alone else 1 / T.c + 1 / T.d))
            weight, dark = 1 / e**2, T.ahead == 0
            zero = (weight[dark] * v[dark]).sum() / weight[dark].sum()
            out[f"{name}, {w}"] = [
                dict(year=int(y), ahead=int(k), log=float(p - zero), se=float(q))
                for y, k, p, q in zip(T.index, T.ahead, v, e)
            ]
        L = out[f"{name}, evening"]
        print(
            f"{name}: evening hour, {sum(r['ahead'] for r in L)} years ahead, {sum(r['ahead'] and r['log'] < 0 for r in L)} of them below the years not ahead; {sum(not r['ahead'] for r in L)} not ahead",
            flush=True,
        )
    write("years", out)


def one_step(X, country, column, start):
    Z = X[X.country == country]
    inside = (Z[column] >= start) & (Z[column] < start + 20)
    rest = unchanged(Z.after_sunset, Z.after_sunrise) & ~inside
    Z = Z[inside | rest].assign(step=lambda z: np.where(inside[inside | rest], "step", "rest"))
    if not enough(Z, "step", column="step"):
        return None
    r = odds_model(Z, "step", column="step", reference="rest")
    return r if r["se"] < 1.5 else None


def profile():
    starts, out = range(-120, 181, 20), {}
    done = run(
        load(),
        {
            (k, c, s): (one_step, c, k, s)
            for k in ("after_sunset", "after_sunrise")
            for s in starts
            for c in COUNTRIES
        },
    )
    for k in ("after_sunset", "after_sunrise"):
        T = {c: [dict(start=s) | done[(k, c, s)] for s in starts if done[(k, c, s)]] for c in COUNTRIES}
        T["together"] = [
            dict(start=s) | together([done[(k, c, s)] for c in COUNTRIES if done[(k, c, s)]]) for s in starts
        ]
        out[k] = T
        print(
            k.replace("_", " ")
            + ", minutes: "
            + " ".join(f"{r['start']:+d}:{percent(r['log']):+.0f}" for r in T["together"]),
            flush=True,
        )
    write("profile", out)


def one_check(X, country, win, how):
    """how: name of the choice"""
    Z = X[X.country == country]
    e, r, w = Z.after_sunset, Z.after_sunrise, Z.window
    if how.startswith("reference: "):
        part = part_of_day(e, r, w)
        Z = Z.assign(window=np.where((w == "unchanged") & (part != how[11:]), "", w))
    elif how.startswith("20 to 80"):
        Z = Z.assign(window=window(e, r, (20, 80), (-20, 40)))
    elif how == "without 2020 and 2021":
        Z = Z[~Z.d.dt.year.isin([2020, 2021])]
    elif how == "times not at a full or half hour":
        Z = Z[Z.m % 30 != 0]
    elif how == "only areas whose clock was changed" and country != "Russia":
        Z = Z[Z.groupby("area").ahead.transform("max") > 0]
    elif how == "Monday to Friday":
        Z = Z[Z.d.dt.weekday < 5]
    elif how == "Saturday and Sunday":
        Z = Z[Z.d.dt.weekday >= 5]
    elif how.startswith("Russia"):
        first, last = {
            "Russia, 2016 to 2018": (2016, 2018),
            "Russia, 2019 to 2021": (2019, 2021),
            "Russia, 2022 to January 2026": (2022, 2026),
        }[how]
        Z = Z[~Z.area.isin(RUSSIA_MOVED) | (Z.ahead == 0) | Z.d.dt.year.between(first, last)]
    if not enough(Z, win):
        return None
    est = odds_model(Z, win)
    return est if est["se"] < 1.5 else None


CHOICES = [
    "main estimate",
    "reference: rest of the night",
    "reference: late evening",
    "reference: midday and afternoon",
    "reference: forenoon",
    "20 to 80 minutes after sunset, 20 before to 40 after sunrise",
    "only areas whose clock was changed",
    "without 2020 and 2021",
    "times not at a full or half hour",
    "Monday to Friday",
    "Saturday and Sunday",
]
SINCE = ["Russia, 2016 to 2018", "Russia, 2019 to 2021", "Russia, 2022 to January 2026"]


def checks():
    jobs = {(h, c, w): (one_check, c, w, h) for h in CHOICES for c in COUNTRIES for w in HOURS} | {
        (h, "Russia", w): (one_check, "Russia", w, h) for h in SINCE for w in HOURS
    }
    done, out = run(load(), jobs), {}
    for h in CHOICES + SINCE:
        for w in HOURS:
            r = {c: done[(h, c, w)] for c in COUNTRIES if done.get((h, c, w))}
            out[f"{h}, {w}"] = r | {"together": together(list(r.values()))}
            print(f"{h} | {HOURS[w]}: {say(out[f'{h}, {w}']['together'])}", flush=True)
    write("checks", out)


def draw(X, i, win):
    areas = np.array(sorted(X.area.unique()))
    chosen = np.random.default_rng(i).choice(areas, 10, replace=False)
    return odds_model(X.assign(ahead=(X.area.isin(chosen) & (X.d >= "2016-04-15")).astype(float)), win)["log"]


def made_up():
    X = load(["Russia"])
    X = X[~X.area.isin(RUSSIA_MOVED)]
    out = {}
    for w in HOURS:
        v = np.array(list(run(X, {i: (draw, i, w) for i in range(200)}).values()))
        out[w] = v.tolist()
        print(
            f"{HOURS[w]}: {X.area.nunique()} regions, 200 made-up changes, 95 % between {percent(np.percentile(v, 2.5)):+.0f} and {percent(np.percentile(v, 97.5)):+.0f} %, extremes {percent(v.min()):+.0f} and {percent(v.max()):+.0f} %",
            flush=True,
        )
    write("made_up", out)


BEFORE, AFTER = (
    [2011, 2014, 2015, 2016],
    [2019, 2022, 2023, 2024],
)  # Morocco: the law came at the end of October 2018; 2020 and 2021 left out as everywhere
CLOCK_HOURS = {"17 to 19": (17, 18), "5 to 9": (5, 6, 7, 8), "9 to 10": (9,), "21 to 24": (21, 22, 23)}


def dark_share(year):
    """Share of the minutes of every clock hour in which the sun is down, at the towns of Morocco weighted by
    their people, on the legal clock"""
    T = pd.read_csv(
        RAW / "world/geonames/cities500.zip",
        sep="\t",
        header=None,
        usecols=[4, 5, 8, 14],
        names=["lat", "lon", "country", "people"],
        quoting=3,
        keep_default_na=False,
    )
    T = T[(T.country == "MA") & (T.people > 0)]
    T = T.assign(lat=T.lat.round(1), lon=T.lon.round(1)).groupby(["lat", "lon"]).people.sum().reset_index()
    clock, light = clocks.offsets("Africa/Casablanca", f"{year}-01-01", f"{year}-12-31"), np.zeros(24)
    for d, offset in clock.items():
        rise, set_ = sun(T.lat.values, T.lon.values, offset, d.dayofyear)
        light += [
            np.average(
                np.clip(np.minimum(set_, 60 * h + 60) - np.maximum(rise, 60 * h), 0, 60) / 60,
                weights=T.people,
            )
            for h in range(24)
        ]
    return 1 - light / len(clock)


def morocco():
    """Neither the day nor the month is printed with the hour, so that this describes what changed with the
    law and is no estimate of the effect of light"""
    N, dark = pd.read_csv(TYPED / "morocco_by_hour.csv"), {y: dark_share(y) for y in BEFORE + AFTER}
    D = {k: np.mean([dark[y] for y in v], axis=0) for k, v in (("before", BEFORE), ("after", AFTER))}
    out = {"dark share by hour": {k: v.tolist() for k, v in D.items()}}
    light = {
        w: np.exp(
            (-1 if w == "morning" else 1) * json.load(open(RESULTS / "countries.json"))[w]["together"]["log"]
        )
        for w in HOURS
    }  # light against dark in the other countries
    for what in ("fatal", "crashes"):
        S = N.pivot(index="hour", columns="year", values=what)
        S = S / S.sum()
        for name, hours in CLOCK_HOURS.items():
            v = np.log(S.loc[list(hours)].sum())
            a, b = v[AFTER], v[BEFORE]
            error = (
                np.sqrt((a.var(ddof=1) + b.var(ddof=1)) / 2 * (1 / len(a) + 1 / len(b)))
                * student.ppf(0.975, len(a) + len(b) - 2)
                / 1.96
            )
            r = dict(
                log=float(a.mean() - b.mean()),
                se=float(error),
                share_before=float(np.exp(b.mean())),
                share_after=float(np.exp(a.mean())),
                inside_before=percent(v[BEFORE[2:]].mean() - v[BEFORE[:2]].mean()),
                inside_after=percent(v[AFTER[2:]].mean() - v[AFTER[:2]].mean()),
                dark_before=float(D["before"][list(hours)].mean()),
                dark_after=float(D["after"][list(hours)].mean()),
            )
            ratio = light["evening" if hours[0] >= 12 else "morning"]
            weight = N[N.year.isin(BEFORE) & N.hour.isin(hours)].groupby("hour")[what].sum()
            change = [
                (D["after"][h] + (1 - D["after"][h]) * ratio)
                / (D["before"][h] + (1 - D["before"][h]) * ratio)
                for h in hours
            ]
            r["light_alone"] = 100 * (float(np.average(change, weights=weight.loc[list(hours)])) - 1)
            out[f"{what}, {name}"] = r
            print(
                f"Morocco, {what}, {name} h: share of the day {100 * r['share_before']:.1f} to {100 * r['share_after']:.1f} %, change {say(r)}; inside the periods {r['inside_before']:+.0f} and {r['inside_after']:+.0f} %; "
                f"dark share {100 * r['dark_before']:.0f} to {100 * r['dark_after']:.0f} %; light alone {r['light_alone']:+.0f} %"
            )
    S = N.pivot(index="hour", columns="year", values="fatal")
    S = np.log(S / S.sum()).loc[10:15]  # light under both laws
    out["fatal, single clock hours from 10 to 16 h, change in %"] = [
        percent(v) for v in S[AFTER].mean(axis=1) - S[BEFORE].mean(axis=1)
    ]
    write("morocco_hours", out)


if __name__ == "__main__":
    for mode in sys.argv[1:] or ["countries", "events", "years", "profile", "checks", "made_up", "morocco"]:
        globals()[mode]()
