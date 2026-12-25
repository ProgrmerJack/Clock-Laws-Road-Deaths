"""Do drivers fall asleep by the clock or by the sun, and how much does it weigh beside the light?

read     sleep-related and ordinary crashes of Brazil's federal highways and of California ->
         data/derived/sleep_*.parquet
shift    share of the hour by which the odds of sleep follow the legal clock -> results/sleepiness.json
serious  Brazil: serious crashes by hour with the clock ahead, and the part of sleepiness ->
         results/serious_by_hour.json
usage: 11_sleepiness.py [mode ...] (default: all; Extended Data Fig. 5)

Model: log odds that a crash was caused by sleep and not ordinary = year + c u + curve(h - s u), u = 1 with
the clock ahead. The daily curve (waves of 24 to 4.8 hours) may differ between five-year periods, kinds of
weekday and seasons. s is the part of an hour by which the whole curve comes later by the clock when it is
ahead: 0, it keeps to the clock; 1, it keeps to the sun. The share that follows the clock is 1 - s."""

import io
import sqlite3
import sys
import unicodedata
import zipfile
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from paths import DERIVED, RAW
import clocks
from crashes import run, write

STATES_DST = [31, 32, 33, 35, 41, 42, 43, 50, 51, 52, 53]
STATES_ONE = [11, 13, 14, 15, 16, 21, 22, 23, 24, 25, 26, 27, 28]
UF = {
    "RO": 11,
    "AC": 12,
    "AM": 13,
    "RR": 14,
    "PA": 15,
    "AP": 16,
    "TO": 17,
    "MA": 21,
    "PI": 22,
    "CE": 23,
    "RN": 24,
    "PB": 25,
    "PE": 26,
    "AL": 27,
    "SE": 28,
    "BA": 29,
    "MG": 31,
    "ES": 32,
    "RJ": 33,
    "SP": 35,
    "PR": 41,
    "SC": 42,
    "RS": 43,
    "MS": 50,
    "MT": 51,
    "GO": 52,
    "DF": 53,
}
number = lambda s: pd.to_numeric(s, errors="coerce")


# ---------------------------------------------------------------- records
def _highways(y):
    z = zipfile.ZipFile(RAW / f"prf/{y}.zip")
    b = z.read(next(n for n in z.namelist() if n.lower().endswith("csv")))
    head = b[:300].decode("latin1")
    X = pd.read_csv(
        io.BytesIO(b),
        sep=";" if head.count(";") > head.count(",") else ",",
        encoding="latin1",
        dtype=str,
        on_bad_lines="skip",
    )
    s = X.data_inversa.str.strip()
    d = pd.to_datetime(s, format="%Y-%m-%d", errors="coerce")
    for f in ("%d/%m/%Y", "%d/%m/%y"):
        d = d.fillna(pd.to_datetime(s, format=f, errors="coerce"))
    t = X.horario.str.extract(r"^\s*(\d{1,2}):(\d{2})").astype(float)
    m = t[0] * 60 + t[1]
    plain = {
        v: "".join(c for c in unicodedata.normalize("NFKD", str(v)) if not unicodedata.combining(c))
        .upper()
        .strip()
        for v in X.causa_acidente.unique()
    }
    cause = X.causa_acidente.map(plain)
    kind = np.select(
        [
            cause.str.contains("DORMINDO"),
            cause.str.contains("ANIMA"),
            cause.str.contains("ALCOOL"),
            cause.str.contains(
                "DEFEITO MEC|DEMAIS FALHAS MEC|AVARIAS|PROBLEMA COM O FREIO|PROBLEMA NA SUSP|DEFICIENCIA DO SISTEMA DE ILUM"
            ),
        ],
        ["asleep", "animals", "alcohol", "defects"],
        "ordinary",
    )
    n = lambda c: number(X[c]).fillna(0)
    return pd.DataFrame(
        dict(
            d=d,
            m=m.where((m > 0) & (m < 1440)),
            place=X.uf.str.strip().map(UF),
            kind=kind,
            vehicles=n("veiculos"),
            serious=(n("mortos") > 0) | (n("feridos_graves") > 0),
            casualty=(n("mortos") + n("feridos_graves") + n("feridos_leves")) > 0,
        )
    )


