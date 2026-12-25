# Daylight saving time shifts road deaths within the day but hardly changes their number

Code for the paper by **Abduxoliq Ashuraliyev** (Independent Researcher, Open Data Initiative, Tashkent, Uzbekistan; ORCID [0009-0003-5482-5526](https://orcid.org/0009-0003-5482-5526)).

When a law puts the clock one hour ahead, the first dark hour of the evening becomes light and the first light hour of the morning becomes dark, while most of work and school keeps to the same clock time. The paper uses more than 30 changes of clock laws and 452 switches of the clock as experiments on 2.9 million fatal crashes in twenty countries, monthly registers of 26 countries with 6.2 million road deaths, and 54 whole winters through which a law kept the clock ahead.

From this it shows:

- how many fewer fatal crashes the evening hour has when the law makes it light, and how many more the morning hour has when the law makes it dark, by country, change of law, year, clock time and season;
- that all other hours of the day have more fatal crashes with the clock ahead and give the gain back, so that the number of road deaths over the whole day hardly changes;
- that road deaths by month and whole winters with the clock ahead agree;
- for whom the light matters (people on foot, age, severity), that traffic and people on foot are not fewer in the light hour, and that street lamps do not replace daylight;
- what darkness itself adds to road deaths, whatever the clock, in the evening, in the morning and at night;
- how this toll has changed over the years in fifteen countries, and whether darkness itself has become more dangerous;
- what permanent daylight saving time or permanent standard time would move in the United States.

| Country | Source | Years | Fatal crashes |
|---|---|---|---|
| United States | FARS, National Highway Traffic Safety Administration | 1975–2024 | 1,833,113 |
| Brazil | Death certificates (SIM), Ministry of Health | 2006–2024 | 295,004 |
| Mexico | Death certificates, INEGI | 1998–2025 | 252,094 |
| Russia | Traffic police, project Karta DTP | 2015–2026 | 149,313 |
| Great Britain | STATS19, Department for Transport | 1979–2025 | 146,158 |
| Australia | Australian Road Deaths Database | 1989–2014 | 39,870 |
| Kazakhstan | Prosecutor General's Office, public crash map | 2013–2026 | 25,656 |
| Uruguay | National Road Safety Agency (UNASEV) | 2013–2019 | 3,190 |
| France | BAAC, Observatoire national interministériel de la sécurité routière | 2005–2025 | 71,246 |
| Poland | SEWIK, police (without 2013) | 2007–2024 | 50,410 |
| Belgium | Statbel | 2005–2025 | 14,585 |
| Czechia | Police, through the Transport Research Centre (CDV) | 2007–2025 | 10,647 |
| Portugal, mainland | Road safety authority (ANSR), district reports | 2004–2018 | 9,362 |
| Slovenia | Police | 1995–2024 | 5,421 |
| Israel | Central Bureau of Statistics, through the project Anyway | 2013–2025 | 4,213 |
| Spain, Catalonia | Servei Català de Trànsit | 2010–2023 | 3,092 |
| Italy, city of Rome | City police | 2006–2022 | 2,264 |
| Slovakia, main roads | Police | 2012–2025 | 1,985 |
| Lithuania | Police (without 2022) | 2013–2023 | 1,813 |
| Estonia | Transport Administration | 2011–2025 | 904 |
| Spain, city of Madrid | City police | 2010–2025 | 468 |

The registers by month are those of Armenia, Australia, Azerbaijan, Belarus, Brazil, Canada, Chile, Estonia, Finland, France, Georgia, Great Britain, Israel, Jordan, Kyrgyzstan, Latvia, Lithuania, Mexico, Morocco, Namibia, New Zealand, Norway, Russia, Turkey, the United States (1962–1973 and 1975–2024) and West Germany; three more records are shown apart (Australia 1969–1978, Colombia, Iran). The records typed or read for whole winters are described in `data/typed/road_deaths_winters_sources.md`. All sources are public. No file with names of persons is used.

**Data:** Zenodo, doi:[10.5281/zenodo.25629574](https://doi.org/10.5281/zenodo.25629574) (all versions)

---

## Quick start

```bash
git clone https://github.com/ProgrmerJack/Clock-Laws-Road-Deaths.git && cd Clock-Laws-Road-Deaths
pip install -r requirements.txt

# 1. figures and list of numbers, from the results in this repository (seconds); Extended Data Fig. 5 also needs the
#    crash records of Brazil and California from step 3
python figures/scripts/main_figures.py && python figures/scripts/extended_data.py extended1 extended2 extended3 extended4 extended6
python pipeline/13_numbers.py

# 2. the main results again, from the five tables on Zenodo (about 30 minutes with 24 processors): save the .parquet files
#    of the record in data/derived/, then
python pipeline/00_fetch_inputs.py places weather        # small files: towns, monthly temperatures
python pipeline/03_two_hours.py
python pipeline/04_when_and_whom.py hours lamps single_countries first_dark_hour
python pipeline/05_other_hours.py
python pipeline/06_total_number.py counts made_up steps windows odd_even shape new_laws april
python pipeline/06b_season_model.py
python pipeline/07_registers.py fit midday on_foot both
python pipeline/07b_winters.py
python pipeline/08_other_laws.py
python pipeline/04b_dark.py by_year                      # with results/darkness.json and nights.json of this repository

# 3. everything from the files of the agencies: about 9 GB of public files, 15 GB once California's crash database is
#    unpacked; allow several hours, servers are asked for one file at a time. Brazil's highway crashes are saved by hand,
#    and the smaller crash records and the traffic counts of Europe come from pipeline/sources/ (see data/README.md)
python pipeline/00_fetch_inputs.py
./run_pipeline.sh        # raw files to figures, about 35 minutes with 24 processors and 32 GB of memory
```

The data can lie in another folder: set `CLOCK_LAWS_DATA`. Results are written to `results/`, or to `CLOCK_LAWS_RESULTS`.

## Repository layout

```
├── paths.py                   every folder in one place
├── run_pipeline.sh            runs all steps in order
├── lib/                       shared modules
│   ├── light.py               sunrise and sunset; the two hours whose light a law decides; the comparison hours; the parts of the day
│   ├── clocks.py              legal time from the time zone database; the clock that is not ahead; Passover, Ramadan and its feasts
│   ├── estimate.py            odds model, number of crashes a week, random effects, years before and after a law
│   ├── crashes.py             the common table and one estimate for every country
│   └── drawing.py             style of the figures
├── pipeline/
│   ├── 00_fetch_inputs.py     downloads the public files, one request at a time
│   ├── 01_read_records.py     one table for every source
│   ├── 02_fatal_crashes.py    one table for all countries, one row a fatal crash
│   ├── 03_two_hours.py        the evening hour and the morning hour: countries, single changes, years, profile, other choices
│   ├── 04_when_and_whom.py    clock time, season, road user, age, severity, street lighting; the first hour after sunset
│   ├── 04b_dark.py            the added risk in the dark, by laws and by dark against light places, and its toll over the years
│   ├── 05_other_hours.py      unchanged hours; the two hours in number; weeks compared between years
│   ├── 06_total_number.py     the whole day and its parts: the step at every switch of the clock, and at dates without a switch; plain counts; all injuries
│   ├── 06b_season_model.py    the same steps with the season learned from all years together
│   ├── 07_registers.py        the whole day: road deaths by month in 26 countries; people on foot; both designs together
│   ├── 07b_winters.py         whole winters with the clock ahead; regions moved for good
│   ├── 08_other_laws.py       other clock laws in the United States, over the whole day
│   ├── 09_mexico_brazil.py    the end of daylight saving time in Mexico and Brazil; police records
│   ├── 10_legal_time.py       do the recorded times follow the legal clock?
│   ├── 11_sleepiness.py       crashes of sleeping drivers in Brazil and California
│   ├── 12_traffic.py          hourly traffic in the United States, Norway, England and Germany, and people on foot in three cities, around the switch
│   ├── 13_numbers.py          every number of the paper with its result file
│   └── sources/               how the smaller crash records, the traffic counts of Europe and the monthly deaths were fetched and joined, one folder a group of countries
├── figures/
│   ├── scripts/               main_figures.py, extended_data.py
│   └── output/                the figures
├── results/                   JSON files written by the pipeline
├── data/                      typed/ (small tables copied from printed sources), raw/ (as published), derived/ (made by the pipeline); see data/README.md
└── docs/FINDINGS.md           the numbers of the paper, with their result files
```

Each script starts with a description of what it computes and which file it writes.

## From results to the paper

| Paper item | Script (mode) | Result file |
|---|---|---|
| Fig. 4a (plain counts by week from the switch) | `06_total_number.py counts` | `weekly_counts.json` |
| Fig. 1b,c, Fig. 4b, Supplementary Note 3 (parts of the day and whole day at the switches; first week after a switch) | `06_total_number.py steps` | `steps.json` |
| Fig. 1d (what a clock law changes and what darkness adds) | `06_total_number.py steps`, `04b_dark.py darkness` | `steps.json`, `darkness.json` |
| Fig. 2a,b (all countries) | `03_two_hours.py countries`, `05_other_hours.py numbers` | `countries.json`, `numbers.json` |
| Fig. 2c,d, Extended Data Fig. 1 (profile by minutes) | `03_two_hours.py profile` | `profile.json` |
| Fig. 3a–c (clock time, season, people on foot) | `04_when_and_whom.py hours` | `hours_seasons.json` |
| Fig. 3c (road user, age) | `04_when_and_whom.py people` | `people.json` |
| Fig. 6a, Supplementary Note 9 (the added risk in the dark) | `04b_dark.py darkness` | `darkness.json` |
| Fig. 6b, Supplementary Note 9 (the toll of darkness by country and year) | `04b_dark.py by_year` | `darkness_by_year.json` |
| Fig. 6c, Supplementary Note 9 (the same evening hour in light and in dark over fifty years) | `04b_dark.py same_hour` | `darkness_same_hour.json` |
| Fig. 6d,e, Supplementary Note 9 (dark and light at the same clock time in different places) | `04b_dark.py by_place` | `darkness_by_place.json` |
| Fig. 6f, Supplementary Note 9 (dark and light nights in the north; vehicles at night) | `04b_dark.py nights`, `traffic` | `nights.json`, `nights_traffic.json` |
| Fig. 3d (severity) | `04_when_and_whom.py severity`, `09_mexico_brazil.py police` | `severity.json`, `police.json` |
| Fig. 4c, Supplementary Note 6 (crashes and traffic by hours from sunset; people on foot counted) | `06_total_number.py steps`, `12_traffic.py` | `steps.json`, `traffic.json`, `traffic_europe.json`, `walkers.json` |
| Fig. 4d (all injuries at the switches) | `06_total_number.py injuries` | `injuries.json` |
| Fig. 4d, Extended Data Fig. 6, Supplementary Table 2 (road deaths by month) | `07_registers.py fit`, `on_foot`, `both` | `registers.json`, `registers_on_foot.json`, `whole_day.json` |
| Fig. 5, Supplementary Table 3 and Note 7 (whole winters) | `07b_winters.py fit`, `two_hours` | `winters.json`, `winter_two_hours.json` |
| Supplementary Note 7 (regions moved for good) | `07b_winters.py for_good` | `moved_for_good.json` |
| Extended Data Fig. 2a–f (six changes year by year) | `03_two_hours.py years` | `years.json` |
| Extended Data Fig. 4a,b, Supplementary Note 3 (dates without a switch; weeks compared between years; the check at midday) | `06_total_number.py made_up`, `05_other_hours.py totals`, `midday`, `07_registers.py midday` | `steps_made_up.json`, `totals.json`, `totals_midday.json`, `registers_midday.json` |
| Extended Data Fig. 4c, Supplementary Note 3 (all other hours in other ways; the US laws of 1987 and 2007; the same days of the year) | `06_total_number.py windows`, `new_laws`, `05_other_hours.py equal_days` | `windows.json`, `new_laws.json`, `equal_days.json` |
| Extended Data Fig. 4b,c, Supplementary Note 3 (season learned from all years) | `06b_season_model.py` | `season_model_made_up.json`, `season_model.json` |
| Supplementary Note 3 (dates without a switch in odd and in even years; a smooth season without an effect of the clock) | `06_total_number.py odd_even`, `shape` | `steps_odd_even.json`, `steps_smooth_season.json` |
| Supplementary Note 3 (April since the law of 1987) | `06_total_number.py april` | `april.json` |
| Extended Data Fig. 3 (street lighting) | `04_when_and_whom.py lamps` | `street_lighting.json` |
| Extended Data Fig. 5, Supplementary Note 4 (sleeping drivers) | `11_sleepiness.py` | `sleepiness.json`, `serious_by_hour.json` |
| Extended Data Fig. 2g,h (other choices) | `03_two_hours.py checks`, `05_other_hours.py numbers` | `checks.json`, `numbers.json` |
| Extended Data Table 1 | `02_fatal_crashes.py` | `table1_fatal_crashes.csv`, `table1_continent.csv` |
| Extended Data Table 2 (every change of a law) | `03_two_hours.py events` | `events.json` |
| Extended Data Table 3 (other laws) | `08_other_laws.py` | `other_laws.json` |
| Extended Data Table 4 (Mexico and Brazil) | `09_mexico_brazil.py deaths`, `choices` | `end_of_dst.json`, `end_of_dst_choices.json` |
| Supplementary Note 2 (deaths a season) | `09_mexico_brazil.py balance` | `end_of_dst_balance.json` |
| Supplementary Table 4 (single countries of the continent) | `04_when_and_whom.py single_countries` | `continent_by_country.json` |
| Discussion (the first hour after sunset) | `04_when_and_whom.py first_dark_hour` | `first_dark_hour.json` |
| Periods since the law | `09_mexico_brazil.py since`, `03_two_hours.py checks` | `since_the_law.json`, `checks.json` |
| Placebo changes in Russia | `03_two_hours.py made_up` | `made_up.json` |
| Supplementary Notes 1 and 2 | `10_legal_time.py`, `09_mexico_brazil.py places` | `legal_time.json`, `mexico_places.json` |
| Supplementary Note 8 (Morocco by hour of the clock) | `03_two_hours.py morocco` | `morocco_hours.json` |
| Supplementary Note 5 (Kazakhstan) | `05_other_hours.py parts`, `03_two_hours.py checks` | `other_hours.json`, `checks.json` |

A few numbers of the supplement are not recomputed here: the injuries among 133 million visits to emergency rooms (Note 2, from a separate study of those records), and in Note 7 the share of the first quarter in Hong Kong's road deaths, the errors of the first design for whole winters and the first version of its estimate.

## Names in the result files

`evening`: the evening hour, light (clock ahead) against dark (clock not ahead). `morning`: the morning hour, dark (clock ahead) against light. `late evening` is called the later evening in the paper, `badly hurt` seriously injured, `made up` placebo, `somebody on foot` a crash involving pedestrians, `nobody on foot` one without. `log` is the logarithm of the ratio, `se` its error; the change in per cent is 100 (exp(log) − 1). In `end_of_dst*.json`, `police.json` and `mexico_places.json` the comparison runs the other way, years after the law against years before: `evening` is the hour that turned dark. `n_ahead`, `n_not`: crashes in the hour with the clock ahead and not ahead. In `steps.json`, `of 1,000` gives the share of each part of the day among 1,000 fatal crashes with the clock not ahead and its change, with `low` and `high`; `se_model` is the error of the model alone, `se` the larger of this and the scatter at dates without a switch. In `registers.json`, `first` and `last` of Iran are years of the Persian calendar. In `winters.json`, a winter bears the year of its January; `ratio` is the number of deaths in the winter for each death in the halves of the year beside it, `value` its logarithm without temperature and feasts, `plain` the difference before they were taken out, `own_error` the error before it was widened.

## Reproduction

Random draws have fixed seeds, so that a second run gives the same files, exactly or to rounding error (relative differences below 1e-8). Version 1.0.0 was run in full from the raw files into empty folders, and step 2 above from the tables on Zenodo alone; all tables and result files agreed with those in this repository. Version 1.1.0 adds the toll of darkness over the years (`04b_dark.py by_year`, `same_hour`) and changes no earlier result; its new parts were run from the raw files in the same way. All figures but Extended Data Fig. 5, which reads single crash records, were also drawn from the result files alone, in a fresh copy of this repository: they were identical, and with another version of the font library (FreeType) only the edges of letters differed. `codecheck.yml` lists the outputs for an independent check. The main estimates were also recalculated from the raw files with separate code.

## Citation

> Ashuraliyev, A. Daylight saving time shifts road deaths within the day but hardly changes their number. (2026).
> Data and code: doi:10.5281/zenodo.25629574.

## Licence

Code: MIT (see `LICENSE`). Tables, results and figures: CC BY 4.0; the records of the agencies keep the terms of their publishers (see `data/LICENSES.md`).
