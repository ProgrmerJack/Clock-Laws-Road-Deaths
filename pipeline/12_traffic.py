"""Does travel explain it? Traffic and people on foot by the hour around the switches of the clock.

vehicles   American roads, 2016 to 2019, before the pandemic -> results/traffic.json
europe     main roads in Norway 2016 to 2019, England 2017 to 2019 and Germany 2010 to 2019, without 2016 ->
           results/traffic_europe.json
walkers    automatic counters of people on foot and on bicycles in Zurich, Basel and Melbourne ->
           results/walkers.json
usage: 12_traffic.py [mode ...] (default: all)

vehicles. Counted at the permanent stations of the states (Federal Highway Administration, TMAS), summed by
state, day and clock hour and divided by the number of lanes that reported, because stations drop out and
return. The clock is switched on a Sunday between 8 and 14 March and between 1 and 7 November. For every
switch and state, the logarithm of the traffic in a part of the day is compared between the days before and
after it (1 to 31 March; 11 October to 20 November without 31 October), with free terms for the days of the
week and a straight line for the season. Parts of the day are those used for the crashes, on the clock that is
not ahead, filled from the clock hours by their overlap at the state's sunrise and sunset. States are weighted
by their fatal crashes; every switch gives one estimate, and the range comes from the scatter of the switches
(t value). States whose recorders were not switched are left out for that switch. Arizona and Hawaii, whose
clocks stand still, serve as a check.

europe and walkers. For every counter and switch the days from three weeks before to three weeks after are
compared in the same way (without the day of the switch and Good Friday to Easter Monday; days with all 24
hours and more than 200 people); counters are averaged with the square root of their size as weight, and the
switches of a city give its range. 2020 and 2021 are left out."""

import json
import sys
import zipfile
from types import SimpleNamespace
from pathlib import Path

import numpy as np
import pandas as pd
from dateutil.easter import easter
from scipy.stats import t as student

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from paths import DERIVED, RAW
import clocks
from crashes import write
from estimate import percent, say, together
from light import sun

YEARS = [2016, 2017, 2018, 2019]
NO_SWITCH = {4: "Arizona", 15: "Hawaii"}


def places():
    """State -> time zone, mean place and number of fatal crashes; states with less than 95 % of their crashes
    in one zone are left out"""
    U = pd.read_parquet(DERIVED / "united_states.parquet", columns=["state", "tz", "lat", "lon", "d"])
    U = U[(U.d >= "2015-01-01") & U.tz.str.contains("/", na=False) & (U.state != 2)]
    U["clock"] = U.tz.map({z: clocks.january_offset(z) for z in U.tz.unique()})
    g = U.groupby("state")
    share = U.groupby(["state", "clock"]).size().unstack(fill_value=0)
    P = pd.DataFrame(
        dict(
            lat=g.lat.mean(),
            lon=g.lon.mean(),
            crashes=g.size(),
            clock=share.idxmax(axis=1),
            one_zone=share.max(axis=1) / share.sum(axis=1),
        )
    )
    return P[P.one_zone >= 0.95]


def traffic():
    """One row a state and day, vehicles a lane in the 24 clock hours; and the number of vehicles counted by
    state"""
    T = pd.concat(
        [
            pd.DataFrame(json.load(open(f))).assign(year=int(f.stem[:4]))
            for f in sorted((RAW / "tmas").glob("*.json"))
        ],
        ignore_index=True,
    )
    T = T.assign(
        hour=T.hours.str[:2].astype(int),
        v=T.v.astype(float),
        state=T.state_cd.astype(int),
        d=pd.to_datetime(dict(year=T.year, month=T.month.astype(int), day=T.day.astype(int))),
    )
    T["a_lane"] = T.v / T.n.astype(float)
    W = T.pivot_table(index=["state", "d"], columns="hour", values="a_lane", aggfunc="sum")
    return W[W.notna().all(axis=1) & (W > 0).all(axis=1)], T.groupby("state").v.sum()


def filled(W, start, end):
    """Vehicles between two clock times (minutes, one value a row), from the clock hours by overlap"""
    hours = np.arange(24) * 60.0
    overlap = np.clip(np.minimum(end[:, None], hours + 60) - np.maximum(start[:, None], hours), 0, 60) / 60
    return (W * overlap).sum(axis=1)


