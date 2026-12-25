"""When and for whom does the light matter?

hours      by the clock time of sunset and sunrise, by season, for people on foot ->
           results/hours_seasons.json (Fig. 3a-c)
people     Brazil and Mexico by road user, age and sex of the dead -> results/people.json (Fig. 3c)
severity   Russia, Kazakhstan, Great Britain, continental Europe: fatal crashes against crashes with injuries
           only -> results/severity.json (Fig. 3d)
lamps      United States, Great Britain, continental Europe: by the share of lit streets ->
           results/street_lighting.json (Extended Data Fig. 3)
single_countries   the countries of the continent and Israel one by one -> results/continent_by_country.json
                   (Supplementary Table 4)
first_dark_hour    the hour after the true sunset: share of all fatal crashes, somebody on foot ->
                   results/first_dark_hour.json
usage: 04_when_and_whom.py [mode ...] (default: all)"""

import importlib
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from paths import DERIVED
import clocks
import light
from crashes import (
    CONTINENT,
    COUNTRIES,
    EQUAL_DAYS,
    HOURS,
    all_severities,
    by_country,
    load,
    months,
    run,
    write,
)
from estimate import odds_model, say, together

SUNSET = [
    ("before 17:30", 0, 1050),
    ("17:30 to 18:30", 1050, 1110),
    ("18:30 to 19:30", 1110, 1170),
    ("after 19:30", 1170, 1440),
]
SUNRISE = [
    ("before 5:30", 0, 330),
    ("5:30 to 6:30", 330, 390),
    ("6:30 to 7:30", 390, 450),
    ("after 7:30", 450, 900),
]
WINTER, EDGES, SUMMER = (11, 12, 1, 2), (3, 4, 9, 10), (5, 6, 7, 8)


def hours():
    X = load()
    X = X[X.window != ""]
    parts = {
        f"sunset {n}": ("evening", X.sunset.between(a, b, inclusive="left").values) for n, a, b in SUNSET
    }
    parts |= {
        f"sunrise {n}": ("morning", X.sunrise.between(a, b, inclusive="left").values) for n, a, b in SUNRISE
    }
    for s, north, southern in (
        ("winter", WINTER, SUMMER),
        ("spring and autumn", EDGES, EDGES),
        ("summer", SUMMER, WINTER),
    ):
        parts |= {f"{s}, {w}": (w, months(X, north, southern)) for w in HOURS}
    for n, on_foot in (("somebody on foot", True), ("nobody on foot", False)):
        parts |= {f"{n}, {w}": (w, (X.foot > 0).values == on_foot) for w in HOURS}
    out = by_country(X, parts)
    # with the clock ahead, winter crashes of the United States are those of 1 to 6 November and of February
    # 1975
    for w in HOURS:
        k = f"winter, {w}"
        out[k]["without the United States"] = together(
            [v for c, v in out[k].items() if c not in ("United States", "together")]
        )
        print(f"{k}, without the United States: {say(out[k]['without the United States'])}")
    write("hours_seasons", out)


GROUPS = {
    "on foot": lambda X: X.cause.str[:2] == "V0",
    "on a bicycle": lambda X: X.cause.str[:2] == "V1",
    "on a motorcycle": lambda X: X.cause.str[:2] == "V2",
    "in a car or larger vehicle": lambda X: X.cause.str[:2].isin(["V3", "V4", "V5", "V6", "V7"]),
    "not stated": lambda X: X.cause.str[:2] == "V8",
    "aged 1 to 17": lambda X: X.age < 18,
    "aged 18 to 34": lambda X: X.age.between(18, 34),
    "aged 35 to 59": lambda X: X.age.between(35, 59),
    "aged 60 and over": lambda X: X.age.between(60, 120),
    "on foot, 60 and over": lambda X: (X.cause.str[:2] == "V0") & X.age.between(60, 120),
    "not on foot, under 35": lambda X: (X.cause.str[:2] != "V0") & (X.age < 35),
    "not on foot, 35 and over": lambda X: (X.cause.str[:2] != "V0") & X.age.between(35, 120),
    "women, Brazil": lambda X: X.sex == 2,
    "men, Brazil": lambda X: X.sex == 1,
}


