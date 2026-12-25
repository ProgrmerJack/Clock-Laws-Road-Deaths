"""Namibia: every year from the latest edition whose months are sound -> namibia_monthly_checked.csv. The
edition of 2019 is not used: it spreads the deaths of 2014 to 2017 over the months quite differently from all
other editions."""

import os

import pandas as pd

# working folder with the downloaded originals
SOURCES = os.environ.get("CLOCK_LAWS_SOURCES", "data/raw/sources")

O = SOURCES + "/deaths_morocco_namibia/"
d = pd.read_csv(O + "namibia_monthly.csv", dtype=str, keep_default_na=False)
W = "https://web.archive.org/web/"
B = "http://www.mvafund.com.na/index.php/shortcode/accordion/tab?download="
new = {
    "2015": (
        [67, 41, 68, 68, 51, 51, 73, 56, 57, 52, 76, 60],
        720,
        "2018",
        W + "20200227085501/" + B + "116:road-crash-and-claims-report-2018",
    ),
    "2016": (
        [62, 46, 54, 62, 60, 78, 50, 54, 65, 44, 72, 90],
        737,
        "2020",
        W + "20211223111300/" + B + "139:mva-fund-road-crash-claims-report-2020",
    ),
}
for y, (v, t, e, u) in new.items():
    assert sum(v) == t
    for m, x in enumerate(v, 1):
        i = d.index[(d.year == y) & (d.month == str(m))]
        assert len(i) == 1
        d.loc[i, "killed"] = str(x)
        d.loc[i, "source_url"] = u
        d.loc[i, "definition"] = d.loc[i, "definition"].str.replace(
            r"report \d{4}$", "report " + e, regex=True
        )
d.to_csv(O + "namibia_monthly_checked.csv", index=False)
o = pd.read_csv(O + "namibia_monthly.csv")
n = pd.read_csv(O + "namibia_monthly_checked.csv")
c = o.killed != n.killed
print(list(n.columns), len(n))
print(pd.concat([o[c][["year", "month", "killed"]], n[c].killed.rename("new")], axis=1))
print(n.groupby("year").killed.sum().to_dict())
w = n[n.month.between(4, 8)].groupby("year").killed.sum()
t = n.groupby("year").killed.sum()
print((100 * w / t).round(1).to_dict())
print(
    "share 2012-16 %.1f; 2018,19,22,23,24 %.1f"
    % (
        100 * w.loc[2012:2016].sum() / t.loc[2012:2016].sum(),
        100 * w[[2018, 2019, 2022, 2023, 2024]].sum() / t[[2018, 2019, 2022, 2023, 2024]].sum(),
    )
)
