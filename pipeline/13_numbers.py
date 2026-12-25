"""Prints every number of the paper with the result file it comes from -> docs/FINDINGS.md

A fall is written as a positive number: '35% (30–39%) fewer'. Where the interval includes no change its other
end is negative."""

import importlib
import json
import math
import re
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from paths import RESULTS, ROOT
from crashes import CONTINENT, COUNTRIES
from estimate import together

cache = {}


def L(name):
    if name not in cache:
        cache[name] = json.load(open(RESULTS / f"{name}.json"))
    return cache[name]


def num(v, n=0):
    return re.sub(r"^-(0(\.0+)?)$", r"\1", f"{v:,.{n}f}").replace("-", "−")


def span(lo, hi, n=0):
    return f"{num(lo, n)}{'–' if round(lo, n) >= 0 and round(hi, n) >= 0 else ' to '}{num(hi, n)}"


P = lambda x: 100 * (np.exp(x) - 1)
ends = lambda r: (P(r["log"] - 1.96 * r["se"]), P(r["log"] + 1.96 * r["se"]))


def rise(r, n=0):
    a, b = ends(r)
    return f"{num(P(r['log']), n)}% ({span(a, b, n)}%)"


def fall(r, n=0):
    a, b = ends(r)
    return f"{num(-P(r['log']), n)}% ({span(-b, -a, n)}%)"