def read():
    with ProcessPoolExecutor(5) as pool:
        X = pd.concat(pool.map(_highways, range(2007, 2027)), ignore_index=True).dropna(
            subset=["d", "m", "place"]
        )
    X.to_parquet(DERIVED / "sleep_brazil.parquet")
    print(
        f"Brazil's highways: {int((X.kind == 'asleep').sum()):,} crashes caused by sleep, {int((X.kind == 'ordinary').sum()):,} ordinary"
    )
    c = sqlite3.connect(f"file:{RAW / 'switrs/switrs.sqlite'}?mode=ro", uri=True)
    sleepy = pd.read_sql_query(
        "select case_id, max(party_type = 'driver' and party_drug_physical = 'I') as sleepy, max(party_sobriety = 'B' or party_drug_physical = 'E') as alcohol, "
        "max(party_type = 'driver' and (other_associate_factor_1 = 'K' or other_associate_factor_2 = 'K')) as defect from parties group by case_id",
        c,
    )
    q = pd.read_sql_query(
        "select case_id, collision_date d, collision_time t, county_city_location place, primary_collision_factor f, pcf_violation_category v, "
        "motor_vehicle_involved_with w, alcohol_involved a, party_count n from collisions",
        c,
    )
    q = q.merge(sleepy, on="case_id", how="left").fillna({"sleepy": 0, "alcohol": 0, "defect": 0})
    h = q.t.astype(str).str.extract(r"^(\d{1,2}):(\d{2})").astype(float)
    drunk = (q.a == 1) | (q.v == "dui") | (q.alcohol == 1)
    kind = np.select(
        [
            drunk,
            (q.sleepy == 1) | (q.f == "fell asleep") | (q.v == "fell asleep"),
            q.w == "animal",
            (q.defect == 1) | q.v.isin(["other equipment", "brakes", "lights"]),
        ],
        ["alcohol", "asleep", "animals", "defects"],
        "ordinary",
    )
    X = pd.DataFrame(
        dict(
            d=pd.to_datetime(q.d, errors="coerce"),
            m=h[0] * 60 + h[1],
            place=number(q.place.astype(str).str.zfill(4).str[:2]),
            kind=kind,
            vehicles=number(q.n).fillna(0),
        )
    )
    X = X[X.m.notna() & (X.m > 0) & (X.m < 1440) & X.d.notna()]
    X.to_parquet(DERIVED / "sleep_california.parquet")
    print(
        f"California: {int((X.kind == 'asleep').sum()):,} crashes caused by sleep, {int((X.kind == 'ordinary').sum()):,} ordinary"
    )


# ---------------------------------------------------------------- the model
def clock_ahead(zone, standard):
    return (clocks.offsets(zone, "2000-01-01", "2026-12-31") > standard).astype(float)