def parts(W, place):
    """Vehicles in the parts of the day of the crashes and in hours before and after sunset"""
    day = W.index.get_level_values("d").dayofyear.values
    r, s = sun(place.lat, place.lon, place.clock, day)
    V, zero, end = W.values, np.zeros(len(W)), np.full(len(W), 1440.0)
    f = lambda a, b: filled(V, np.asarray(a, float), np.asarray(b, float))
    out = {
        "evening": f(s, s + 60),
        "morning": f(r, r + 60),
        "unchanged": f(zero, r - 30) + f(r + 90, s - 30) + f(s + 90, end),
        "around sunset": f(s - 30, s + 90),
        "late evening": f(s + 90, np.minimum(s + 330, end)),
        "rest of the night": f(zero, r - 30) + f(np.minimum(s + 330, end), end),
        "around sunrise": f(r - 30, r + 90),
        "forenoon": f(r + 90, r + 240),
        "midday and afternoon": f(r + 240, s - 30),
        "all": V.sum(axis=1),
    }
    out |= {f"sunset {k:+d} h": f(s + 60 * k, s + 60 * k + 60) for k in range(-4, 5)} | {
        f"sunrise {k:+d} h": f(r + 60 * k, r + 60 * k + 60) for k in range(-3, 5)
    }
    return pd.DataFrame(out, index=W.index.get_level_values("d"))


def switch_days(year):
    return clocks.nth_sunday(year, 3, 1), clocks.nth_sunday(year, 11, 0)


def one_switch(P, year, spring):
    """Change of the logarithm of every column with the clock ahead, one state and one switch; None if days
    are missing"""
    s = switch_days(year)[0 if spring else 1]
    first, last = (f"{year}-03-01", f"{year}-03-31") if spring else (f"{year}-10-11", f"{year}-11-20")
    Z = P[(P.index >= first) & (P.index <= last) & (P.index != s) & (P.index != f"{year}-10-31")]
    if len(Z) < (25 if spring else 33):  # of 29 or 30, and of 39
        return None
    k = (Z.index - s).days.values
    A = np.column_stack(
        [(k > 0) if spring else (k < 0), k / 10, *[(Z.index.dayofweek == w) for w in range(7)]]
    ).astype(float)
    return pd.Series(np.linalg.lstsq(A, np.log(Z.values), rcond=None)[0][0], Z.columns)


def recorder_lag(W, year, spring):
    """Hours by which the weekday curve of traffic moved at the switch in the way it would if the recorders
    had kept the old time: 0, they follow the legal clock; 1, none was switched. Two weeks before against two
    weeks after."""
    s, share = switch_days(year)[0 if spring else 1], W.div(W.sum(axis=1), axis=0)
    days = lambda a, b: (
        share[
            (share.index > s + pd.Timedelta(days=a))
            & (share.index < s + pd.Timedelta(days=b))
            & (share.index.dayofweek < 5)
        ]
        .mean()
        .values
    )
    before, after = days(-15, 0), days(0, 15)
    if np.isnan(before).any() or np.isnan(after).any():
        return np.nan
    shifts = np.arange(-30, 31) * 0.05
    misfit = [
        ((np.interp((np.arange(24) + k) % 24, np.arange(25), np.r_[before, before[0]]) - after) ** 2).sum()
        for k in shifts
    ]
    return float(shifts[int(np.argmin(misfit))]) * (1 if spring else -1)


def mean(values):
    v = np.asarray(values)
    return dict(
        log=float(v.mean()),
        se=float(v.std(ddof=1) / np.sqrt(len(v)) * student.ppf(0.975, len(v) - 1) / 1.96),
        switches=len(v),
        lowest=float(v.min()),
        highest=float(v.max()),
    )


def vehicles():
    P, (W, counted) = places(), traffic()
    states = [s for s in P.index if s in W.index.get_level_values("state")]
    rows, old_time = [], []
    for s in states:
        day = parts(W.xs(s, level="state", drop_level=False), P.loc[s])
        for y in YEARS:
            for spring in (True, False):
                r = one_switch(day, y, spring)
                if (
                    r is not None
                    and s not in NO_SWITCH
                    and recorder_lag(W.xs(s, level="state"), y, spring) > 0.3
                ):
                    old_time.append(
                        f"{s}, {'spring' if spring else 'autumn'} {y}"
                    )  # recorders not switched, all or in part
                elif r is not None:
                    rows.append(r.to_frame().T.assign(state=s, year=y, spring=spring, weight=P.crashes[s]))
    R = pd.concat(rows, ignore_index=True)
    columns = [c for c in R.columns if c not in ("state", "year", "spring", "weight")]
    share = [c for c in columns if c not in ("unchanged", "all")]
    for c in share:  # weather and stations that drop out change the level of all hours alike
        R[f"{c}, share of the day"] = R[c] - R["all"]
    for c in ("evening", "morning"):
        R[f"{c}, against unchanged hours"] = R[c] - R["unchanged"]
    columns = [
        "all",
        "evening",
        "morning",
        *(f"{c}, share of the day" for c in share),
        *(f"{c}, against unchanged hours" for c in ("evening", "morning")),
    ]
    moved = R[~R.state.isin(NO_SWITCH)]
    average = lambda Z: Z.groupby(["year", "spring"]).apply(
        lambda g: pd.Series(np.average(g[columns].astype(float), axis=0, weights=g.weight), columns),
        include_groups=False,
    )
    by_switch, still = average(moved), average(R[R.state.isin(NO_SWITCH)])
    print("left out, recorders kept the old time (state, season):", "; ".join(old_time))
    out = dict(
        old_time=old_time,
        vehicles=float(counted[moved.state.unique()].sum()),
        states=int(moved.state.nunique()),
        switches=len(by_switch),
        change={c: mean(by_switch[c]) for c in columns},
        spring={c: mean(by_switch[c].xs(True, level="spring")) for c in columns},
        autumn={c: mean(by_switch[c].xs(False, level="spring")) for c in columns},
        clocks_that_stand_still={c: mean(still[c]) for c in columns},
    )
    print(
        f"{out['vehicles'] / 1e9:.1f} billion vehicles counted, {out['states']} states, {out['switches']} switches"
    )
    text = lambda r: (
        f"{percent(r['log']):+.1f} % ({percent(r['log'] - 1.96 * r['se']):+.1f} to {percent(r['log'] + 1.96 * r['se']):+.1f})"
    )
    for c in columns:
        print(
            f"{c}: {text(out['change'][c])} | spring {text(out['spring'][c])}, autumn {text(out['autumn'][c])} | Arizona and Hawaii {text(out['clocks_that_stand_still'][c])}"
        )
    write("traffic", out)