size = lambda r, n=0: num(abs(P(r["log"])), n)
both = lambda r, n=0: (
    f"{num(P(r['log']), n)}% ({num(ends(r)[0], n)} to {num(ends(r)[1], n)}%)"
)  # a change whose sign is open
per = lambda r, n=0: (
    f"{num(abs(r['change']), n)} ({span(*(sorted((-r['low'], -r['high'])) if r['change'] < 0 else (r['low'], r['high'])), n)})"
)
sys.path.insert(0, str(Path(__file__).resolve().parent))
APART = importlib.import_module("07_registers").APART  # records that enter no estimate
SMALL = "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen".split()
TENS = "- - twenty thirty forty fifty sixty seventy eighty ninety".split()
word = lambda n: SMALL[n] if n < 20 else TENS[n // 10] + ("-" + SMALL[n % 10] if n % 10 else "")
reverse = lambda r: dict(log=-r["log"], se=r["se"])
people = lambda v, r: f"{num(abs(v))} ({span(*sorted(map(abs, r)))})"
FOUND = {}  # key -> (value, source, what)


def add(key, text, source, what):
    FOUND[key] = (text, source, what)


def collect():
    C, E, H, Z = L("countries"), L("events"), L("hours_seasons"), L("checks")
    ev, mo = C["evening"], C["morning"]
    T = pd.read_csv(RESULTS / "table1_fatal_crashes.csv", index_col=0)
    K = pd.read_csv(RESULTS / "table1_continent.csv", index_col=0)
    nations = {{"Catalonia": "Spain", "Madrid": "Spain", "Rome": "Italy"}.get(a, a) for a in K.index}
    everywhere = (
        nations
        | {c for c in T.index if c != CONTINENT}
        | {
            k.split(",")[0].replace("Germany (West)", "Germany")
            for k, v in L("registers").items()
            if isinstance(v, dict) and "models" in v and k not in APART
        }
    )
    add(
        "all_countries",
        word(len(everywhere)),
        "table1_continent.csv, registers.json",
        "countries in all records of crashes and deaths that enter an estimate",
    )
    add(
        "n_countries",
        word(len(T) - 1 + len(nations)),
        "table1_continent.csv",
        "countries whose records give the hour of fatal crashes",
    )
    add("n_countries_figure", str(len(T) - 1 + len(nations)), "table1_continent.csv", "the same, as a figure")
    add(
        "n_continent",
        word(len(nations)),
        "table1_continent.csv",
        "countries of continental Europe, and Israel, among them",
    )
    for a in K.index:
        add("c_" + a.lower(), f"{int(K.crashes[a]):,}", "table1_continent.csv", f"{a}: fatal crashes")
    add("crashes", f"{int(T.crashes.sum()):,}", "table1_fatal_crashes.csv", "fatal crashes in all countries")
    add("crashes_million", num(T.crashes.sum() / 1e6, 1), "table1_fatal_crashes.csv", "the same, million")
    add("killed", f"{int(T.killed.sum()):,}", "table1_fatal_crashes.csv", "people killed in them")
    for c in T.index:
        add(
            "n_" + c[:2].lower(),
            f"{int(T.crashes[c]):,} ({int(T.killed[c]):,})",
            "table1_fatal_crashes.csv",
            f"{c}: fatal crashes (people killed)",
        )
    a, b = ends(ev["together"])
    NU = L("numbers")
    a, b = ends(NU["evening"]["together"])
    add(
        "ev_abs",
        f"{size(NU['evening']['together'])}% (95% CI {span(-b, -a)}%)",
        "numbers.json",
        "evening hour, light against dark, number of fatal crashes, all countries, for the abstract",
    )
    add(
        "mo_num",
        rise(NU["morning"]["together"]),
        "numbers.json",
        "morning hour, dark against light, number of fatal crashes, all countries: rise",
    )
    add(
        "kz_num",
        rise(reverse(NU["evening"]["Kazakhstan"])),
        "numbers.json",
        "Kazakhstan: evening hour, dark against light, number of fatal crashes: rise",
    )
    add("ev", fall(ev["together"]), "countries.json", "evening hour, light against dark, all countries: fall")
    add("mo", rise(mo["together"]), "countries.json", "morning hour, dark against light, all countries: rise")
    add(
        "ev_noUS",
        fall(ev["without United States"]),
        "countries.json",
        "evening hour without the United States",
    )
    add(
        "mo_noUS",
        rise(mo["without United States"]),
        "countries.json",
        "morning hour without the United States",
    )
    for c in COUNTRIES:
        add("ev_" + c[:2].lower(), fall(ev[c]), "countries.json", f"evening hour, {c}: fall")
        add("mo_" + c[:2].lower(), rise(mo[c]), "countries.json", f"morning hour, {c}: rise")
    lo, hi = (f(P(mo[c]["log"]) for c in COUNTRIES if c in mo) for f in (min, max))
    add("mo_lo", num(lo), "countries.json", "morning hour, smallest estimate of a country, %")
    add("mo_hi", num(hi), "countries.json", "morning hour, largest estimate of a country, %")
    add(
        "kz_rise",
        rise(reverse(ev["Kazakhstan"])),
        "countries.json",
        "Kazakhstan: evening hour, dark against light: rise",
    )
    add(
        "kz_mo_west",
        rise(mo["Kazakhstan against its unchanged regions"]),
        "countries.json",
        "Kazakhstan: morning hour, dark against light, against the regions whose clock did not move",
    )
    west = ev["Kazakhstan against its unchanged regions"]
    add(
        "kz_west",
        rise(reverse(west)),
        "countries.json",
        "the same against the regions whose clock did not move",
    )
    add(
        "ev_num",
        fall(NU["evening"]["together"]),
        "numbers.json",
        "evening hour, light against dark, number of fatal crashes: fall",
    )
    p = {r["start"]: r for r in L("profile")["after_sunset"]["together"]}
    add("p20", num(-P(p[20]["log"])), "profile.json", "20 to 40 minutes after sunset: fall, %")
    add("p40", num(-P(p[40]["log"])), "profile.json", "40 to 60 minutes after sunset: fall, %")
    add("p0", num(-P(p[0]["log"])), "profile.json", "0 to 20 minutes after sunset: fall, %")
    add("p80", num(-P(p[80]["log"])), "profile.json", "80 to 100 minutes after sunset: fall, %")
    add("p_120", fall(p[-120]), "profile.json", "120 to 100 minutes before sunset: fall")
    add("p160", num(P(p[160]["log"])), "profile.json", "160 to 180 minutes after sunset: rise, %")
    add("p120", num(P(p[120]["log"])), "profile.json", "120 to 140 minutes after sunset: rise, %")
    add("p140", num(P(p[140]["log"])), "profile.json", "140 to 160 minutes after sunset: rise, %")
    t = E["together"]["evening"]
    add("rows", str(t["k"]), "events.json", "estimates for single changes of a law")
    add("below", str(t["below"]), "events.json", "of them with fewer crashes in the light evening hour")
    add(
        "mo_rows",
        str(E["together"]["morning"]["k"]),
        "events.json",
        "estimates for single changes of a law, morning hour",
    )
    add(
        "mo_above",
        str(E["together"]["morning"]["above"]),
        "events.json",
        "of them with more crashes in the dark morning hour",
    )
    add(
        "ev_au_both",
        both(ev["Australia"], 0),
        "countries.json",
        "evening hour, light against dark, Australia",
    )
    add("Q", num(t["Q"], 1), "events.json", "their scatter, Q")
    add("Q_df", str(t["k"] - 1), "events.json", "degrees of freedom of Q")
    t = E["together"]["morning"]
    add("mo_rows", str(t["k"]), "events.json", "estimates for single changes of a law, morning hour")
    add("mo_above", str(t["above"]), "events.json", "of them with more crashes in the dark morning hour")
    add("mo_single", rise(t), "events.json", "single changes together, morning hour: rise")
    add(
        "m2001",
        fall(E["events"]["Mexico, 2001: shorter DST, one year"]["evening"]),
        "events.json",
        "Mexico 2001, evening hour: fall",
    )
    add(
        "qroo",
        fall(E["events"]["Mexico, 2015: Quintana Roo one hour ahead for good"]["evening"]),
        "events.json",
        "Quintana Roo since 2015, evening hour: fall",
    )
    add(
        "chih",
        fall(E["events"]["Mexico, 2022: Chihuahua one hour ahead for good"]["evening"]),
        "events.json",
        "Chihuahua since 2022, evening hour: fall",
    )
    add(
        "fake",
        num(-P(min(L("made_up")["evening"]))),
        "made_up.json",
        "200 made-up changes in Russia: largest fall, %",
    )
    add(
        "fake_up",
        num(P(max(L("made_up")["evening"]))),
        "made_up.json",
        "200 made-up changes in Russia: largest rise, %",
    )
    add("ru", size(ev["Russia"]), "countries.json", "Russia, evening hour: fall, %")
    Y = [r for k, v in L("years").items() if k.endswith("evening") for r in v]
    add(
        "light_years",
        str(sum(r["ahead"] for r in Y)),
        "years.json",
        "years with a light evening hour in the six largest changes",
    )
    assert all(r["log"] < 0 for r in Y if r["ahead"])
    ordinal = {18: "eighteenth", 19: "nineteenth", 20: "twentieth", 21: "twenty-first"}
    add(
        "light_longest",
        ordinal[
            max(
                sum(r["ahead"] for r in v)
                for k, v in L("years").items()
                if k.startswith("United States") and k.endswith("evening")
            )
        ],
        "years.json",
        "United States, last year with a light evening hour after a change of the law, counted from the change",
    )
    for c, k in (("Mexico", "me"), ("Brazil", "br"), ("United States", "un")):
        r = L("hours_seasons")["somebody on foot, morning"][c]
        add("foot_mo_" + k, size(r), "hours_seasons.json", f"{c}, somebody on foot, morning hour: rise, %")
        add(
            "foot_mo_" + k + "_ci",
            rise(r) if ends(r)[0] > 0 else both(r, 0),
            "hours_seasons.json",
            "the same with its range",
        )
    S = L("since_the_law")
    for i, k in enumerate(("2007 to 2010", "2011 to 2014", "2015 to 2018", "2019 to 2024"), 1):
        add(
            f"us{i}",
            size(S[f"United States 2007, {k}, evening"]),
            "since_the_law.json",
            f"United States, days with DST since 2007, {k}: fall, %",
        )
    for i, k in enumerate(("2016 to 2018", "2019 to 2021", "2022 to January 2026"), 1):
        add(f"ru{i}", size(Z[f"Russia, {k}, evening"]["together"]), "checks.json", f"Russia, {k}: fall, %")
    D, U = L("end_of_dst"), L("police")
    for c, k in (("Mexico", "mx"), ("Brazil", "br")):
        add(
            k + "_scene",
            rise(D[f"{c}, road, at the scene, ended, evening"]),
            "end_of_dst.json",
            f"{c}: deaths at the scene in the hour that turned dark: rise",
        )
        add(
            k + "_size",
            size(D[f"{c}, road, at the scene, ended, evening"]),
            "end_of_dst.json",
            f"{c}: the same, %",
        )
        r = D[f"{c}, road, at the scene, ended, evening"]
        first, last = (
            (2023, 2025) if c == "Mexico" else (2019, 2023)
        )  # whole seasons; Brazil's records end in December 2024
        count = {int(y): n for y, n in r["by_year"].items()}
        mean = lambda years: num(np.mean([n for y, n in count.items() if y in years]))
        add(
            k + "_before",
            mean(range(first)),
            "end_of_dst.json",
            f"{c}: deaths at the scene in this hour in the months of DST, a year, before the law ended it",
        )
        add(k + "_after", mean(range(first, last + 1)), "end_of_dst.json", f"{c}: the same, years after")
        add(
            k + "_plain",
            num(
                100
                * (
                    np.mean([n for y, n in count.items() if first <= y <= last])
                    / np.mean([n for y, n in count.items() if y < first])
                    - 1
                )
            ),
            "end_of_dst.json",
            f"{c}: rise of these numbers, %",
        )
        add(
            k + "_same",
            rise(D[f"{c}, road, at the scene, no change, evening"]),
            "end_of_dst.json",
            f"{c}: places without a change",
        )
        add(
            k + "_same_both",
            both(D[f"{c}, road, at the scene, no change, evening"]),
            "end_of_dst.json",
            f"{c}: places without a change",
        )
        b = L("end_of_dst_balance")[f"{c}, all places"]["both"]
        add(
            k + "_season",
            f"{num(b['deaths'])} ({span(*b['range'])})",
            "end_of_dst_balance.json",
            f"{c}: evening and morning hour together, deaths a season, all places of death",
        )
    add(
        "mx_cities",
        rise(U["Mexico's cities, DST until 2022, somebody killed, evening"]),
        "police.json",
        "Mexico's cities, crashes with a death: rise",
    )
    add(
        "mx_cities_same",
        rise(U["Mexico's cities, places without a change, somebody killed, evening"]),
        "police.json",
        "Mexico's cities without a change",
    )
    B = "Brazil's highways, states with DST until 2019, "
    add(
        "br_roads",
        rise(U[B + "somebody killed, evening"]),
        "police.json",
        "Brazil's highways, crashes with a death: rise",
    )
    add(
        "br_roads_same",
        rise(U["Brazil's highways, states without DST, somebody killed, evening"]),
        "police.json",
        "Brazil's highways, states without DST",
    )
    M = L("mexico_places")
    for k in ("main", "unchanged", "difference"):
        add("mx_" + k, rise(M[k]), "mexico_places.json", f"Mexico, summers only, {k}")
    h = lambda k: H[k]["together"]
    for key, k, f in (
        ("rise_early", "sunrise 5:30 to 6:30", rise),
        ("rise_work", "sunrise 6:30 to 7:30", rise),
        ("rise_late", "sunrise after 7:30", rise),
        ("set_early", "sunset before 17:30", fall),
        ("win_ev", "winter, evening", fall),
        ("win_mo", "winter, morning", rise),
        ("foot_ev", "somebody on foot, evening", fall),
        ("foot_mo", "somebody on foot, morning", rise),
        ("other_ev", "nobody on foot, evening", fall),
        ("other_mo", "nobody on foot, morning", rise),
        ("other_mo_both", "nobody on foot, morning", both),
    ):
        add(key, f(h(k)), "hours_seasons.json", k)
    add(
        "win_ev_noUS",
        fall(H["winter, evening"]["without the United States"]),
        "hours_seasons.json",
        "winter, evening, without the United States",
    )
    add(
        "win_mo_noUS",
        rise(H["winter, morning"]["without the United States"]),
        "hours_seasons.json",
        "winter, morning, without the United States",
    )
    for c in ("United States", "Russia", "Kazakhstan", "Brazil", "Mexico", "Great Britain", CONTINENT):
        add(
            "foot_" + c[:2].lower(),
            fall(H["somebody on foot, evening"][c]),
            "hours_seasons.json",
            f"somebody on foot, evening hour, {c}: fall",
        )
        add(
            "other_" + c[:2].lower(),
            fall(H["nobody on foot, evening"][c]),
            "hours_seasons.json",
            f"nobody on foot, evening hour, {c}: fall",
        )
    add(
        "workdays",
        rise(Z["Monday to Friday, morning"]["together"]),
        "checks.json",
        "morning hour, Monday to Friday",
    )
    add(
        "weekend_both",
        both(Z["Saturday and Sunday, morning"]["together"]),
        "checks.json",
        "morning hour, Saturday and Sunday",
    )
    add(
        "weekend",
        rise(Z["Saturday and Sunday, morning"]["together"]),
        "checks.json",
        "morning hour, Saturday and Sunday",
    )
    W = L("people")
    for key, k in (
        ("a18", "aged 1 to 17"),
        ("a34", "aged 18 to 34"),
        ("a59", "aged 35 to 59"),
        ("a60", "aged 60 and over"),
        ("motor", "on a motorcycle"),
        ("car", "in a car or larger vehicle"),
        ("women", "women, Brazil"),
        ("men", "men, Brazil"),
        ("walk60", "on foot, 60 and over"),
        ("ride35", "not on foot, 35 and over"),
        ("ride34", "not on foot, under 35"),
    ):
        add(key, fall(W[k]["evening"]), "people.json", f"Brazil and Mexico, {k}: fall in the evening hour")
    add(
        "child_ev",
        both(W["aged 1 to 17"]["evening"]),
        "people.json",
        "Brazil and Mexico, aged 1 to 17: evening hour, light against dark",
    )
    add(
        "child_mo",
        both(W["aged 1 to 17"]["morning"]),
        "people.json",
        "Brazil and Mexico, aged 1 to 17: morning hour, dark against light",
    )
    V = L("severity")
    for c, k in (("Russia", "ru"), ("Kazakhstan", "kz")):
        add(k + "_killed", size(V[f"{c}, killed, evening"]), "severity.json", f"{c}: fatal crashes, fall, %")
        add(
            k + "_hurt",
            fall(V[f"{c}, hurt, nobody killed, evening"]),
            "severity.json",
            f"{c}: crashes with injuries only: fall",
        )
    for key, k in (
        ("eu_foot_ev", "on foot, killed or badly hurt, evening"),
        ("eu_bad_ev", "killed or badly hurt, evening"),
    ):
        add(key, fall(V[f"{CONTINENT}, {k}"]), "severity.json", f"{CONTINENT}, {k}: fall")
    for key, k in (
        ("eu_foot_mo", "on foot, killed or badly hurt, morning"),
        ("eu_bad_mo", "killed or badly hurt, morning"),
    ):
        add(key, both(V[f"{CONTINENT}, {k}"]), "severity.json", f"{CONTINENT}, {k}")
    for key, k in (("gb_killed", "killed"), ("gb_bad", "badly hurt, nobody killed")):
        add(
            key,
            size(V[f"Great Britain, {k}, evening"]),
            "severity.json",
            f"Great Britain, evening hour, crashes with somebody {k}: fall, %",
        )
    add(
        "gb_slight",
        fall(V["Great Britain, slightly hurt, evening"]),
        "severity.json",
        "Great Britain, evening hour, crashes with slight injuries: fall",
    )
    for key, k, f in (
        ("gb_foot_ev", "on foot, killed or badly hurt, evening", fall),
        ("gb_foot_mo", "on foot, killed or badly hurt, morning", rise),
        ("gb_other_ev", "nobody on foot, killed or badly hurt, evening", fall),
        ("gb_foot_killed", "on foot, killed, evening", fall),
    ):
        add(key, f(V[f"Great Britain, {k}"]), "severity.json", f"Great Britain, {k}")
    add(
        "gb_other_mo",
        both(V["Great Britain, nobody on foot, killed or badly hurt, morning"]),
        "severity.json",
        "Great Britain, nobody on foot, killed or badly hurt, morning",
    )
    add(
        "ca_killed",
        size(U["California 2007, somebody killed, evening"]),
        "police.json",
        "California 2007: crashes with a death, fall, %",
    )
    add(
        "ca_hurt",
        fall(U["California 2007, an injury, evening"]),
        "police.json",
        "California 2007: crashes with an injury: fall",
    )
    for key, k in (("hw_killed", "somebody killed"), ("hw_bad", "killed or badly injured")):
        add(key, size(reverse(U[f"{B}{k}, evening"])), "police.json", f"Brazil's highways, {k}: fall, %")
    add(
        "hw_any",
        fall(reverse(U[f"{B}any casualty, evening"])),
        "police.json",
        "Brazil's highways, any casualty: fall",
    )
    add(
        "city_killed",
        size(reverse(U["Mexico's cities, DST until 2022, somebody killed, evening"])),
        "police.json",
        "Mexico's cities, crashes with a death: fall, %",
    )
    add(
        "city_hurt",
        fall(reverse(U["Mexico's cities, DST until 2022, hurt, nobody killed, evening"])),
        "police.json",
        "Mexico's cities, injuries only: fall",
    )
    add(
        "city_any",
        rise(U["Mexico's cities, DST until 2022, any casualty, evening"]),
        "police.json",
        "Mexico's cities, any casualty: rise after the end of DST",
    )
    add(
        "city_any_same",
        rise(U["Mexico's cities, places without a change, any casualty, evening"]),
        "police.json",
        "Mexico's cities without a change, any casualty",
    )
    Q = L("street_lighting")
    for key, c in (("lamp_lo", "below 25%"), ("lamp_hi", "above 75%")):
        add(
            key,
            fall(Q["somebody on foot"][c]),
            "street_lighting.json",
            f"United States, places with {c} of the night crashes on lit streets, somebody on foot, evening hour: fall",
        )
        add(key + "_other", fall(Q["nobody on foot"][c]), "street_lighting.json", "the same, nobody on foot")
        add(
            key + "_share",
            num(100 * Q["somebody on foot"][c]["share_lit"]),
            "street_lighting.json",
            "share of the night crashes on lit streets in these places, %",
        )
    G = Q["Great Britain, somebody on foot, killed or badly hurt"]
    for key, c in (("gb_lamp_lo", "below 25%"), ("gb_lamp_hi", "above 75%")):
        add(
            key,
            fall(G[c]),
            "street_lighting.json",
            f"Great Britain, places with {c} of the night crashes on lit streets, people on foot killed or badly hurt, evening hour: fall",
        )
        add(
            key + "_share",
            num(100 * G[c]["share_lit"]),
            "street_lighting.json",
            "share of the night crashes on lit streets in these places, %",
        )
    H2 = Q[f"{CONTINENT}, somebody on foot, killed or badly hurt"]["above 75%"]
    add(
        "eu_lamp_hi",
        fall(H2),
        "street_lighting.json",
        "France, Belgium and Catalonia, places with above 75% of the night crashes on lit streets, people on foot killed or badly hurt, evening hour: fall",
    )
    add(
        "eu_lamp_hi_share",
        num(100 * H2["share_lit"]),
        "street_lighting.json",
        "share of the night crashes on lit streets in these places, %",
    )
    lit, dark = (Q["somebody on foot"][c] for c in ("above 75%", "below 25%"))
    add(
        "dark_hi",
        num(np.exp(-lit["log"]), 1),
        "street_lighting.json",
        "crashes with somebody on foot in the evening hour, dark for light, places with most night crashes on lit streets, times",
    )
    add(
        "dark_lo",
        num(np.exp(-dark["log"]), 1),
        "street_lighting.json",
        "the same, places with few night crashes on lit streets",
    )
    d, s = lit["log"] - dark["log"], np.hypot(lit["se"], dark["se"])
    add(
        "dark_ratio",
        f"{num(np.exp(d), 1)}, {num(np.exp(d - 1.96 * s), 1)}–{num(np.exp(d + 1.96 * s), 1)}",
        "street_lighting.json",
        "the second divided by the first",
    )
    n = Q["plain counts, 12 March to 1 April, above 75%"]
    for k, y in (("lamp_before", "1987 to 2006"), ("lamp_after", "2007 to 2024")):
        add(
            k,
            str(n[f"evening, {y}"]),
            "street_lighting.json",
            f"the same places, crashes with somebody on foot in the evening hour, 12 March to 1 April, {y}",
        )
    O = L("other_hours")
    add(
        "late",
        rise(O["late evening"]["together"]),
        "other_hours.json",
        "late evening against the other unchanged hours: rise",
    )
    add(
        "midday",
        fall(O["midday and afternoon"]["together"]),
        "other_hours.json",
        "midday and afternoon against the other unchanged hours: fall",
    )
    for key, k in (
        ("ref_mid", "midday and afternoon"),
        ("ref_late", "late evening"),
        ("ref_night", "rest of the night"),
    ):
        add(
            key,
            fall(Z[f"reference: {k}, evening"]["together"]),
            "checks.json",
            f"evening hour against {k} alone: fall",
        )
    S, UNITS = (
        L("steps"),
        (
            ("United States", "us"),
            ("Great Britain", "gb"),
            ("Mexico", "me"),
            ("Brazil", "br"),
            ("Australia", "au"),
            (CONTINENT, "co"),
        ),
    )
    day = S["whole day"]
    add("switches", str(sum(map(sum, S["switches"].values()))), "steps.json", "switches of the clock")
    add(
        "sw_countries",
        word(len(S["switches"]) - 1 + len(nations)),
        "steps.json",
        "countries with these switches",
    )
    add(
        "tot",
        both(day["together"], 1),
        "steps.json",
        "whole day, number of fatal crashes, clock ahead against not ahead, step at the switch, all countries",
    )
    add(
        "tot_abs",
        both(day["together"], 1).replace("(", "(95% CI "),
        "steps.json",
        "the same, for the abstract",
    )
    for c, k in UNITS:
        add("tot_" + k, both(day[c], 1), "steps.json", f"the same, {c}")
    for key, k in (
        ("tot_w4", "4 weeks"),
        ("tot_w6", "6 weeks"),
        ("tot_w8", "8 weeks"),
        ("tot_spring", "spring"),
        ("tot_autumn", "autumn"),
    ):
        add(key, both(day[k], 1), "steps.json", f"the same, {k}")
    add(
        "tot_curved",
        both(S["whole day, curved lines"]["together"], 1),
        "steps.json",
        "the same, curved lines on both sides of the switch",
    )
    for key, k, f in (
        ("st_set", "around sunset", fall),
        ("st_late", "late evening", rise),
        ("st_rise", "around sunrise", rise),
    ):
        add(key, f(S[k]["together"]), "steps.json", f"step at the switch, {k}, all countries")
    AWAY, NEAR = "all other hours", "around sunset and sunrise"
    add(
        "st_near",
        fall(S[NEAR]["together"]),
        "steps.json",
        "step at the switch, the two hours around sunset and the two around sunrise together: fall",
    )
    add(
        "st_away",
        rise(S[AWAY]["together"], 1),
        "steps.json",
        "step at the switch, all other hours of the day: rise",
    )
    add(
        "st_away_noUS",
        rise(S[AWAY]["without the United States"], 1),
        "steps.json",
        "the same, without the United States",
    )
    for c, k in UNITS:
        add("st_away_" + k, both(S[AWAY][c], 1), "steps.json", f"the same, {c}")
    for key, k in (("spring", "spring"), ("autumn", "autumn")):
        add(
            "st_away_" + key,
            both(S[AWAY][k], 1),
            "steps.json",
            f"the same, {'clock put forward' if k == 'spring' else 'clock put back'}",
        )
    gap = [
        100
        * (
            math.exp(S["single"][AWAY][f"{c}, autumn"]["log"])
            - math.exp(S["single"][AWAY][f"{c}, spring"]["log"])
        )
        for c, _ in UNITS
    ]
    assert min(gap) > 0  # autumn gives more than spring in every group of records
    add(
        "away_gap",
        f"{num(min(gap), 1)} to {num(max(gap), 1)}",
        "steps.json",
        "all other hours: autumn minus spring in each of the six groups of records, smallest and largest, percentage points",
    )
    add(
        "st_late_noUS1",
        both(S["late evening"]["without the United States"], 1),
        "steps.json",
        "step at the switch, late evening, without the United States",
    )
    add(
        "st_late_us1",
        rise(S["late evening"]["United States"], 1),
        "steps.json",
        "step at the switch, late evening, United States: rise",
    )
    for k in ("spring", "autumn"):
        add(
            "st_late_" + k,
            rise(S["late evening"][k], 1),
            "steps.json",
            f"step at the switch, late evening, {'clock put forward' if k == 'spring' else 'clock put back'}: rise",
        )
    assert (
        min(ends(S["late evening"][k])[0] for k in ("spring", "autumn", "4 weeks", "6 weeks", "8 weeks")) > 0
    )
    for w in (4, 6, 8):
        for k in ("spring", "autumn"):
            add(
                f"st_late_{k}_w{w}",
                both(S["late evening"][f"{k}, {w} weeks"], 1),
                "steps.json",
                f"the same, {k}, {w} weeks on each side",
            )
    SM, SF, OE = L("season_model"), L("season_model_made_up"), L("steps_odd_even")
    for key, k in (
        ("tot", "whole day"),
        ("away", AWAY),
        ("near", NEAR),
        ("late", "late evening"),
        ("mid", "midday and afternoon"),
        ("foot", "somebody on foot"),
        ("other", "nobody on foot"),
    ):
        add(
            "sm_" + key,
            both(SM[k]["together"], 1),
            "season_model.json",
            f"step at the switch, season learned from all years, {k}",
        )
    add("sm_away_rise", rise(SM[AWAY]["together"], 1), "season_model.json", "all other hours, the same: rise")
    for key, k in (("noUS", "without the United States"), ("spring", "spring"), ("autumn", "autumn")):
        for q, p in (("away", AWAY), ("tot", "whole day"), ("late", "late evening")):
            add(
                f"sm_{q}_{key}",
                both(SM[p][k], 1),
                "season_model.json",
                f"step at the switch, season learned from all years, {p}, {k}",
            )
    add(
        "sm_late_us",
        both(SM["late evening"]["United States"], 1),
        "season_model.json",
        "the same, late evening, United States",
    )
    add(
        "sm_both",
        both(together([SM["whole day"]["together"], L("registers")["together"]]), 1),
        "season_model.json, registers.json",
        "whole day, season learned from all years, together with the registers",
    )
    for key, k in (("sm_fake_away", AWAY), ("sm_fake_tot", "whole day")):
        add(
            key,
            num(SF[k]["all"]["against_straight_lines"], 2),
            "season_model_made_up.json",
            f"{k}: scatter of its steps at dates without a switch, in units of that of the straight lines",
        )
    add(
        "sm_fake_n",
        str(SF[AWAY]["all"]["dates"]),
        "season_model_made_up.json",
        "sets of dates without a switch in this comparison",
    )
    for c, k in (
        ("United States", "us"),
        ("Mexico", "me"),
        (CONTINENT, "co"),
        ("Great Britain", "gb"),
        ("Australia", "au"),
    ):
        add(
            "oe_" + k,
            num(OE["whole day"][c]["r"], 2),
            "steps_odd_even.json",
            f"whole day, steps at dates without a switch, odd against even years, {c}: r",
        )
        add(
            "oe_part_" + k,
            num(100 * OE["whole day"][c]["returning"], 0),
            "steps_odd_even.json",
            f"the same, {c}: part of the squared scatter that returns every year, %",
        )
        add(
            "oe_scatter_" + k,
            num(P(OE["whole day"][c]["scatter"]), 1),
            "steps_odd_even.json",
            f"the same, {c}: scatter, %",
        )
        add(
            "oe_chance_" + k,
            num(P(OE["whole day"][c]["chance"]), 1),
            "steps_odd_even.json",
            f"the same, {c}: scatter expected from the number of crashes alone, %",
        )
    WA = L("weekly_counts")
    WC = WA["all countries"]["whole day"]
    beside = lambda v: dict(
        log=math.log(v[6] / v[5]), se=math.sqrt(1 / v[5] + 1 / v[6])
    )  # the first week on the side with the clock ahead against the last on the other
    add(
        "wc_first",
        rise(beside(WC["spring"]["crashes"]), 1),
        "weekly_counts.json",
        "whole day, plain counts, first week after the clock goes forward against the last before: rise, by counting",
    )
    add("wc_first_n", num(P(beside(WC["spring"]["crashes"])["log"]), 0), "weekly_counts.json", "the same, %")
    for k in ("spring", "autumn"):
        add(
            "wc_away_" + k,
            rise(beside(WA["all countries"][AWAY][k]["crashes"]), 1),
            "weekly_counts.json",
            f"all other hours, plain counts, the two weeks beside the switch, {k}: more with the clock ahead",
        )
        v = WC[k]["crashes"]
        add(
            "wc_side_" + k,
            num(100 * (sum(v[6:]) / sum(v[:6]) - 1), 1),
            "weekly_counts.json",
            f"whole day, plain counts, six weeks with the clock ahead against six without, {k}, %",
        )
    t = [
        sum(sum(v["crashes"]) for v in WA[k]["whole day"].values())
        for k in ("all countries", "without the United States")
    ]
    add(
        "wc_us",
        num(100 * (1 - t[1] / t[0])),
        "weekly_counts.json",
        "part of these crashes in the United States, %",
    )
    SS = [v["together"] for v in L("steps_smooth_season").values()]
    add(
        "shape",
        f"{num(P(min(SS)), 1)} to {num(P(max(SS)), 1)}%",
        "steps_smooth_season.json",
        "false step of the straight lines in a smooth season of one or two waves a year without an effect of the clock, whole day and all other hours",
    )
    for key, k, sign in (("sm_bal_near", NEAR, -1), ("sm_bal_away", AWAY, 1)):
        q, part = SM[k]["together"], S["of 1,000"][k]["share"]
        v = [sign * part * (math.exp(q["log"] + z * q["se"]) - 1) for z in (0, -1.96, 1.96)]
        add(
            key,
            f"{num(v[0])} ({num(min(v[1:]))}–{num(max(v[1:]))})",
            "season_model.json, steps.json",
            f"of 1,000 fatal crashes, season learned from all years, {k}: {'avoided' if sign < 0 else 'added'}",
        )
    add(
        "wc_switches",
        str(sum(v["switches"] for v in WC.values())),
        "weekly_counts.json",
        "switches with six full weeks on each side",
    )
    add(
        "wc_crashes",
        num(sum(sum(v["crashes"]) for v in WC.values()) / 1e6, 2),
        "weekly_counts.json",
        "fatal crashes in these weeks, million",
    )
    add(
        "sw_crashes",
        num(sum(S["crashes, 8 weeks on each side"].values()) / 1e6, 2),
        "steps.json",
        "fatal crashes within eight weeks of the switches, million",
    )
    v = [r for n, r in L("windows").items() if re.fullmatch(AWAY + r", -?\d+ to -?\d+", n)]
    p = [P(r["together"]["log"]) for r in v]
    add(
        "st_away_cuts",
        f"{num(min(p), 1)} to {num(max(p), 1)}%",
        "windows.json",
        "all other hours, with six ways of cutting the hours around sunset and sunrise: smallest and largest estimate",
    )
    add("st_away_cuts_text", f"{num(min(p), 1)} and {num(max(p), 1)}%", "windows.json", "the same")
    fixed = [L("windows")[f"{k}, fixed at the clock time of the switch"]["together"] for k in (AWAY, NEAR)]
    add(
        "st_away_fixed",
        rise(fixed[0], 1),
        "windows.json",
        "all other hours, windows fixed at the clock time that sunset and sunrise have on the day of the switch: rise",
    )
    add("st_near_fixed", fall(fixed[1], 1), "windows.json", "around sunset and sunrise, the same: fall")
    p.append(P(fixed[0]["log"]))
    assert min(ends(r["together"])[0] for r in v) > 0 and ends(fixed[0])[0] > 0
    add(
        "tot_spring",
        both(L("steps")["whole day"]["spring"], 1),
        "steps.json",
        "whole day, step at the switch in spring, clock put forward",
    )
    add(
        "tot_autumn",
        both(L("steps")["whole day"]["autumn"], 1),
        "steps.json",
        "whole day, step at the switch in autumn, clock put back (clock ahead against not ahead)",
    )
    add(
        "tot_foot_fall",
        fall(L("steps")["somebody on foot"]["together"], 1),
        "steps.json",
        "whole day, somebody on foot, all countries: fall",
    )
    add(
        "st_away_ways",
        f"{num(min(p), 1)} and {num(max(p), 1)}%",
        "windows.json",
        "all other hours, six ways of cutting and the windows fixed at the clock time: smallest and largest estimate; every range lies above zero",
    )
    for w in (4, 6, 8):
        add(
            f"st_away_w{w}",
            rise(S[AWAY][f"{w} weeks"], 1),
            "steps.json",
            f"all other hours, {w} weeks on each side of the switch: rise",
        )
    NL = L("new_laws")
    for key, law in (("law", "both laws"), ("law87", "1987, April"), ("law07", "2007, March")):
        for q, k in (("tot", "whole day"), ("near", NEAR), ("away", AWAY)):
            add(
                f"{key}_{q}",
                both(NL[law][k], 1),
                "new_laws.json",
                f"United States, weeks that a new law gave to DST against the weeks beside them, {law}, {k}",
            )
    for q, k in (("tot", "whole day"), ("away", AWAY)):
        add(
            f"law_2006_{q}",
            both(NL["both laws, years until 2006"][k], 1),
            "new_laws.json",
            f"both laws, the first comparison with the years until 2006, {k}",
        )
    EQ = L("equal_days")
    for key, k in (
        ("eq_near", "around sunset and around sunrise"),
        ("eq_away", AWAY),
        ("eq_tot", "whole day"),
        ("eq_mid", "midday and afternoon"),
    ):
        add(
            key,
            both(EQ[k]["together"], 1),
            "equal_days.json",
            f"equal days of the year, Great Britain and the continent, {k}",
        )
    add(
        "eq_mid_co",
        both(EQ["midday and afternoon"][CONTINENT], 1),
        "equal_days.json",
        "the same, midday and afternoon, the continent",
    )
    weak = [
        L("windows")[f"{AWAY} without midday, against midday"]["together"],
        NL["both laws"][AWAY],
        EQ[AWAY]["together"],
    ]
    assert all(ends(r)[0] < 0 < ends(r)[1] for r in weak)
    add(
        "away_weak",
        f"{num(min(P(r['log']) for r in weak), 1)} to {num(max(P(r['log']) for r in weak), 1)}",
        "windows.json, new_laws.json, equal_days.json",
        "all other hours: against midday, weeks of the new US laws, same days of the year; smallest and largest estimate, all three ranges include zero, %",
    )
    add(
        "tot_low",
        num(ends(S["whole day"]["together"])[0], 1),
        "steps.json",
        "whole day, lower end of the range, all countries, %",
    )
    add(
        "st_away_cuts_low",
        num(min(ends(r["together"])[0] for r in v), 1),
        "windows.json",
        "the lowest end of these six ranges, %",
    )
    add(
        "st_away_cuts_n",
        word(sum(ends(r["together"])[0] > 0 for r in v)),
        "windows.json",
        "of these six ranges, those above zero",
    )
    WN = L("windows")
    every = p + [
        P(r["log"])
        for r in (
            *weak,
            *(S[AWAY][f"{w} weeks"] for w in (4, 6, 8)),
            WN[f"{AWAY} without midday"]["together"],
            WN[f"{AWAY}, -30 to 90, curved lines"]["together"],
            SM[AWAY]["together"],
        )
    ]
    add(
        "away_ways_all",
        f"{num(min(every), 1)} and {num(max(every), 1)}%",
        "steps.json, windows.json, new_laws.json, equal_days.json, season_model.json",
        "all other hours, all other ways of counting: smallest and largest estimate",
    )
    for key, k in (
        ("st_away_nomid", f"{AWAY} without midday"),
        ("st_away_mid", f"{AWAY} without midday, against midday"),
        ("st_away_curved", f"{AWAY}, -30 to 90, curved lines"),
        ("st_near_curved", f"{NEAR}, -30 to 90, curved lines"),
        ("tot_mid", "whole day without midday, against midday"),
    ):
        add(key, both(WN[k]["together"], 1), "windows.json", f"step at the switch, {k}")
    a, b = S["somebody on foot"]["together"], S["nobody on foot"]["together"]
    z = abs(a["log"] - b["log"]) / np.hypot(a["se"], b["se"])
    add(
        "foot_diff_P",
        num(math.erfc(z / math.sqrt(2)), 3),
        "steps.json",
        "whole day, somebody on foot against nobody on foot: P of the difference",
    )
    TA, share = L("traffic")["change"], S["of 1,000"]
    others = ("late evening", "rest of the night", "forenoon", "midday and afternoon")
    w = np.array([share[k]["share"] for k in others]) / sum(share[k]["share"] for k in others)
    change, error = (np.array([TA[f"{k}, share of the day"][q] for k in others]) for q in ("log", "se"))
    traffic = dict(log=float(np.log((w * np.exp(change)).sum())), se=float(np.hypot.reduce(w * error)))
    add(
        "tr_other",
        rise(traffic, 1),
        "traffic.json, steps.json",
        "all other hours: rise of fatal crashes if they followed the American traffic in each part of the day",
    )
    add("tr_other_n", num(P(traffic["log"]), 0), "traffic.json, steps.json", "the same, estimate only, %")
    r = S[AWAY]["together"]
    add(
        "rate_other",
        both(dict(log=r["log"] - traffic["log"], se=float(np.hypot(r["se"], traffic["se"]))), 1),
        "traffic.json, steps.json",
        "all other hours: change of fatal crashes beyond that of the traffic",
    )
    from scipy.stats import t as student  # the main results with the groups of records as units

    for key, k in (("t_tot", "whole day"), ("t_away", AWAY), ("t_near", NEAR)):
        g = together([S[k][c] for c, _ in UNITS if c in S[k]])
        add(
            key,
            both(g | dict(se=g["se"] * student.ppf(0.975, g["k"] - 1) / 1.96), 1),
            "steps.json",
            f"step at the switch, {k}, six groups of records as units, t value",
        )
    add(
        "power80",
        num(100 * 2.8 * S["whole day"]["together"]["se"], 1),
        "steps.json",
        "whole day: change that would be found with 80% power, %",
    )
    IN = L("injuries")
    n = IN["crashes, 8 weeks on each side"]
    add(
        "inj_n",
        num(sum(n.values()) / 1e6, 2),
        "injuries.json",
        "crashes with somebody hurt or killed within eight weeks of the switches, Great Britain, France with Estonia and Lithuania, California, Brazil's highways, million",
    )
    for key, k in (
        ("inj_all", "whole day"),
        ("inj_set", "around sunset"),
        ("inj_late", "late evening"),
        ("inj_rise", "around sunrise"),
        ("inj_mid", "midday and afternoon"),
    ):
        add(
            key,
            both(IN[k]["together"], 1),
            "injuries.json",
            f"step at the switch, crashes with somebody hurt or killed, {k}",
        )
    add(
        "ksi_mid_rise",
        rise(S["killed or badly hurt, midday and afternoon"]["together"]),
        "steps.json",
        "step at the switch, midday and afternoon, crashes with a person killed or badly hurt: rise",
    )
    add(
        "inj_br",
        both(IN["whole day"]["Brazil"], 1),
        "injuries.json",
        "the same, whole day, Brazil's federal highways",
    )
    add(
        "inj_br_all",
        both(IN["all crashes on the highways"]["Brazil"], 1),
        "injuries.json",
        "Brazil's federal highways, all crashes, whole day",
    )
    add(
        "inj_fake",
        num(IN["at other dates"]["whole day"]["all"]["against_error"], 1),
        "injuries.json",
        "at dates without a switch: root mean square of the steps divided by the errors of the model",
    )
    for key, k in (
        ("st_mid", "midday and afternoon"),
        ("st_night", "rest of the night"),
        ("st_fore", "forenoon"),
    ):
        add(key, both(S[k]["together"], 1), "steps.json", f"step at the switch, {k}, all countries")
    for key, k in (("late", "late evening"), ("rise", "around sunrise")):
        add(
            f"st_{key}_us",
            rise(S[k]["United States"]),
            "steps.json",
            f"step at the switch, {k}, United States",
        )
        add(
            f"st_{key}_noUS",
            both(S[k]["without the United States"]),
            "steps.json",
            f"step at the switch, {k}, the other countries together",
        )
    add(
        "ksi_all",
        both(S["killed or badly hurt"]["together"], 1),
        "steps.json",
        "step at the switch, whole day, crashes with a person killed or badly hurt, Great Britain, continental Europe and Israel",
    )
    for q, k in (
        ("set", "around sunset"),
        ("late", "late evening"),
        ("rise", "around sunrise"),
        ("mid", "midday and afternoon"),
    ):
        add(f"ksi_{q}", both(S[f"killed or badly hurt, {k}"]["together"], 1), "steps.json", f"the same, {k}")
        add(
            f"st_{q}_co",
            both(S[k][CONTINENT], 1),
            "steps.json",
            f"step at the switch, {k}, fatal crashes, {CONTINENT}",
        )
    WI = L("winters")
    r, C2 = WI["together"], WI["cases"]
    add(
        "w_all",
        both(r, 1),
        "winters.json",
        "whole winters, road deaths, clock ahead against not ahead, all cases together",
    )
    add(
        "w_winters",
        str(r["winters_ahead"]),
        "winters.json",
        "winters with the clock ahead in these cases, every winter of a country counted once",
    )
    add(
        "w_winters_places",
        str(sum(C2[k]["winters_ahead"] for k in C2 if k not in WI["apart"])),
        "winters.json",
        "the same, counted apart for every case",
    )
    add("W_winters", word(r["winters_ahead"]).capitalize(), "winters.json", "the same in words")
    add("w_cases", word(r["cases"]), "winters.json", "cases")
    add("w_countries", word(r["countries"]), "winters.json", "countries they come from")
    add(
        "w_deaths",
        f"{r['deaths_ahead']:,}",
        "winters.json",
        "road deaths in the winters with the clock ahead",
    )
    add(
        "w_bound",
        word(int(round(max(abs(v) for v in ends(r))))),
        "winters.json",
        "the larger end of the range, rounded, per cent",
    )
    W2 = [v["change"] for v in L("winter_two_hours").values() if v["crashes"] > 5000]
    add(
        "w_two_hours",
        f"{num(-max(W2), 1)} to {num(-min(W2), 1)}%",
        "winter_two_hours.json",
        "fall of winter deaths if only the evening and the morning hour changed, by country",
    )
    g = r | dict(se=r["se"] * student.ppf(0.975, r["k"] - 1) / 1.96)
    add("t_w", both(g, 1), "winters.json", "whole winters, all cases together, t value")
    v = [P(q["log"]) for q in WI["one left out"].values()]
    add("w_lo", num(min(v), 1), "winters.json", "one case left out, lowest estimate, %")
    add("w_hi", num(max(v), 1), "winters.json", "one case left out, highest estimate, %")
    q = WI["scatter between the cases"]
    apart = ("Namibia", "Mexico, Chihuahua, 1990")
    left = {k: v for k, v in WI["one left out"].items() if not k.startswith(apart)}
    assert len(left) == len(WI["one left out"]) - 2
    add(
        "w_no_namibia",
        both(next(v for k, v in WI["one left out"].items() if k.startswith("Namibia")), 1),
        "winters.json",
        "without Namibia",
    )
    add(
        "w_without_two",
        both(WI["without the two that stand apart"], 1),
        "winters.json",
        "without Namibia and Chihuahua until 1998",
    )
    add(
        "w_without_late",
        both(WI["without the five cases found last"], 1),
        "winters.json",
        "without Belarus, Kyrgyzstan, Georgia, Armenia and Lithuania, the cases found last",
    )
    add(
        "w_df", word(q["freedom"]), "winters.json", "degrees of freedom of the t value for all cases together"
    )
    add(
        "w_lo_other",
        num(min(P(q["log"]) for q in left.values()), 1),
        "winters.json",
        "any other case left out, lowest estimate, %",
    )
    add(
        "w_hi_other",
        num(max(P(q["log"]) for q in left.values()), 1),
        "winters.json",
        "any other case left out, highest estimate, %",
    )
    add(
        "w_Q",
        f"Q = {num(q['Q_errors_not_widened'], 1)}, {q['freedom']} degrees of freedom, P = {num(q['P_errors_not_widened'], 3)}",
        "winters.json",
        "scatter between the cases, errors not widened",
    )
    add(
        "w_new",
        f"{num(q['one_more_case'][0])} to {num(q['one_more_case'][1])}%",
        "winters.json",
        "range in which one more case would be expected",
    )
    v = [P(q["log"]) for q in WI["other choices"].values()]
    assert all(ends(q)[0] < 0 < ends(q)[1] for q in WI["other choices"].values())
    add(
        "w_alt",
        f"{num(min(v), 1)} to {num(max(v), 1)}%",
        "winters.json",
        "estimates with other months of reference and other numbers of neighbouring winters",
    )
    add("w_alt_text", f"{num(min(v), 1)} and {num(max(v), 1)}%", "winters.json", "the same")
    B2 = WI["made-up changes by record"]
    add(
        "w_fake_free",
        str(sum(v["without_overlap"] for v in B2.values())),
        "winters.json",
        "of the made-up changes, those that do not overlap",
    )
    gb = next(v for k, v in C2.items() if k.startswith("Great Britain"))
    add(
        "w_gb_before",
        num(P(gb["against the winters before"]), 0),
        "winters.json",
        "Great Britain, winters ahead against the winters before, %",
    )
    add(
        "w_gb_after",
        num(P(gb["against the winters after"]), 0),
        "winters.json",
        "Great Britain, winters ahead against the winters after, %",
    )
    add("w_fake", str(WI["made_up"]["changes"]), "winters.json", "made-up changes inside long stretches")
    add(
        "w_fake_ratio",
        num(WI["made_up"]["against_error"], 2),
        "winters.json",
        "root mean square of the steps found there, divided by their errors",
    )
    add(
        "w_plain",
        both(WI["together, without temperature and feasts"], 1),
        "winters.json",
        "the same without taking out temperature and feasts",
    )
    add(
        "w_plain_ratio",
        num(WI["made_up, without temperature and feasts"]["against_error"], 2),
        "winters.json",
        "made-up changes without them, estimate divided by error",
    )
    add(
        "w_shortage",
        both(WI["with_shortage"], 1),
        "winters.json",
        "with the places whose clock was moved because energy was short",
    )
    for key, start in (
        ("w_gb", "Great Britain"),
        ("w_ru", "Russia"),
        ("w_tu84", "Turkey, 1978"),
        ("w_tu", "Turkey, since"),
        ("w_na", "Namibia"),
        ("w_ma", "Morocco"),
        ("w_ch", "Chile"),
        ("w_us", "United States"),
        ("w_pt", "Portugal"),
        ("w_by", "Belarus"),
        ("w_kg", "Kyrgyzstan"),
        ("w_mx98", "Mexico, Chihuahua, 1990"),
    ):
        k = [c for c in C2 if c.startswith(start)]
        if k:
            add(key, both(C2[k[0]], 0), "winters.json", f"whole winters, {k[0]}")
    MA = L("morocco_hours")
    for key, k in (
        ("ma_ev", "fatal, 17 to 19"),
        ("ma_ev_any", "crashes, 17 to 19"),
        ("ma_mo_any", "crashes, 5 to 9"),
        ("ma_nine_any", "crashes, 9 to 10"),
        ("ma_mo", "fatal, 5 to 9"),
        ("ma_night", "fatal, 21 to 24"),
    ):
        r = MA[k]
        add(
            key,
            (fall if r["log"] < 0 else rise)(r),
            "morocco_hours.json",
            f"Morocco, share of the day, {k} h, after the law of 2018 against before: {'fall' if r['log'] < 0 else 'rise'}",
        )
        add(
            key + "_shares",
            f"{num(100 * r['share_before'], 1)} to {num(100 * r['share_after'], 1)}%",
            "morocco_hours.json",
            "the same, share before and after",
        )
        add(
            key + "_inside",
            f"{num(r['inside_before'])}% and {num(r['inside_after'])}%",
            "morocco_hours.json",
            "the same, change inside the years before and inside the years after",
        )
        add(
            key + "_dark",
            f"{num(100 * r['dark_before'])} to {num(100 * r['dark_after'])}%",
            "morocco_hours.json",
            "share of the minutes of these hours in which the sun is down, before and after",
        )
    v = MA["fatal, single clock hours from 10 to 16 h, change in %"]
    add(
        "ma_single",
        f"{num(min(v))} to {num(max(v))}%",
        "morocco_hours.json",
        "Morocco, share of single clock hours from 10 to 16 h in the fatal crashes: smallest and largest change",
    )
    add(
        "ma_ev_light",
        num(-MA["fatal, 17 to 19"]["light_alone"]),
        "morocco_hours.json, countries.json",
        "fall of the share of 17 to 19 h if light had the effect found in the other countries, %",
    )
    MG = L("moved_for_good")
    for key, group in (
        ("good_p", "ten regions against all others"),
        ("good_e", "seven moved regions of the east against these twelve"),
    ):
        for tail, k in (
            ("before", "2016, before the change"),
            ("after", "2016, after the change"),
            ("2022", "2022"),
            ("2025", "2025"),
        ):
            add(
                f"{key}_{tail}",
                num(P(MG["by period"][group][k])),
                "moved_for_good.json",
                f"Russia, {group}, {k}, against the same months of 2015, %",
            )
    for key, k in (("good_all", "all year"), ("good_winter", "winter")):
        add(
            key,
            both(MG[k], 0),
            "moved_for_good.json",
            f"ten Russian regions ahead for good since 2016, level of fatal crashes, {k}",
        )
        add(
            key + "_scatter",
            num(P(MG[k]["scatter_of_made_up_sets"]), 1),
            "moved_for_good.json",
            "scatter of 40 sets of ten regions without a change, %",
        )
    D2 = L("whole_day")
    for key, k in (
        ("both", "all"),
        ("both_noUS", "without the United States"),
        ("both_foot", "on foot"),
        ("both_other", "not on foot"),
    ):
        add("tot_" + key, both(D2[k]["both"], 1), "whole_day.json", f"whole day, both designs together, {k}")
    add(
        "tot_both_abs",
        both(D2["all"]["both"], 1).replace("(", "(95% CI "),
        "whole_day.json",
        "the same, all, for the abstract",
    )
    c = [v for k, v in D2.items() if k.startswith("correlation")]
    add(
        "both_corr",
        f"{num(min(c), 2)} to {num(max(c), 2)}",
        "whole_day.json",
        "correlation of the two designs in the four countries that are in both",
    )
    RF = L("registers_on_foot")
    add(
        "reg_foot",
        both(RF["on foot"]["together"], 1),
        "registers_on_foot.json",
        "road deaths by month, people on foot, registers that say who was killed",
    )
    add("reg_other", both(RF["not on foot"]["together"], 1), "registers_on_foot.json", "the same, all others")
    add(
        "reg_foot_n",
        word(RF["on foot"]["together"]["registers"]),
        "registers_on_foot.json",
        "registers that say who was killed",
    )
    add(
        "reg_foot_deaths",
        f"{RF['on foot']['together']['deaths']:,}",
        "registers_on_foot.json",
        "deaths of people on foot in them",
    )
    add(
        "tot_noUS",
        both(day["without the United States"], 1),
        "steps.json",
        "step at the switch, whole day, without the United States",
    )
    add(
        "us_h2",
        rise(S["hour +2 from sunset"]["United States"]),
        "steps.json",
        "United States, 2 to 3 hours after sunset, number of fatal crashes: rise",
    )
    W = S["of 1,000"]
    add(
        "near_pct",
        num(abs(W[NEAR]["change"]) / 10, 1),
        "steps.json",
        "fall of all fatal crashes if only the hours around sunset and sunrise changed, %",
    )
    for key, k in (
        ("bal_set", "around sunset"),
        ("bal_late", "late evening"),
        ("bal_rise", "around sunrise"),
        ("bal_near", NEAR),
        ("bal_away", AWAY),
    ):
        add(
            key,
            per(W[k]),
            "steps.json",
            f"of 1,000 fatal crashes, {k}: {'fewer' if W[k]['change'] < 0 else 'more'} with the clock ahead",
        )
        add(key + "_n", num(abs(W[k]["change"])), "steps.json", "the same, estimate only")
    add(
        "bal_rest",
        num(sum(W[k]["change"] for k in ("forenoon", "rest of the night", "midday and afternoon"))),
        "steps.json",
        "of 1,000 fatal crashes, more in the other parts of the day together",
    )
    add(
        "bal_left",
        num(100 * W["whole day"]["low"] / W[NEAR]["change"]),
        "steps.json",
        "share of the gain around sunset and sunrise that could be left at the end of the range for the whole day, %",
    )
    add(
        "bal_sum",
        num(W["sum of the parts"]),
        "steps.json",
        "of 1,000 fatal crashes, sum of the changes of the six parts",
    )
    for key, k in (("tot_foot", "somebody on foot"), ("tot_other", "nobody on foot")):
        add(
            key, both(S[k]["together"], 1), "steps.json", f"whole day, step at the switch, {k}, all countries"
        )
    foot = S["somebody on foot"]
    for key, k in (
        ("foot_us", "United States"),
        ("foot_noUS", "without the United States"),
        ("foot_spring", "spring"),
        ("foot_autumn", "autumn"),
    ):
        add(
            "tot_" + key,
            both(foot[k], 1),
            "steps.json",
            f"whole day, step at the switch, somebody on foot, {k}",
        )
    for key, k in (
        ("gb_all", "killed or badly hurt"),
        ("gb_all_foot", "killed or badly hurt, on foot"),
        ("gb_all_other", "killed or badly hurt, nobody on foot"),
    ):
        add(
            key,
            both(S[k]["Great Britain"], 1),
            "steps.json",
            f"whole day, step at the switch, Great Britain, {k}",
        )
    add(
        "lamp_mid",
        " to ".join(
            num(np.exp(-Q["somebody on foot"][c]["log"]))
            for c in sorted(("25 to 50%", "50 to 75%"), key=lambda c: -Q["somebody on foot"][c]["log"])
        ),
        "street_lighting.json",
        "crashes with somebody on foot in the evening hour, dark for light, the two classes of places between, times",
    )
    for key, k in (("week_us", "United States"), ("week_all", "together")):
        add(
            key,
            rise(S["first week after the clock goes forward"][k], 1),
            "steps.json",
            f"first week after the clock goes forward, {k}: rise of fatal crashes",
        )
    add(
        "week_all_both",
        both(S["first week after the clock goes forward"]["together"], 1),
        "steps.json",
        "first week after the clock goes forward, all countries",
    )
    add(
        "week_noUS",
        both(S["first week after the clock goes forward"]["without the United States"], 1),
        "steps.json",
        "first week after the clock goes forward, without the United States",
    )
    add(
        "week_back",
        both(S["first week after the clock goes back"]["together"], 1),
        "steps.json",
        "first week after the clock goes back, all countries",
    )
    add(
        "week_n",
        str(S["switches"]["United States"][0]),
        "steps.json",
        "switches forward in the United States",
    )
    F = L("steps_made_up")
    add(
        "fake_n",
        str(F["whole day"]["all"]["dates"]),
        "steps_made_up.json",
        "dates without a switch at which the design was tried",
    )
    add(
        "fake_ratio",
        num(F["whole day"]["all"]["against_error"], 1),
        "steps_made_up.json",
        "root mean square of the steps found there, divided by their errors, whole day",
    )
    add(
        "fake_ksi",
        num(F["killed or badly hurt"]["all"]["against_error"], 1),
        "steps_made_up.json",
        "the same, crashes with a person killed or badly hurt",
    )
    add(
        "fake_ksi_n",
        str(F["killed or badly hurt"]["all"]["dates"]),
        "steps_made_up.json",
        "dates at which this was tried",
    )
    add(
        "fake_away",
        num(F[AWAY]["all"]["against_error"], 1),
        "steps_made_up.json",
        "the same, all hours but those around sunset and sunrise",
    )
    add(
        "fake_us",
        num(P(F["whole day"]["United States"]["scatter"]), 1),
        "steps_made_up.json",
        "root mean square of these steps, United States, whole day, %",
    )
    A = L("april")
    for key, k in (
        ("april_winter", "January to March"),
        ("april_summer", "May to August"),
        ("april_near", "the four weeks on each side"),
    ):
        add(key, both(A[k], 1), "april.json", f"United States, April since the law of 1987, beside {k}")
    add(
        "drift_winter",
        rise(A["share of the year, January to March"], 1),
        "april.json",
        "United States, share of January to March in the year's fatal crashes, 1987 to 2003 against 1976 to 1986: rise",
    )
    add(
        "drift_summer",
        fall(A["share of the year, May to August"], 1),
        "april.json",
        "United States, share of May to August: fall",
    )
    R = L("registers")
    single = {
        k: v
        for k, v in R.items()
        if isinstance(v, dict) and "models" in v and not k.endswith("one change") and k not in APART
    }
    in_winters = {
        v["record"].split(",")[0]
        for v in L("winters")["cases"].values()
        if v["record"] not in ("Colombia", "United States")
    }
    rest = [v for k, v in single.items() if k.split(",")[0] not in in_winters]
    add(
        "reg_rest",
        both(together(rest), 1),
        "registers.json, winters.json",
        "road deaths by month, registers of countries that have no whole winter in the comparison of winters",
    )
    weight = {k: 1 / v["se"] ** 2 for k, v in single.items()}
    add(
        "reg_shared",
        num(100 * sum(w for k, w in weight.items() if k.split(",")[0] in in_winters) / sum(weight.values())),
        "registers.json, winters.json",
        "part of the weight of the registers that lies in countries with whole winters, %",
    )
    add(
        "reg",
        both(R["together"], 1),
        "registers.json",
        "whole day, road deaths by month, all registers together",
    )
    add(
        "reg_abs",
        both(R["together"], 1).replace("(", "(95% CI "),
        "registers.json",
        "the same, for the abstract",
    )
    add("reg_n", str(R["together"]["registers"]), "registers.json", "registers used")
    add("reg_countries", str(R["together"]["countries"]), "registers.json", "countries they come from")
    add("reg_countries_word", word(R["together"]["countries"]), "registers.json", "the same in words")
    for key, k in (
        ("reg_all", "together with the three shown apart"),
        ("reg_else", "together, countries without switches in the crash records"),
        ("reg_once_all", "together, American states with one change"),
        ("reg_once", "United States, 1962 to 1973, states with one change"),
    ):
        add(key, both(R[k], 1), "registers.json", f"whole day, road deaths by month: {k}")
    add("reg_deaths", f"{R['together']['deaths']:,}", "registers.json", "road deaths in these registers")
    add("reg_million", num(R["together"]["deaths"] / 1e6, 1), "registers.json", "the same, million")
    for c, k in (
        ("Brazil", "br"),
        ("Mexico", "me"),
        ("United States, 1962 to 1973", "us62"),
        ("United States, 1975 to 2024", "us75"),
        ("Chile", "ch"),
        ("France", "fr"),
        ("Turkey", "tu"),
        ("Great Britain", "gb"),
        ("Russia", "ru"),
        ("Morocco", "ma"),
        ("Namibia", "na"),
        ("Jordan", "jo"),
        ("Colombia", "co"),
        ("Iran", "ir"),
        ("Australia, 1969 to 1978", "au70"),
    ):
        add("reg_" + k, both(R[c], 1), "registers.json", f"whole day, road deaths by month, {c}")
    add(
        "reg_else_n",
        word(R["together, countries without switches in the crash records"]["countries"]),
        "registers.json",
        "countries of the registers that are not among those of the switches",
    )
    share = R["share of the weight, countries of the switches"]
    tested = ("United States", "Mexico", "Brazil", "Australia")
    add(
        "reg_tested",
        num(100 * sum(share[c] for c in tested)),
        "registers.json",
        "share of the weight of the registers that lies in the four countries with the test of independence, %",
    )
    add(
        "reg_untested",
        num(100 * sum(v for c, v in share.items() if c not in tested)),
        "registers.json",
        "the same, the other countries that are in both designs, %",
    )
    M2 = L("registers_midday")
    add(
        "reg_mid",
        both(M2["midday and afternoon"]["together"], 1),
        "registers_midday.json",
        "the models of the registers for fatal crashes at midday and in the afternoon, four countries",
    )
    add(
        "reg_mid_day",
        both(M2["whole day"]["together"], 1),
        "registers_midday.json",
        "the same for the whole day in the same records",
    )
    ratio = R["Iran"]["months 1 to 6 for each death in months 7 to 10"]
    with_dst = [v for y, v in ratio.items() if y not in ("1385", "1386")]
    add(
        "iran_without",
        " and ".join(num(ratio[y], 2) for y in ("1385", "1386")),
        "registers.json",
        "Iran, deaths in months 1 to 6 of the Persian year for each death in months 7 to 10, the two years without DST",
    )
    add(
        "iran_with",
        f"{num(min(with_dst), 2)} to {num(max(with_dst), 2)}",
        "registers.json",
        "the same, four years with DST",
    )
    A = L("totals")
    nine = [A[k]["together"] for k in A if k != "mean of the nine"]
    add(
        "nine",
        both(A["mean of the nine"]["together"], 1),
        "totals.json",
        "all fatal crashes a week, years with and without DST compared, four countries, mean of nine models",
    )
    add(
        "nine_lo",
        num(max(P(r["log"]) for r in nine), 1),
        "totals.json",
        "smallest fall of the nine models, %",
    )
    add(
        "nine_hi", num(min(P(r["log"]) for r in nine), 1), "totals.json", "largest fall of the nine models, %"
    )
    add(
        "nine_mid",
        both(L("totals_midday")["mean of the nine"]["together"], 1),
        "totals_midday.json",
        "the same comparison for midday and afternoon, whose light no law touches",
    )
    add(
        "nine_clear",
        word(sum(ends(r)[1] < 0 for r in nine)),
        "totals.json",
        "of the nine, models with an interval below no change",
    )
    X = L("other_laws")
    add(
        "us_year",
        num(X["killed_a_year"], 0),
        "other_laws.json",
        "United States without Alaska, Arizona and Hawaii: people killed a year, 2015 to 2024 without 2020 and 2021",
    )
    base = X["killed_a_year_on_standard_days_1998_1999"]
    add(
        "std_1998",
        f"{base:,.0f}",
        "other_laws.json",
        "the same states: people killed a year on days on standard time, 1998 and 1999",
    )
    add("coate_share", num(100 * 366 / base, 1), "other_laws.json", "366 lives as a share of these, %")
    add(
        "summer_share",
        num(100 * X["share_june_to_august"]),
        "other_laws.json",
        "people killed on the days now on DST: share of June to August, %",
    )
    add(
        "winter_share",
        num(100 * X["share_december_to_february"]),
        "other_laws.json",
        "people killed on the days now on standard time: share of December to February, %",
    )
    for law, key in (("DST all year", "dst"), ("standard time all year", "std")):
        r = X[f"{law}, effects of United States"]
        for q, k in (
            ("set", "around sunset"),
            ("late", "late evening"),
            ("rise", "around sunrise"),
            ("all", "all"),
        ):
            add(
                f"{key}_{q}_now",
                num(r[k]["killed_now"]),
                "other_laws.json",
                f"United States, days that {law} would change: people killed a year now, {k}",
            )
            add(
                f"{key}_{q}",
                per(dict(change=r[k]["change"], low=r[k]["low"], high=r[k]["high"])),
                "other_laws.json",
                f"{law}: people killed a year, {k}, {'fewer' if r[k]['change'] < 0 else 'more'}",
            )
            add(f"{key}_{q}_n", num(abs(r[k]["change"])), "other_laws.json", "the same, estimate only")
        add(
            f"{key}_all_low",
            num(abs(r["all"]["low"])),
            "other_laws.json",
            f"{law}: the largest saving of lives inside the range, whole day, effects of United States",
        )
        for who, tail in (("United States", ""), ("all countries", "5")):
            q = X[f"{law}, effects of {who}"]["all"]
            add(
                f"{key}_all{tail}_text",
                f"{num(abs(q['change']))} {'fewer' if q['change'] < 0 else 'more'} ({num(abs(q['low']))} fewer to {num(abs(q['high']))} more)",
                "other_laws.json",
                f"{law}: people killed a year over the whole day, effects of {who}",
            )
    q = X["DST all year, by whole winters of other countries"]
    add(
        "dst_winters",
        f"{num(abs(q['change']))} {'fewer' if q['change'] < 0 else 'more'} ({num(abs(q['low']))} fewer to {num(abs(q['high']))} more)",
        "other_laws.json",
        "DST all year: people killed a year in the United States, whole day, by the whole winters of other countries",
    )
    for law, key in (("DST all year", "dst"), ("standard time all year", "std")):
        for tail, k in (("near", NEAR), ("away", AWAY)):
            r = X[f"{law}, effects of United States"][k]
            add(
                f"{key}_{tail}",
                per(r),
                "other_laws.json",
                f"{law}: people killed a year, {k}, {'fewer' if r['change'] < 0 else 'more'}",
            )
    H3 = {c: v for c, v in L("first_dark_hour").items() if c != "all"}
    shares, foot = [100 * v["share"] for v in H3.values()], [100 * v["on_foot"] for v in H3.values()]
    add(
        "fdh",
        f"{num(min(shares))} to {num(max(shares))}%",
        "first_dark_hour.json",
        "share of the hour after the true sunset in all fatal crashes, by country",
    )
    add(
        "fdh_foot",
        f"{num(min(foot))} to {num(max(foot))}%",
        "first_dark_hour.json",
        "share of these crashes in which somebody on foot was hit, by country",
    )
    DK, whole = L("darkness"), lambda v: num(100 * v)
    share = lambda r, k: f"{num(100 * r['share'], k)}% ({span(100 * r['low'], 100 * r['high'], k)}%)"
    each = lambda g: [v["share"] for c, v in DK[g]["main"].items() if c != "together"]
    for key, g, k in (("all", "all", 1), ("foot", "somebody on foot", 0), ("other", "nobody on foot", 1)):
        r = DK[g]["main"]["together"]
        add(
            f"dk_{key}",
            share(r, k),
            "darkness.json",
            f"added risk in the dark over the whole day, as a share of fatal crashes, {g}, median of the countries",
        )
        add(
            f"dk_{key}_range",
            f"{num(100 * min(each(g)), k)} to {num(100 * max(each(g)), k)}%",
            "darkness.json",
            "the same, lowest and highest country, each with its own effect",
        )
        add(
            f"dk_{key}_dark",
            whole(r["in_the_dark"]),
            "darkness.json",
            "the same crashes that happen in the dark, median of the countries, %",
        )
        ways = [
            DK[g][n]["together"]["share"]
            for n in (
                "dark from sunset on",
                "dark from 45 minutes after sunset",
                "the night like the evening",
                "from places",
            )
        ]
        add(
            f"dk_{key}_ways",
            f"{num(100 * min(ways), k)} to {num(100 * max(ways), k)}%",
            "darkness.json",
            "the same with other definitions of the dark, with the night like the evening, and from places alone",
        )
        add(
            f"dk_day_{key}",
            share(DK[g]["without the night"]["together"], k),
            "darkness.json",
            f"the same without the hours from 22:00 to 5:00, {g}",
        )
        add(
            f"bp_day_{key}",
            share(DK[g]["from places, without the night"]["together"], k),
            "darkness.json",
            f"added risk in the dark without the hours from 22:00 to 5:00, {g}, by the ratios found between places",
        )
        add(
            f"bp_{key}",
            share(DK[g]["from places"]["together"], k),
            "darkness.json",
            f"added risk in the dark over the whole day, {g}, by the ratios found between places",
        )
    add(
        "dk_all_abs",
        share(DK["all"]["main"]["together"], 0),
        "darkness.json",
        "added risk in the dark as a share of all fatal crashes, rounded for the abstract",
    )
    add(
        "dk_all_n",
        num(100 * DK["all"]["main"]["together"]["share"], 0),
        "darkness.json",
        "added risk in the dark as a share of all fatal crashes, %",
    )
    add(
        "dk_foot_n",
        num(100 * DK["somebody on foot"]["main"]["together"]["share"], 0),
        "darkness.json",
        "the same, somebody on foot, %",
    )
    add(
        "dk_one_in",
        word(round(1 / DK["all"]["main"]["together"]["share"])),
        "darkness.json",
        "one fatal crash in ...",
    )
    add(
        "dk_world",
        f"{round(1.16e6 * DK['all']['main']['together']['share'], -4):,.0f}",
        "darkness.json",
        "the same share of 1.16 million deaths a year",
    )
    add(
        "dk_world_range",
        f"{round(1.16e6 * min(each('all')), -3):,.0f} to {round(1.16e6 * max(each('all')), -3):,.0f}",
        "darkness.json",
        "with the share of the lowest and the highest country",
    )
    r = DK["United States, killed a year"]
    add(
        "dk_us",
        f"{round(r['number'], -1):,.0f} ({round(r['low'], -1):,.0f}–{round(r['high'], -1):,.0f})",
        "darkness.json",
        "United States, added risk in the dark in people killed a year, 2015 to 2024 without 2020 and 2021",
    )
    add(
        "dk_us_part",
        num(100 * r["number"] / r["all"]),
        "darkness.json",
        "the same as a part of all people killed, %",
    )
    add(
        "dk_us_foot",
        share(DK["somebody on foot"]["main"]["United States"], 0),
        "darkness.json",
        "United States, added risk in the dark as a share of the fatal crashes with somebody on foot",
    )
    # the toll of the dark over the years, and the same hour in light and in dark
    Y, SH, ten = L("darkness_by_year"), L("darkness_same_hour"), lambda v: f"{round(v, -1):,.0f}"
    U, G = Y["United States"], SH["United States"]
    file, years = "darkness_by_year.json", lambda r: "–".join(str(v) for v in r["years"])
    less = lambda r: (
        f"{100 * (1 - r['ratio']):.0f}% ({100 * (1 - r['high']):.0f}–{100 * (1 - r['low']):.0f}%)"
    )
    more = lambda r: (
        f"{100 * (r['ratio'] - 1):.0f}% ({100 * (r['low'] - 1):.0f}–{100 * (r['high'] - 1):.0f}%)"
    )
    others = {c: r for c, r in Y.items() if c != "United States"}
    fell = [c for c, r in others.items() if r["change"]["high"] < 1]
    rose = [c for c, r in others.items() if r["change"]["low"] > 1]
    means = np.convolve(U["added"], np.ones(3) / 3, "valid")
    assert means.argmax() >= len(means) - 3  # the latest years are the highest
    add("yr_all", word(len(Y)), file, "countries with ten years or more on record, with the United States")
    add("yr_others", word(len(others)), file, "other countries with ten years or more on record")
    add("yr_fell", word(len(fell)), file, "of these, countries in which the toll of the dark fell clearly")
    all_deaths = lambda r: (
        sum(r["killed"][-3:]) / sum(r["killed"][:3])
    )  # people killed on the road, last against first
    faster = [c for c in fell if Y[c]["change"]["ratio"] < all_deaths(Y[c])]
    add(
        "yr_faster",
        word(len(faster)),
        file,
        "of these, countries in which it fell faster than all road deaths",
    )
    add(
        "yr_us_since_first",
        more(U["change"]),
        file,
        "United States: rise from the first to the last three years",
    )
    add(
        "yr_us_all_fell",
        num(100 * (1 - all_deaths(U))),
        file,
        "United States: fall of all road deaths meanwhile, %",
    )
    add("yr_rose", ", ".join(rose), file, "countries in which it rose clearly, beside the United States")
    add(
        "yr_us_first",
        ten(U["first"]["number"]),
        file,
        "United States, lives a year added by the dark, first three years",
    )
    add("yr_us_first_years", years(U["first"]), file, "the first three years")
    add("yr_us_low", ten(U["lowest"]["number"]), file, "the same, lowest three years in a row")
    add("yr_us_low_years", years(U["lowest"]), file, "the lowest three years in a row")
    add(
        "yr_us",
        f"{ten(U['last']['number'])} ({ten(U['last']['low'])}–{ten(U['last']['high'])})",
        file,
        "the same, last three years",
    )
    add("yr_us_n", ten(U["last"]["number"]), file, "the same without the range")
    add("yr_us_years", years(U["last"]), file, "the last three years")
    add("yr_us_rise", more(U["since the lowest"]), file, "rise since the lowest three years")
    head = U["last"]["per_million"] / U["lowest"]["per_million"] / U["since the lowest"]["ratio"]
    add(
        "yr_us_rise_head",
        more({k: v * head for k, v in U["since the lowest"].items()}),
        file,
        "the same per head",
    )
    add("yr_us_rise_head_n", num(100 * (U["since the lowest"]["ratio"] * head - 1)), file, "the same, %")
    add("yr_us_share", num(100 * U["last"]["share"]), file, "part of all people killed, last three years, %")
    add(
        "yr_us_share_low", num(100 * U["lowest"]["share"]), file, "part of all people killed, lowest years, %"
    )
    for key, k in (("first", "first"), ("low", "lowest")):
        add(
            f"yr_us_million_{key}",
            num(U[k]["per_million"], 1),
            file,
            f"lives a year per million people, United States, {k} three years",
        )
    since = {c: r["since 2008 to 2010"] for c, r in others.items() if "since 2008 to 2010" in r}
    add(
        "yr_common", word(len(since)), file, "other countries on record from 2008 to 2010 until 2022 or later"
    )
    assert all(r["ratio"] < 1 for r in since.values())  # it fell in all of them
    add(
        "yr_common_clear",
        word(sum(r["high"] < 1 for r in since.values())),
        file,
        "in how many of them clearly",
    )
    add("yr_pl_common", less(since["Poland"]), file, "Poland: fall since 2008 to 2010")
    G0 = Y["Great Britain"]
    for key, r in (("us", U), ("gb", G0)):
        add(
            f"yr_{key}_1980",
            num(r["around 1980"]["per_million"], 1),
            file,
            f"lives a year per million people, 1979 to 1981, {key.upper()}",
        )
    gap = (1 - G0["last"]["per_million"] / U["last"]["per_million"]) * U["last"]["number"]
    add(
        "yr_gap",
        f"{round(gap, -2):,.0f}",
        file,
        "fewer lives a year in the United States if darkness cost as many per head as in Great Britain",
    )
    add(
        "yr_fifth",
        num(U["last"]["per_million"] / G0["last"]["per_million"], 1),
        file,
        "ratio of the two rates",
    )
    add(
        "yr_us_million",
        num(U["last"]["per_million"], 1),
        file,
        "lives a year per million people, United States",
    )
    for key, c in (("gb", "Great Britain"), ("pl", "Poland"), ("ru", "Russia")):
        add(f"yr_{key}", less(Y[c]["change"]), file, f"{c}: fall from the first to the last three years")
        add(f"yr_{key}_years", years(Y[c]["first"]), file, f"{c}: the first three years")
        add(
            f"yr_{key}_million",
            num(Y[c]["last"]["per_million"], 1),
            file,
            f"{c}: lives a year per million people",
        )
    for key, c in (("br", "Brazil"), ("il", "Israel")):
        r = Y[c]["change"]
        add(
            f"yr_{key}",
            f"{num(100 * (r['ratio'] - 1))}% ({span(100 * (r['low'] - 1), 100 * (r['high'] - 1))}%)",
            file,
            f"{c}: change from the first to the last three years",
        )
    file = "darkness_same_hour.json"
    for key, c, then in (("us", "United States", "lowest"), ("gb", "Great Britain", "first")):
        r = SH["the toll by the light that the police noted"][c]
        for name, short in (("noted by the police", "police"), ("computed", "computed")):
            add(
                f"yr_{key}_{short}",
                num(r[name], 2),
                file,
                f"{c}: killed in the dark in crashes with somebody on foot, last against {then} years, darkness {name}",
            )
    times = lambda r, n=1, word_=" ": (
        f"{np.exp(r['log']):.{n}f}{word_}({np.exp(r['log'] - 1.96 * r['se']):.{n}f}–{np.exp(r['log'] + 1.96 * r['se']):.{n}f})"
    )
    A = G["16 and over"]["periods"]
    add("sh_first", times(A[0]), file, "adults on foot, evening hour, dark against light, 1976 to 1986")
    add("sh_last", times(A[-1]), file, "the same, 2016 to 2024")
    for key, n in (("sh_ten", "16 and over"), ("sh_all_ten", "all ages"), ("sh_child_ten", "under 16")):
        add(key, both(G[n]["in ten years"]), file, f"change of this ratio in ten years, {n}")
    add(
        "sh_gb_ten",
        both(SH["Great Britain"]["all ages"]["in ten years"]),
        file,
        "the same, Great Britain, all ages",
    )
    r = SH["growth in the dark against light"]
    add(
        "sh_growth",
        times(r["states"], 2, " times "),
        file,
        "growth since 2005-2011 in dark against light half hours, by state",
    )
    add(
        "sh_growth_cells",
        times(r["cells of 4 degrees"], 2, " times "),
        file,
        "the same by cells of 4 degrees",
    )
    for key, h in (("day", "5:00 to 16:00"), ("evening", "16:00 to 22:00"), ("night", "22:00 to 5:00")):
        a, b = SH["deaths a year by hour"][h]
        add(
            f"sh_{key}",
            num(100 * (b / a - 1)),
            file,
            f"adults killed on foot a year, {h}, 2015-2024 against 2005-2011, %",
        )
    for key, k in (
        ("then", "share 1975 to 1979"),
        ("now", "share 2020 to 2024"),
        ("day", "of them by day, 1975 to 1979"),
        ("others_day", "of the others by day, 1975 to 1979"),
    ):
        add(f"sh_child_{key}", num(100 * SH["children"][k]), file, f"pedestrians killed, under 16: {k}, %")
    for key, h in (("light", "by day"), ("dark", "in the dark")):
        a, b = SH["deaths a year by light"][h]
        add(
            f"sh_{key}",
            num(100 * (b / a - 1)),
            file,
            f"adult pedestrians killed {h}, 2015-2024 against 2005-2011, %",
        )
    by, dark = SH["deaths a year by light"]["by day"], SH["deaths a year by light"]["in the dark"]
    add(
        "sh_ratio",
        num(dark[1] / dark[0] / (by[1] / by[0]), 2),
        file,
        "the growth in the dark against that by day",
    )
    add("sh_middle", times(A[-2]), file, "adults on foot, evening hour, dark against light, 2007 to 2015")
    r = SH["places by decade"]
    add(
        "sh_places_first", times(r[0]), file, "places compared, all ages, dark against daylight, 1975 to 1984"
    )
    add("sh_places_last", times(r[-1]), file, "the same, 2015 to 2024")
    BP = L("darkness_by_place")
    for key, g, s, n in (
        ("bp_30", "all", "evening", "30 to 60"),
        ("bp_60", "all", "evening", "60 to 90"),
        ("bp_180", "all", "evening", "180 to 240"),
        ("bp_240", "all", "evening", "more than 240"),
        ("bp_foot_30", "somebody on foot", "evening", "30 to 60"),
        ("bp_foot_180", "somebody on foot", "evening", "180 to 240"),
        ("bp_mo_30", "all", "morning", "30 to 60"),
    ):
        r = BP[g][s][n]["together"]
        add(
            key,
            rise(r) if ends(r)[0] > 0 else both(r, 0),
            "darkness_by_place.json",
            f"{g}, {s}, {n} minutes {'after sunset' if s == 'evening' else 'before sunrise'}: more than in daylight in the same week under the same clock at the same time of day",
        )
    for key, n in (("bp_foot_us", "180 to 240"), ("bp_foot_us_30", "30 to 60")):
        r = BP["somebody on foot"]["evening"][n]["United States"]
        add(
            key,
            rise(r) if ends(r)[0] > 0 else both(r, 0),
            "darkness_by_place.json",
            f"the same, somebody on foot, {n} minutes after sunset, United States",
        )
    add(
        "bp_places",
        str(sum(BP["places"].values())),
        "darkness_by_place.json",
        "states, regions and time zones compared, six countries",
    )
    NG, TN = L("nights"), L("nights_traffic")
    times = lambda r: (
        f"{np.exp(r['log']):.1f} times ({np.exp(r['log'] - 1.96 * r['se']):.1f}–{np.exp(r['log'] + 1.96 * r['se']):.1f})"
    )
    foot, other, hurt, hurt_other = (
        NG[f"{s}, {g} on foot"] for s in ("fatal", "with an injury") for g in ("somebody", "nobody")
    )
    ratio = lambda r: times(r).replace(" times", "")
    says = "dark against lighter half hours at 22:00 to 5:00, places in the same week, under the same clock, at the same half hour"
    four = ("Russia", "Kazakhstan", "Great Britain", "United States")
    for key, r, form, what in (
        (
            "ng_foot",
            foot["night"]["together"],
            times,
            f"fatal crashes with somebody on foot, {says}, four countries",
        ),
        ("ng_ru", foot["night"]["Russia"], times, "Russia"),
        ("ng_kz", foot["night"]["Kazakhstan"], times, "Kazakhstan"),
        ("ng_gb", foot["night"]["Great Britain"], times, "Great Britain"),
        ("ng_us", foot["night"]["United States"], times, "United States with Alaska"),
        ("ng_other", other["night"]["together"], both, f"fatal crashes with nobody on foot, {says}"),
        (
            "ng_ratio",
            foot["night minus evening"]["together"],
            ratio,
            "somebody on foot, dark against twilight: ratio of 22:00 to 5:00 to 16:00 to 22:00",
        ),
        ("ng_ratio_us", foot["night minus evening"]["United States"], ratio, "the same, United States"),
        ("ng_ratio_ru", foot["night minus evening"]["Russia"], ratio, "the same, Russia"),
        (
            "ng_hurt",
            hurt["night"]["together"],
            both,
            f"crashes with an injury and somebody on foot, {says}, Russia, Kazakhstan, Great Britain and Norway",
        ),
        (
            "ng_hurt_ratio",
            hurt["night minus evening"]["together"],
            ratio,
            "the same, dark against twilight, ratio of night to evening",
        ),
        (
            "ng_hurt_other",
            hurt_other["night"]["together"],
            both,
            f"crashes with an injury and nobody on foot, {says}, the same four countries",
        ),
        ("ng_no", hurt["night"]["Norway"], both, "Norway, injuries, somebody on foot, night"),
        (
            "ng_sun",
            foot["dark against sunlight"]["together"],
            times,
            "fatal crashes with somebody on foot, night, dark against the sun above the horizon",
        ),
        ("ng_twi", foot["dark against twilight"]["together"], times, "the same, dark against twilight"),
        (
            "ng_core",
            foot["23:00 to 4:00 only"]["together"],
            times,
            "the same, dark against lighter half hours, only 23:00 to 4:00",
        ),
        ("ng_large", foot["places twice as large"]["together"], times, "the same with places twice as large"),
    ):
        add(key, form(r), "nights.json", what)
    false = [P(foot[f"light of {w} weeks later"]["together"]["log"]) for w in (13, 26, 39)]
    add(
        "ng_false",
        f"{num(min(false))} to {num(max(false))}%",
        "nights.json",
        "the same with the light of another season (13, 26 and 39 weeks later) assigned to the crashes",
    )
    add(
        "ng_light",
        str(sum(foot["night"][c]["light"] for c in four)),
        "nights.json",
        "fatal crashes with somebody on foot in light nights",
    )
    add("ng_light_ru", str(foot["night"]["Russia"]["light"]), "nights.json", "of them in Russia")
    add(
        "ng_light_us",
        str(foot["night"]["United States"]["light"]),
        "nights.json",
        "of them in the United States",
    )
    add(
        "ng_sun_n",
        str(sum(foot["dark against sunlight"][c]["light"] for c in four)),
        "nights.json",
        "of them with the sun above the horizon",
    )
    add(
        "no_n",
        f"{NG['records']['Norway']['crashes']:,}",
        "nights.json",
        "crashes with an injury in Norway, 1977 to 2025 without 2020 and 2021",
    )
    add(
        "no_dark",
        whole(NG["light noted, Norway"]["sun more than 12 degrees down"]["dark"]),
        "nights.json",
        "Norway, crashes noted as in the dark by the police when the sun was more than 12 degrees below the horizon, %",
    )
    add(
        "no_day",
        whole(NG["light noted, Norway"]["sun up"]["daylight"]),
        "nights.json",
        "Norway, crashes noted as in daylight when the sun was up, %",
    )
    for key, k in (
        ("ng_tr", "night, all"),
        ("ng_tr_ev", "evening, all"),
        ("ng_tr_north", "night, north of 65 degrees"),
    ):
        add(key, both(TN[k], 1), "nights_traffic.json", f"vehicles in the dark against light, Norway, {k}")
    add(
        "ng_tr_n",
        num((TN["night, all"]["vehicles"] + TN["evening, all"]["vehicles"]) / 1e6),
        "nights_traffic.json",
        "vehicles counted at these hours, million",
    )
    add("ng_tr_st", str(TN["night, all"]["stations"]), "nights_traffic.json", "stations in Norway")
    for key, g in (("dk_ev_foot", "somebody on foot"), ("dk_ev_other", "nobody on foot")):
        add(
            key,
            fall(DK["effects"][g]["evening"]["together"]),
            "darkness.json",
            f"evening hour, in number, {g}: fall",
        )
    for key, g in (("dk_mo_foot", "somebody on foot"), ("dk_mo_other", "nobody on foot")):
        add(
            key,
            rise(DK["effects"][g]["morning"]["together"]),
            "darkness.json",
            f"morning hour, in number, {g}: rise",
        )
    add(
        "fdh_foot_all",
        num(100 * L("first_dark_hour")["all"]["on_foot"]),
        "first_dark_hour.json",
        "the same, all countries, %",
    )
    add(
        "fdh_foot_rest",
        num(100 * L("first_dark_hour")["all"]["on_foot_other_hours"]),
        "first_dark_hour.json",
        "the same in all other hours, %",
    )
    add(
        "fdh_world",
        f"{num(round(1.16e6 * min(shares) / 100, -4))} to {num(round(1.16e6 * max(shares) / 100, -4))}",
        "first_dark_hour.json",
        "people killed a year in this hour in the world, if the shares held everywhere (1.16 million killed)",
    )
    F = L("traffic")
    add(
        "tr_n",
        num(F["vehicles"] / 1e9),
        "traffic.json",
        "vehicles counted at permanent stations in the United States, billion",
    )
    add("tr_states", str(F["states"]), "traffic.json", "states used")
    add(
        "tr_switches",
        "the eight switches" if F["switches"] == 8 else word(F["switches"]) + " of the eight switches",
        "traffic.json",
        "switches of the clock used, 2016 to 2019",
    )
    for key, k, what in (
        ("tr_ev", "evening, against unchanged hours", "evening hour, relative to unchanged hours"),
        ("tr_mo", "morning, against unchanged hours", "morning hour, relative to unchanged hours"),
        ("tr_late", "late evening, share of the day", "late evening, share of the day"),
        ("tr_h2", "sunset +2 h, share of the day", "2 to 3 hours after sunset, share of the day"),
        ("tr_rise", "around sunrise, share of the day", "around sunrise, share of the day"),
        ("tr_all", "all", "whole day"),
    ):
        add(key, both(F["change"][k], 1), "traffic.json", f"traffic with the clock ahead, {what}")
    add(
        "tr_ev_share",
        both(F["change"]["evening, share of the day"], 1),
        "traffic.json",
        "traffic with the clock ahead, evening hour, share of the day",
    )
    E2 = L("traffic_europe")
    add(
        "eu_n",
        num(E2["counted"] / 1e9, 1),
        "traffic_europe.json",
        "vehicles counted on main roads in Germany, Norway and England, billion",
    )
    add(
        "eu_stations",
        f"{sum(E2[c]['counters'] for c in ('Norway', 'England', 'Germany')):,}",
        "traffic_europe.json",
        "stations there",
    )
    for key, c in (("eu_n_de", "Germany"), ("eu_n_no", "Norway"), ("eu_n_en", "England")):
        add(key, f"{E2[c]['counters']:,}", "traffic_europe.json", f"stations in {c}")
    add("eu_switches", str(E2["switches"]), "traffic_europe.json", "switches of the clock there")
    for key, k in (
        ("eu_ev", "evening"),
        ("eu_late", "late evening"),
        ("eu_set", "around sunset"),
        ("eu_rise", "around sunrise"),
        ("eu_mid", "midday and afternoon"),
    ):
        add(
            key,
            both(E2["together"][f"{k}, share of the day"], 1),
            "traffic_europe.json",
            f"traffic in Europe with the clock ahead, {k}, share of the day",
        )
    WA = L("walkers")
    for c in ("Zurich", "Basel", "Melbourne"):
        r = WA[f"{c}, on foot"]
        add(
            "walk_" + c.lower(),
            (rise if c == "Zurich" else both)(r["change"]["evening, share of the day"]),
            "walkers.json",
            f"{c}: people on foot with the clock ahead, evening hour, share of the day",
        )
        add(
            "walk_" + c.lower() + "_mo",
            both(r["change"]["morning, share of the day"]),
            "walkers.json",
            f"{c}: the same, morning hour",
        )
        add(
            "walk_" + c.lower() + "_n",
            f"{r['counters']} counters, {r['switches']} switches",
            "walkers.json",
            f"{c}: counters and switches",
        )
    w = X["first week after the clock goes forward"]
    add(
        "week_deaths",
        f"{num(w['change'])} ({span(w['low'], w['high'])})",
        "other_laws.json",
        "United States, people killed a year in that week, more than expected",
    )
    K, R = L("sleepiness"), L("serious_by_hour")
    share = lambda r: (
        f"{num(100 * (1 - r['s']))}% ({span(100 * (1 - r['s'] - 1.96 * r['se']), 100 * (1 - r['s'] + 1.96 * r['se']))}%)"
    )
    for key, k in (
        ("sleep", "both"),
        ("sleep_br", "Brazil"),
        ("sleep_ca", "California"),
        ("sleep_one", "Brazil, states without DST"),
        ("sleep_br1", "Brazil, one vehicle"),
        ("sleep_ca1", "California, one vehicle"),
        ("sleep_cas", "Brazil, crashes with a casualty"),
    ):
        add(
            key,
            share(K[k]),
            "sleepiness.json",
            f"share of the hour by which crashes of sleeping drivers follow the clock: {k}",
        )
    add(
        "sleep_n_br",
        f"{R['crashes caused by sleep, all states']:,}",
        "serious_by_hour.json",
        "crashes caused by sleep, Brazil's federal highways, 2007 to 2026",
    )
    add(
        "sleep_n_br_used",
        f"{K['Brazil']['cases']:,}",
        "sleepiness.json",
        "crashes caused by sleep, Brazil's federal highways, states with DST, used",
    )
    add(
        "sleep_n_br_one",
        f"{K['Brazil, states without DST']['cases']:,}",
        "sleepiness.json",
        "the same, states without DST",
    )
    add(
        "sleep_n_ca",
        f"{K['California']['cases']:,}",
        "sleepiness.json",
        "crashes caused by sleep, California, used",
    )
    q = R["part of sleepiness"]["4 to 9 h"]
    add(
        "sleep_part",
        num(q["found"], 2),
        "serious_by_hour.json",
        "part of sleepiness, 4 to 9 h, points of all serious crashes",
    )
    add("sleep_part_ci", span(q["low"], q["high"], 2), "serious_by_hour.json", "its interval")
    recorded = R["sleep-related, % of serious crashes"]
    add(
        "sleep_recorded",
        num(recorded, 1),
        "serious_by_hour.json",
        "serious crashes recorded as caused by sleep, Brazil's federal highways, %",
    )
    add(
        "sleep_if",
        num(q["found"] * 17.6 / recorded, 1),
        "serious_by_hour.json",
        "part of sleepiness, 4 to 9 h, if it played a part in 17.6% of serious crashes, points",
    )
    add(
        "sleep_part10",
        num(10 * q["found"], 1),
        "serious_by_hour.json",
        "part of sleepiness, 4 to 9 h, of 1,000 serious crashes",
    )
    add("sleep_part10_ci", span(10 * q["low"], 10 * q["high"], 1), "serious_by_hour.json", "its interval")
    add(
        "sleep_if10",
        num(10 * q["found"] * 17.6 / recorded),
        "serious_by_hour.json",
        "the same, if sleepiness played a part in 17.6% of serious crashes",
    )
    add(
        "light_part10",
        num(-10 * R["states with DST until 2019"]["17 to 21 h"]["points"]),
        "serious_by_hour.json",
        "of 1,000 serious crashes, fewer from 17 to 21 h",
    )
    add(
        "light_part",
        num(-R["states with DST until 2019"]["17 to 21 h"]["points"], 1),
        "serious_by_hour.json",
        "serious crashes taken from 17 to 21 h, points",
    )
    return {k: v[0] for k, v in FOUND.items()}


if __name__ == "__main__":
    collect()
    lines = [
        "# Numbers of the paper and where they come from",
        "",
        "Made by `pipeline/13_numbers.py` from the files in `results/`. A fall is written as a positive number; where the interval includes no change its other end is negative.",
        "",
        "| Number | What it is | File in `results/` |",
        "|---|---|---|",
    ] + [f"| {v} | {w} | `{s}` |" for v, s, w in FOUND.values()]
    (ROOT / "docs").mkdir(exist_ok=True)
    (ROOT / "docs" / "FINDINGS.md").write_text("\n".join(lines) + "\n")
    print(f"{len(FOUND)} numbers written to docs/FINDINGS.md")