def table(X, ahead, shift=0):
    """Sleep-related (k) and all (n) crashes by year (from July), ten days, kind of weekday, clock and hour;
    days of a switch and four holidays left out. shift: the dates of DST moved by some days on paper (f)"""
    X = X[X.kind.isin(["asleep", "ordinary"])]
    switched = ahead.diff().fillna(0) != 0
    day = X.d.dt.month * 100 + X.d.dt.day
    X = X[
        X.d.isin(ahead.index)
        & ~X.d.map(switched).fillna(False).astype(bool)
        & ~day.isin([1224, 1225, 1231, 101])
    ]
    t = X.d.dt
    fake = ahead.shift(shift) if shift else ahead
    T = pd.DataFrame(
        dict(
            year=np.where(t.month >= 7, t.year, t.year - 1),
            ten=t.dayofyear // 10,
            week=np.select([t.weekday == 6, t.weekday >= 4], [2, 1], 0),
            u=ahead.reindex(X.d).values,
            f=fake.reindex(X.d).values,
            hour=(X.m // 60).astype(int).values,
            day=t.dayofyear.values,
            k=(X.kind == "asleep").values.astype(float),
        )
    )
    return (
        T.dropna()
        .groupby(["year", "ten", "week", "u", "f", "hour"])
        .agg(k=("k", "sum"), n=("k", "size"), day=("day", "mean"))
        .reset_index()
    )


def waves(hour, count):
    x = (np.asarray(hour) + 0.5) * 2 * np.pi / 24
    return np.column_stack([f(j * x) for j in range(1, count + 1) for f in (np.cos, np.sin)])


def design(T, hour, annual=4, period=5):
    a = 2 * np.pi * T.day.values / 365.25
    seasons = np.column_stack([f(j * a) for j in range(1, annual + 1) for f in (np.cos, np.sin)])
    W = waves(hour, 5)
    y, era = T.year.values, T.year.values // period
    eras = (era[:, None] == np.unique(era)[1:]).astype(float)
    week = np.column_stack([T.week == 1, T.week == 2]).astype(float)
    times = lambda A, B: np.einsum("ij,ik->ijk", A, B).reshape(len(A), -1)
    return np.column_stack(
        [
            W,
            times(eras, W[:, :4]),
            times(week, W[:, :6]),
            times(seasons, W[:, :6]),
            (y[:, None] == np.unique(y)).astype(float),
            week,
            seasons,
            T.u.values,
        ]
    )


def fit_shift(T, pretended=False):
    """The part s of an hour by which the whole curve comes later, with the error by sampling and by whole
    years"""
    k, n, u = T.k.values, T.n.values.astype(float), (T.f if pretended else T.u).values.astype(float)
    A, B = design(T, T.hour.values), design(T, T.hour.values - 1)
    if pretended:  # the true law stays in the model as free waves
        extra = np.column_stack([T.f.values, T.u.values[:, None] * waves(T.hour, 4)])
        A, B = np.column_stack([A, extra]), np.column_stack([B, extra])
    D, ridge = B - A, 1e-3
    like = lambda e: float((k * e - n * np.logaddexp(0, e)).sum())
    s, th = (
        0.0,
        np.linalg.solve(
            A.T @ A + ridge * np.eye(A.shape[1]), A.T @ np.full(len(k), np.log(k.sum() / (n.sum() - k.sum())))
        ),
    )
    e = A @ th
    L = like(e)
    for step in range(45):
        joint = step >= 20  # first the curves alone, then curves and shift together
        p = 1 / (1 + np.exp(-np.clip(e, -12, 12)))
        v = n * p * (1 - p)
        J = np.column_stack([A + (s * u)[:, None] * D, u * (D @ th)]) if joint else A + (s * u)[:, None] * D
        g = np.linalg.solve((J.T * v) @ J + ridge * np.eye(J.shape[1]), J.T @ (k - n * p))
        half = 1.0
        while half > 1e-4:
            s2, th2 = (s + half * g[-1], th + half * g[:-1]) if joint else (s, th + half * g)
            e2 = (A + (s2 * u)[:, None] * D) @ th2
            if like(e2) >= L - 1e-9:
                break
            half /= 2
        s, th, e, L = s2, th2, e2, like(e2)
        if joint and abs(half * g[-1]) < 1e-5:
            break
    p = 1 / (1 + np.exp(-np.clip(e, -12, 12)))
    v = n * p * (1 - p)
    J = np.column_stack([A + (s * u)[:, None] * D, u * (D @ th)])
    I = np.linalg.inv((J.T * v) @ J + ridge * np.eye(J.shape[1]))
    influence = (J * (k - n * p)[:, None]) @ I[:, -1]
    G = pd.factorize(T.year)[0]
    years = np.sqrt((np.bincount(G, influence) ** 2).sum() * (G.max() + 1) / G.max())
    return dict(
        s=float(s), se_sampling=float(np.sqrt(I[-1, -1])), se_years=float(years), cases=int(k.sum())
    ), th


def brazil(states):
    X = pd.read_parquet(DERIVED / "sleep_brazil.parquet")
    return X[X.place.isin(states)], clock_ahead("America/Sao_Paulo", -180)


def california():
    X = pd.read_parquet(DERIVED / "sleep_california.parquet")
    return X[X.d < "2020-03-01"], clock_ahead("America/Los_Angeles", -480)


def one(_, which, left_out=None, shift=0):
    if which.startswith("California"):
        X, ahead = california()
    else:
        X, ahead = brazil(STATES_ONE if "without DST" in which else STATES_DST)
    if "one vehicle" in which:
        X = X[X.vehicles == 1]
    if "casualty" in which:
        X = X[X.casualty]
    if left_out is not None:
        X = X[X.place != left_out]
    return fit_shift(table(X, ahead, shift), pretended=bool(shift))[0]


MOVES = (50, 100, 150, 200, 250, 300)  # days by which the dates of DST are moved on paper


def shift():
    names = [
        "Brazil",
        "Brazil, states without DST",
        "Brazil, one vehicle",
        "Brazil, crashes with a casualty",
        "California",
        "California, one vehicle",
    ]
    jobs = (
        {(n, None, 0): (one, n) for n in names}
        | {("Brazil", s, 0): (one, "Brazil", s) for s in STATES_DST}
        | {("California", None, m): (one, "California", None, m) for m in MOVES}
    )
    done, out = run(None, jobs, 6), {}
    for n in names:
        r = done[(n, None, 0)]
        errors = [r["se_sampling"], r["se_years"]]
        if n == "Brazil":  # states left out one by one
            v = np.array([done[("Brazil", s, 0)]["s"] for s in STATES_DST])
            r["se_states"] = float(np.sqrt((len(v) - 1) / len(v) * ((v - v.mean()) ** 2).sum()))
            errors.append(r["se_states"])
        if n.startswith("California"):  # pretended dates
            r["se_pretended"] = float(
                np.sqrt(np.mean([done[("California", None, m)]["s"] ** 2 for m in MOVES]))
            )
            errors.append(r["se_pretended"])
        r["se"] = max(errors)
        out[n] = r
    a, b = out["Brazil"], out["California"]
    w = np.array([1 / a["se"] ** 2, 1 / b["se"] ** 2])
    out["both"] = dict(s=float((w * [a["s"], b["s"]]).sum() / w.sum()), se=float(w.sum() ** -0.5))
    for n, r in out.items():
        print(
            f"{n}: follows the clock by {100 * (1 - r['s']):.0f} % ({100 * (1 - r['s']) - 196 * r['se']:.0f} to {100 * (1 - r['s']) + 196 * r['se']:.0f})"
            + (f"; {r['cases']:,} crashes" if "cases" in r else ""),
            flush=True,
        )
    write("sleepiness", out)


# ---------------------------------------------------------------- serious crashes by the hour
SPANS = {"4 to 9 h": range(4, 9), "17 to 21 h": range(17, 21)}


def by_day(states, sleep_only=False):
    X, ahead = brazil(states)
    X = X[X.serious & ((X.kind == "asleep") if sleep_only else True)]
    days = pd.date_range("2007-01-01", X.d.max())
    H = np.zeros((len(days), 24))
    np.add.at(H, ((X.d - days[0]).dt.days.values, (X.m // 60).astype(int).values), 1.0)
    return days, H, ahead.reindex(days).values


def change_by_hour(states):
    """Share of each hour in the day's serious crashes: change with the clock ahead, from year, four annual
    waves and weekday; error from years resampled"""
    days, H, up = by_day(states)
    n = H.sum(1)
    year = np.where(days.month >= 7, days.year, days.year - 1)
    a, sw, k = (
        2 * np.pi * days.dayofyear.values / 365.25,
        np.r_[0, np.diff(up)] != 0,
        days.month * 100 + days.day,
    )
    M = np.column_stack(
        [(year[:, None] == np.unique(year)).astype(float)]
        + [f(j * a) for j in range(1, 5) for f in (np.cos, np.sin)]
        + [(days.weekday == d).astype(float) for d in range(1, 7)]
        + [up]
    )
    keep = (n >= 1) & ~sw & ~np.isin(k, [1224, 1225, 1231, 101])
    w, Y, ys = n * keep, H / np.maximum(n, 1)[:, None], np.unique(year[keep])
    A = np.array([(M[year == y].T * w[year == y]) @ M[year == y] for y in ys])
    B = np.array([(M[year == y].T * w[year == y]) @ Y[year == y] for y in ys])
    solve = lambda c: (np.linalg.pinv(np.tensordot(c, A, 1)) @ np.tensordot(c, B, 1))[-1]
    e, rng = solve(np.ones(len(ys))), np.random.default_rng(0)
    draws = np.array(
        [
            solve(np.bincount(rng.integers(0, len(ys), len(ys)), minlength=len(ys)).astype(float))
            for _ in range(300)
        ]
    )
    on = up == 1
    without = (w[on][:, None] * Y[on]).sum(0) / w[on].sum() - e
    return 100 * e, 100 * draws, 100 * without


def serious():
    out = {}
    for name, states in (("states with DST until 2019", STATES_DST), ("states without DST", STATES_ONE)):
        e, draws, without = change_by_hour(states)
        out[name] = dict(change=e.tolist(), se=draws.std(0).tolist(), without=without.tolist())
        for span, hours in SPANS.items():
            hours = list(hours)
            out[name][span] = dict(points=float(e[hours].sum()), se=float(draws[:, hours].sum(1).std()))
    # part of sleepiness: sleep-related serious crashes by hour on days with the clock not ahead, times the
    # change of the odds when the curve comes later by s hours
    s = json_load("sleepiness")["Brazil"]
    X, ahead = brazil(STATES_DST)
    T = table(X, ahead)
    th = fit_shift(T)[1]
    Q = T[T.u == 0]
    ordinary = (Q.n - Q.k).values
    expected = lambda v: np.bincount(
        Q.hour, ordinary * np.exp(design(Q, Q.hour.values - v) @ th), minlength=24
    )  # the curve itself moved by v hours
    X = X[X.serious]
    off = ahead.reindex(X.d).values == 0
    asleep = np.bincount((X.m[off & (X.kind == "asleep").values] // 60).astype(int), minlength=24)
    part = lambda v: 100 * asleep * (expected(v) / expected(0.0) - 1) / off.sum()
    values = {
        k: part(v)
        for k, v in (("found", s["s"]), ("low", s["s"] - 1.96 * s["se"]), ("high", s["s"] + 1.96 * s["se"]))
    }
    out["part of sleepiness"] = {k: v.tolist() for k, v in values.items()} | {
        span: {k: float(v[list(h)].sum()) for k, v in values.items()} for span, h in SPANS.items()
    }
    out["sleep-related, % of serious crashes"] = float(100 * asleep.sum() / off.sum())
    out["crashes caused by sleep, all states"] = int(
        (pd.read_parquet(DERIVED / "sleep_brazil.parquet", columns=["kind"]).kind == "asleep").sum()
    )
    for k in ("states with DST until 2019", "states without DST"):
        print(
            k,
            {
                span: f"{out[k][span]['points']:+.2f} +- {1.96 * out[k][span]['se']:.2f} points"
                for span in SPANS
            },
        )
    print(
        "part of sleepiness",
        {span: {k: round(v, 2) for k, v in out["part of sleepiness"][span].items()} for span in SPANS},
    )
    write("serious_by_hour", out)


def json_load(name):
    import json
    from paths import RESULTS

    return json.load(open(RESULTS / f"{name}.json"))


if __name__ == "__main__":
    for mode in sys.argv[1:] or ["read", "shift", "serious"]:
        globals()[mode]()