CITIES = {
    "Zurich": SimpleNamespace(lat=47.37, lon=8.54, clock=60.0, tz="Europe/Zurich"),
    "Basel": SimpleNamespace(lat=47.56, lon=7.59, clock=60.0, tz="Europe/Zurich"),
    "Melbourne": SimpleNamespace(lat=-37.81, lon=144.96, clock=600.0, tz="Australia/Melbourne"),
}


def zurich():
    """City of Zurich, counts by the quarter of an hour, weeks around the switches; only full hours"""
    X = pd.concat(
        [pd.read_parquet(f) for f in sorted((RAW / "foot/zurich").glob("*.parquet"))]
    ).drop_duplicates(["FK_STANDORT", "DATUM"])
    t = pd.to_datetime(X.DATUM.str.slice(0, 16))
    for name, columns in (("on foot", ["FUSS_IN", "FUSS_OUT"]), ("on bicycles", ["VELO_IN", "VELO_OUT"])):
        v = X[columns].apply(pd.to_numeric, errors="coerce").sum(axis=1, min_count=1)
        q = v.notna()
        g = (
            pd.DataFrame(dict(counter=X.FK_STANDORT[q], d=t[q].dt.normalize(), hour=t[q].dt.hour, n=v[q]))
            .groupby(["counter", "d", "hour"])
            .n.agg(["sum", "size"])
            .reset_index()
        )
        yield name, g[g["size"] == 4].rename(columns={"sum": "n"})


def basel():
    X = pd.read_parquet(RAW / "foot/basel.parquet")
    t = pd.to_datetime(X.datetimefrom, utc=True).dt.tz_convert("Europe/Zurich").dt.tz_localize(None)
    for name, kind in (("on foot", "Fussgänger"), ("on bicycles", "Velo")):
        q = (X.traffictype == kind).values
        yield (
            name,
            pd.DataFrame(
                dict(
                    counter=X.zst_nr[q].astype(str),
                    d=t[q].dt.normalize(),
                    hour=t[q].dt.hour,
                    n=pd.to_numeric(X.total[q]),
                )
            )
            .groupby(["counter", "d", "hour"])
            .n.sum()
            .reset_index(),
        )


def melbourne():
    z = zipfile.ZipFile(RAW / "foot/melbourne_2009_2022.zip")
    X = pd.read_csv(z.open(next(n for n in z.namelist() if n.lower().endswith(".csv"))))
    d = pd.to_datetime(dict(year=X.Year, month=pd.to_datetime(X.Month, format="%B").dt.month, day=X.Mdate))
    yield (
        "on foot",
        pd.DataFrame(
            dict(
                counter=X.Sensor_ID.astype(str),
                d=d,
                hour=X.Time.astype(int),
                n=pd.to_numeric(X.Hourly_Counts.astype(str).str.replace(",", ""), errors="coerce"),
            )
        ).dropna(),
    )


