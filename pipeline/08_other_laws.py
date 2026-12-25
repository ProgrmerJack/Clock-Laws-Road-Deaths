"""What would other clock laws move in the United States over the whole day?

People killed a year (2015 to 2024 without 2020 and 2021) in six parts of the day, multiplied by the change
that each part had with the clock ahead (results/steps.json): on the days now on standard time for DST all
year, in reverse on the days now on DST for standard time all year. The change of the whole day comes from the
estimate for all fatal crashes, not from the sum of the parts. For DST all year the change of the whole day is
also given by the whole winters of other countries with the clock ahead, whose range is wider. Alaska, Arizona
and Hawaii are left out. The first week after the clock goes forward, which neither law would have, is given
apart. Needs results/steps.json (06_total_number.py) and results/winters.json (07b_winters.py). ->
results/other_laws.json (Extended Data Table 3)"""

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from paths import DERIVED, RESULTS
import clocks
from crashes import write
from light import DAY, whole_day

YEARS = 8

if __name__ == "__main__":
    effect = json.load(open(RESULTS / "steps.json"))
    X = pd.read_parquet(DERIVED / "fatal_crashes.parquet", filters=[("country", "==", "United States")])
    X = X[
        X.d.dt.year.between(2015, 2024)
        & ~X.d.dt.year.isin([2020, 2021])
        & ~X.area.isin(["Phoenix", "Honolulu"])
    ]
    X["part"] = whole_day(X.after_sunset, X.after_sunrise)
    # days on standard time when 366 lives a year were calculated for DST all year (Coate and Markowitz 2004:
    # 1998 and 1999)
    A = pd.read_parquet(DERIVED / "united_states.parquet", columns=["d", "state", "dead"])
    A = A[A.d.dt.year.isin([1998, 1999]) & ~A.state.isin([2, 4, 15])]
    clock = clocks.offsets("America/New_York", "1998-01-01", "1999-12-31")
    S = X[X.ahead == 0]
    out = dict(
        killed_a_year=float(X.dead.sum() / YEARS),
        killed_a_year_on_standard_days_1998_1999=float(A.dead[A.d.map(clock).values == -300].sum() / 2),
        share_june_to_august=float(
            X.dead[(X.ahead == 1) & X.d.dt.month.isin([6, 7, 8])].sum() / X.dead[X.ahead == 1].sum()
        ),
        share_december_to_february=float(S.dead[S.d.dt.month.isin([12, 1, 2])].sum() / S.dead.sum()),
    )
    print({k: round(v, 3) for k, v in out.items()})
    for law, ahead_now, sign in (("DST all year", 0, 1), ("standard time all year", 1, -1)):
        killed = X[X.ahead == ahead_now].groupby("part").dead.sum() / YEARS
        near = ["around sunset", "around sunrise"]
        killed["around sunset and sunrise"], killed["all other hours"], killed["all"] = (
            killed[near].sum(),
            killed.drop(near).sum(),
            killed.sum(),
        )
        for who in ("United States", "together"):
            rows = {}
            for p in [*DAY, "around sunset and sunrise", "all other hours", "all"]:
                e = effect["whole day" if p == "all" else p][who]
                change = [
                    float(killed[p] * (np.exp(sign * e["log"] + z * e["se"]) - 1)) for z in (0, -1.96, 1.96)
                ]
                rows[p] = dict(killed_now=float(killed[p]), change=change[0], low=change[1], high=change[2])
            out[f"{law}, effects of {'all countries' if who == 'together' else who}"] = rows
            print(
                f"{law}, effects of {who}: "
                + "; ".join(
                    f"{p} {r['killed_now']:.0f} now, {r['change']:+.0f} ({r['low']:+.0f} to {r['high']:+.0f})"
                    for p, r in rows.items()
                ),
                flush=True,
            )
    winters, now = (
        json.load(open(RESULTS / "winters.json"))["together"],
        out["DST all year, effects of United States"]["all"]["killed_now"],
    )
    out["DST all year, by whole winters of other countries"] = {
        k: float(now * (np.exp(winters["log"] + z * winters["se"]) - 1))
        for k, z in (("change", 0), ("low", -1.96), ("high", 1.96))
    }
    print(
        "DST all year, by whole winters of other countries:",
        {k: round(v) for k, v in out["DST all year, by whole winters of other countries"].items()},
    )
    spring, week = (
        effect["first week after the clock goes forward"]["United States"],
        X.dead.sum() / YEARS / 52,
    )
    out["first week after the clock goes forward"] = dict(
        change=float(week * (np.exp(spring["log"]) - 1)),
        low=float(week * (np.exp(spring["log"] - 1.96 * spring["se"]) - 1)),
        high=float(week * (np.exp(spring["log"] + 1.96 * spring["se"]) - 1)),
    )
    print(
        "killed a year in the first week after the clock goes forward, more than expected:",
        {k: round(v) for k, v in out["first week after the clock goes forward"].items()},
    )
    write("other_laws", out)