def group_estimate(X, name, win):
    return odds_model(X[GROUPS[name](X)], win)


def people():
    """Every death at the scene counts once (Mexico since 2004, Brazil since 2006)"""
    M, B = pd.read_parquet(DERIVED / "mexico.parquet"), pd.read_parquet(DERIVED / "brazil.parquet")
    M = M[
        M.scene
        & (M.d >= "2004-01-01")
        & (M.d < "2026-01-01")
        & ~((M.tz == "America/Bahia_Banderas") & (M.d < "2010-04-04"))
    ]
    P = [
        clocks.on_lower_clock(M, "Mexico", clocks.LOWER_MEXICO),
        clocks.on_lower_clock(B[B.scene & (B.tz != "America/Noronha")], "Brazil", clocks.LOWER_BRAZIL),
    ]
    X = pd.concat(P, ignore_index=True)
    X["area"] = X.country + X.tz
    X["year"] = X.d.dt.year - ((X.country == "Brazil") & (X.d.dt.month < 4))
    X["week"] = ((X.d.dt.dayofyear - 1) // 7).clip(upper=51)
    X = X[X.groupby(["area", "year", "week"]).ahead.transform("nunique") == 1]
    X["window"] = light.window(X.after_sunset, X.after_sunrise)
    X["season"], X["time"] = X.area + "_w" + X.week.astype(str), X.area + "_" + X.year.astype(str)
    X["cluster"] = X.time
    done = run(X, {(g, w): (group_estimate, g, w) for g in GROUPS for w in HOURS}, 6)
    out = {g: {w: done[(g, w)] for w in HOURS} for g in GROUPS}
    for g, r in out.items():
        print(f"{g}: " + "; ".join(f"{w} {say(r[w])}" for w in HOURS), flush=True)
    write("people", out)


def outcome_estimate(X, which, win, by_time):
    q = {
        "killed": X.dead > 0,
        "hurt, nobody killed": X.dead == 0,
        "on foot, killed": (X.dead > 0) & (X.foot > 0),
        "on foot, hurt": (X.dead == 0) & (X.foot > 0),
        "nobody on foot, killed": (X.dead > 0) & (X.foot == 0),
        "nobody on foot, hurt": (X.dead == 0) & (X.foot == 0),
    }[which]
    return odds_model(X[q].assign(time=X.year.astype(str)) if by_time else X[q], win)


def severity():
    out = {}
    for country, table, first, last in (
        ("Russia", "russia", "2015-01-01", "2026-02-01"),
        ("Kazakhstan", "kazakhstan_all", "2013-01-01", "2026-12-20"),
    ):
        X = pd.read_parquet(DERIVED / f"{table}.parquet")
        X = X[X.d.notna() & (X.d >= first) & (X.d < last) & X.area.notna() & ((X.dead > 0) | (X.hurt > 0))]
        X = clocks.on_lower_clock(
            X, country, {z: float(clocks.offsets(z, first, last).min()) for z in X.tz.unique()}
        ).reset_index(drop=True)
        X["window"], X["year"], month = (
            light.window(X.after_sunset, X.after_sunrise),
            X.d.dt.year,
            X.d.dt.month.astype(str),
        )
        X["season"], X["cluster"] = X.area + "_m" + month, X.area + X.year.astype(str)
        X["time"] = X.year.astype(str) + "_" + month if country == "Russia" else "all"
        kinds = [
            "killed",
            "hurt, nobody killed",
            "on foot, killed",
            "on foot, hurt",
            "nobody on foot, killed",
            "nobody on foot, hurt",
        ]
        jobs = {(k, w): (outcome_estimate, k, w, False) for k in kinds for w in HOURS}
        if country == "Kazakhstan":
            jobs |= {
                (k, w + ", against its unchanged regions"): (outcome_estimate, k, w, True)
                for k in kinds
                for w in HOURS
            }
        done = run(X, jobs, 5)
        for (k, w), r in done.items():
            out[f"{country}, {k}, {w}"] = r
            print(f"{country}, {k}, {w}: {say(r)}", flush=True)
    levels = {
        "killed": (1,),
        "badly hurt, nobody killed": (2,),
        "slightly hurt": (3,),
        "killed or badly hurt": (1, 2),
    }
    kinds = {k: (v, None) for k, v in levels.items()} | {
        f"{f}, {k}": (v, i) for f, i in (("on foot", 1), ("nobody on foot", 0)) for k, v in levels.items()
    }
    for country in EQUAL_DAYS:
        B = all_severities(country)
        done = run(
            B[~B.mixed], {(k, w): (_same_law_estimate, *kinds[k], None, w) for k in kinds for w in HOURS}, 8
        )
        for (k, w), r in done.items():
            out[f"{country}, {k}, {w}"] = r
            print(f"{country}, {k}, {w}: {say(r)}", flush=True)
    write("severity", out)


def single_countries():
    """The countries of the continent and Israel one by one: crashes with a death, and with a person killed or
    badly hurt (Supplementary Table 4)"""
    B, out = all_severities(CONTINENT), {}
    B = B[~B.mixed]
    kinds, names = {"killed": (1,), "killed or badly hurt": (1, 2)}, list(B.area.unique())
    done = run(
        B, {(a, k, w): (_one_country, a, v, w) for a in names for k, v in kinds.items() for w in HOURS}, 12
    )
    for a in names:
        Z = B[B.area == a]
        out[a] = dict(
            first=int(Z.d.dt.year.min()),
            last=int(Z.d.dt.year.max()),
            **{f"{k}, crashes": int(Z.n[Z.severity.isin(v)].sum()) for k, v in kinds.items()},
            **{f"{k}, {w}": done[(a, k, w)] for k in kinds for w in HOURS},
        )
        print(
            f"{a}: "
            + "; ".join(
                f"{k}, {w} {say(done[(a, k, w)]) if done[(a, k, w)] else 'too few'}"
                for k in kinds
                for w in HOURS
            ),
            flush=True,
        )
    write("continent_by_country", out)


def first_dark_hour():
    """The first 60 minutes after the true sunset, whatever the clock: their share of all fatal crashes, and
    how often somebody on foot was hit in them"""
    X, out = load(switch_weeks=True), {}
    e = X.after_sunset - 60 * X.ahead
    dark = ((e >= 0) & (e < 60)).values
    for c in [*COUNTRIES, None]:
        q = np.ones(len(X), bool) if c is None else (X.country == c).values
        foot = X.foot.where(X.foot >= 0)
        out[c or "all"] = dict(
            share=float(dark[q].mean()),
            crashes=int((q & dark).sum()),
            on_foot=float((foot[q & dark] > 0).sum() / foot[q & dark].notna().sum()),
            on_foot_other_hours=float((foot[q & ~dark] > 0).sum() / foot[q & ~dark].notna().sum()),
        )
        print(
            f"{c or 'all'}: "
            + ", ".join(f"{k} {v:.3f}" if v < 2 else f"{k} {v:,}" for k, v in out[c or "all"].items()),
            flush=True,
        )
    write("first_dark_hour", out)


def _one_country(B, area, severity, win):
    Z = B[B.area == area]
    q = Z.severity.isin(severity) & (Z.window == win)
    if min(Z.n[q & (Z.ahead == a)].sum() for a in (0, 1)) < 100:
        return None
    r = _same_law_estimate(Z, severity, None, None, win)
    return r if r["se"] < 1 else None


def _same_law_estimate(B, severity, foot, lit_class, win):
    q = (
        B.severity.isin(severity)
        & (True if foot is None else B.foot == foot)
        & (True if lit_class is None else B.lit_class == lit_class)
    )
    r = odds_model(B[q], win)
    n = B.n[q & (B.window == win)]
    return r | dict(share_lit=float((B.share_lit[n.index] * n).sum() / n.sum()))


LIT = {"below 25%": (0, 0.25), "25 to 50%": (0.25, 0.5), "50 to 75%": (0.5, 0.75), "above 75%": (0.75, 1.01)}


def lamps():
    """Places are counties, urban and rural part apart. Their share of lit streets is that among fatal crashes
    in hours that are dark under either clock, as noted by the police (places with 10 or more of them)"""
    table = importlib.import_module("02_fatal_crashes")
    X = table.add_groups(table.united_states())
    X = X[~X.mixed & (X.year >= 1987) & X.urban.notna()]
    X["part"] = X.place.astype(str) + "_" + X.urban.astype(int).astype(str)
    night = (
        X[(X.window == "unchanged") & ((X.after_sunset >= 90) | (X.after_sunrise < -30)) & X.lit.notna()]
        .groupby("part")
        .lit.agg(["mean", "size"])
    )
    X = X.join(night[night["size"] >= 10]["mean"].rename("share_lit"), on="part")
    kinds = {"somebody on foot": X.foot > 0, "nobody on foot": X.foot == 0}
    jobs = {(k, c): (_lamp_class, k, c) for k in kinds for c in LIT}
    X["kind"] = np.select(list(kinds.values()), list(kinds), "")
    done, out = run(X, jobs, 8), {}
    for k in kinds:
        out[k] = {c: done[(k, c)] for c in LIT}
        for c, r in out[k].items():
            print(
                f"{k}, places with {c} of the streets lit (mean {100 * r['share_lit']:.0f}%): {say(r)}",
                flush=True,
            )
        x, y, w = (np.array([r[q] for r in out[k].values()]) for q in ("share_lit", "log", "se"))
        A = np.column_stack([1 - x, x])  # value where no street and where every street is lit
        V = np.linalg.inv((A.T / w**2) @ A)
        b = V @ (A.T / w**2) @ y
        for i, name in enumerate(("no street lit", "every street lit")):
            out[k][name] = dict(log=float(b[i]), se=float(np.sqrt(V[i, i])))
            print(f"{k}, line through the classes, {name}: {say(out[k][name])}")
    # plain counts: 12 March to 1 April has been in DST since 2007 and was not before (places that changed
    # with the country)
    Z = X[
        (X.kind == "somebody on foot")
        & X.week.isin([10, 11, 12])
        & ~X.area.str.contains("Indiana")
        & ~X.area.isin(["Phoenix", "Honolulu"])
    ]
    for c in ("below 25%", "above 75%"):
        q = (Z.share_lit >= LIT[c][0]) & (Z.share_lit < LIT[c][1])
        n = {
            f"{w}, {name}": int((q & (Z.window == w) & years).sum())
            for w in ("evening", "unchanged")
            for name, years in (("1987 to 2006", Z.year < 2007), ("2007 to 2024", Z.year >= 2007))
        }
        out[f"plain counts, 12 March to 1 April, {c}"] = n
        print(f"plain counts, 12 March to 1 April, places with {c} of the streets lit: {n}")
    for country in EQUAL_DAYS:
        B = all_severities(country)
        B = B[~B.mixed]
        classes = [
            c
            for c in LIT
            if B.n[(B.lit_class == c) & (B.window == "evening") & (B.severity <= 2) & (B.foot == 1)].sum()
            >= 200
        ]
        done = run(
            B,
            {
                (k, c): (_same_law_estimate, (1, 2), i, c, "evening")
                for k, i in (("somebody on foot", 1), ("nobody on foot", 0))
                for c in classes
            },
            8,
        )
        for (k, c), r in done.items():
            out.setdefault(f"{country}, {k}, killed or badly hurt", {})[c] = r
            print(
                f"{country}, {k}, killed or badly hurt, places with {c} of the streets lit (mean {100 * r['share_lit']:.0f}%): {say(r)}",
                flush=True,
            )
    write("street_lighting", out)


def _lamp_class(X, kind, c):
    Z = X[(X.kind == kind) & (X.share_lit >= LIT[c][0]) & (X.share_lit < LIT[c][1])]
    return odds_model(Z, "evening") | dict(
        share_lit=float(Z.share_lit[Z.window == "evening"].mean()), crashes=int((Z.window == "evening").sum())
    )


if __name__ == "__main__":
    for mode in sys.argv[1:] or [
        "hours",
        "people",
        "severity",
        "lamps",
        "single_countries",
        "first_dark_hour",
    ]:
        globals()[mode]()