def around_switches(X, place):
    """One row a counter and switch: change of the logarithm of the count in every part of the day with the
    clock ahead; place: of all counters or of each"""
    W = X.pivot_table(index=["counter", "d"], columns="hour", values="n", aggfunc="sum")
    W = W[W.notna().all(axis=1)]
    W = W[W.sum(axis=1) > 200]
    of = (lambda counter: place[counter]) if isinstance(place, dict) else (lambda counter: place)
    clock, rows = (
        clocks.offsets(
            of(W.index[0][0]).tz, W.index.get_level_values("d").min(), W.index.get_level_values("d").max()
        ),
        [],
    )
    change = clock.diff()
    for counter, G in W.groupby(level="counter"):
        P = parts(G, of(counter)).clip(lower=0.5)
        for s in change.index[(change.abs() == 60) & (change.index.dayofweek == 6)]:
            k = (P.index - s).days
            q = (
                (abs(k) <= 21)
                & (k != 0)
                & ~np.isin((P.index - pd.Timestamp(easter(s.year))).days, range(-3, 2))
            )
            Z, k, spring = P[q], k[q], change[s] > 0
            if len(Z) < 34 or min((k < 0).sum(), (k > 0).sum()) < 14:
                continue
            A = np.column_stack(
                [(k > 0) if spring else (k < 0), k / 10, *[(Z.index.dayofweek == w) for w in range(7)]]
            ).astype(float)
            rows.append(
                dict(zip(Z.columns, np.linalg.lstsq(A, np.log(Z.values), rcond=None)[0][0]))
                | dict(counter=counter, year=s.year, spring=spring, weight=np.sqrt(Z["all"].median()))
            )
    return pd.DataFrame(rows)


def summary(name, X, place):
    """Mean over the switches of what the counters show"""
    main = ["evening", "morning", "around sunset", "late evening", "around sunrise", "midday and afternoon"]
    columns = [*main, *(f"sunset {k:+d} h" for k in range(-4, 5))]
    R = around_switches(X, place)
    R = R[~R.year.isin([2020, 2021])]
    for c in columns:
        R[f"{c}, share of the day"] = R[c] - R["all"]
    names = ["all", *(f"{c}, share of the day" for c in columns)]
    S = R.groupby(["year", "spring"]).apply(
        lambda g: pd.Series({c: np.average(g[c], weights=g.weight) for c in names}), include_groups=False
    )
    text = lambda r: (
        f"{percent(r['log']):+.1f} % ({percent(r['log'] - 1.96 * r['se']):+.1f} to {percent(r['log'] + 1.96 * r['se']):+.1f})"
    )
    print(
        f"{name}: {R.counter.nunique()} counters, {len(S)} switches, {R.year.min()} to {R.year.max()}, {X.n.sum() / 1e6:.1f} million | "
        + "; ".join(f"{c} {text(mean(S[c]))}" for c in names[: len(main) + 1]),
        flush=True,
    )
    return dict(
        counters=int(R.counter.nunique()),
        switches=len(S),
        first=int(R.year.min()),
        last=int(R.year.max()),
        counted=float(X.n.sum()),
        change={c: mean(S[c]) for c in names},
    )


def walkers():
    write(
        "walkers",
        {
            f"{city}, {kind}": summary(f"{city}, {kind}", X, CITIES[city])
            for city, read in (("Zurich", zurich), ("Basel", basel), ("Melbourne", melbourne))
            for kind, X in read()
        },
    )


def europe():
    """Permanent counters of the road administrations; hours that the source marks as fully counted, without
    stations whose clock is in doubt"""
    T, out = pd.read_parquet(RAW / "traffic_europe/traffic_by_station_checked.parquet"), {}
    T = (
        T[T.counted & T.vehicles.notna() & ~T.clock_doubt.astype(bool)]
        .rename(columns={"station": "counter", "date": "d", "vehicles": "n"})
        .assign(counter=lambda x: x.counter.astype(str), n=lambda x: x.n.astype(float))
    )
    for country, (clock, tz) in {
        "Norway": (60.0, "Europe/Oslo"),
        "England": (0.0, "Europe/London"),
        "Germany": (60.0, "Europe/Berlin"),
    }.items():
        X = T[(T.country == country) & T.latitude.notna()]
        place = {
            k: SimpleNamespace(lat=g.latitude.iloc[0], lon=g.longitude.iloc[0], clock=clock, tz=tz)
            for k, g in X.groupby("counter")
        }
        out[country] = summary(country, X, place)
    out["together"] = {c: together([out[k]["change"][c] for k in list(out)]) for c in out["Norway"]["change"]}
    out["counted"], out["switches"] = (
        sum(out[k]["counted"] for k in ("Norway", "England", "Germany")),
        sum(out[k]["switches"] for k in ("Norway", "England", "Germany")),
    )
    print(
        f"three countries, {out['counted'] / 1e6:,.0f} million vehicles, {out['switches']} switches: "
        + "; ".join(f"{c} {say(r)}" for c, r in out["together"].items()),
        flush=True,
    )
    write("traffic_europe", out)


if __name__ == "__main__":
    for mode in sys.argv[1:] or ["vehicles", "europe", "walkers"]:
        globals()[mode]()
