# Data

`typed/` holds small tables copied from printed or scattered sources; every row names its source. `raw/` holds the files as published; the pipeline never changes them. `derived/` holds the tables made by `pipeline/01_read_records.py`, `02_fatal_crashes.py` and `07_registers.py`. Only `typed/` is part of the repository. The tables behind the main results are on Zenodo (doi:[10.5281/zenodo.25629574](https://doi.org/10.5281/zenodo.25629574)); save them in `derived/`. The terms of every publisher are in `LICENSES.md`.

## Tables on Zenodo

| File | One row | Rows |
|---|---|---|
| `fatal_crashes.parquet` | A fatal crash in one of the twenty countries, 1975–2026 | 2,920,808 |
| `united_states.parquet` | A fatal crash in the United States, 1975–2024, with place, area and light | 1,872,464 |
| `great_britain_days.parquet`, `continent_days.parquet` | Crashes with a casualty of one day, part of the day and severity | 1,082,666; 721,181 |
| `registers.parquet` | People killed on the road in one month and place, 1962–2026 | 73,190 |

**`fatal_crashes.parquet`.** `country`, `area` (time zone, state, region or country within which crashes are compared), `tz` (name in the IANA time zone database), `d` (day), `m` (minute of the day on the legal clock), `ahead` (1: the law had the clock one hour ahead; 0: not), `sunrise` and `sunset` (minutes of the day on the clock that is not ahead), `after_sunrise` and `after_sunset` (minutes of the legal clock since then), `dead` (people killed), `foot` (more than 0: somebody on foot was hit; in Mexico, Brazil, Uruguay and Australia: killed), `window` (`evening`: the evening hour; `morning`: the morning hour; `unchanged`: the comparison hours; empty: twilight), `year`, `month` and `week` (in the south the year of the summer), `mixed` (the clock was switched in this week; for Great Britain, the continent and Israel: on this day), `season`, `time`, `cluster` and `weekdays` (the groups of the free terms and of the errors).

**`united_states.parquet`.** `d`, `m` and `tz` as above, `state` (FARS code), `place` (state × 1,000 + county), `lat` (mean of the state), `county_lat` and `lon` (median of the county), `dead`, `foot` and `foot_dead` (people on foot involved and killed), `urban` (1: town), `lit` (in the dark, 1: street lamps lit, 0: none).

**`great_britain_days.parquet`, `continent_days.parquet`.** `d`, `window`, `part` (part of the day), `severity` (1 fatal, 2 serious, 3 slight), `foot`, `n` (number of crashes), `share_lit` and `lit_class` (share of lit streets among the crashes in the dark at the same place), `ahead` and the groups as above.

**`registers.parquet`.** `register` (country or record), `place`, `region`, `year`, `month`, `n` (people killed), `foot` (of these on foot, where the register says so), `ahead` (share of the days of the month on which the clock was one hour ahead). For Iran, year and month are those of the Persian calendar.

## Files of the agencies

`python pipeline/00_fetch_inputs.py` downloads the files of the table below, with three exceptions: Brazil's highway crashes (`prf/`) are saved by hand, and `world/europe/` and `traffic_europe/` were fetched and joined by the scripts in `pipeline/sources/`, like the monthly deaths of the winters in `typed/`. These scripts, one folder for each group of countries, document how each table was made; some of them start from tables typed from scanned pages. Their working folder is `raw/sources/<group>/`, or the folder named in `CLOCK_LAWS_SOURCES`. Files that the websites no longer hold were read from the Internet Archive; the lists of these addresses are kept beside the scripts.

| Folder in `raw/` | Records | Publisher and address |
|---|---|---|
| `fars/<year>.zip` | Fatal crashes, United States, 1975–2024 | National Highway Traffic Safety Administration, static.nhtsa.gov/nhtsa/downloads/FARS |
| `sim/<year>.zip` | Death certificates, Brazil, 1979–2024 (no hour before 2006, no day before 1996) | Ministry of Health, SIM, opendatasus.saude.gov.br |
| `inegi/DEFUN_<years>.zip` | Death certificates, Mexico, 1998–2025 (before 1998 neither day nor hour) | INEGI, Estadísticas de Defunciones Registradas; published by SS/DGIS, SINAIS, dgis.salud.gob.mx |
| `atus/atus_anual_csv_1997_2025.zip` | Crashes in urban and suburban areas, Mexico, release of 12 November 2026 (120,736,852 bytes) | INEGI, Accidentes de Tránsito Terrestre en Zonas Urbanas y Suburbanas |
| `prf/<year>.zip` | Crashes on federal highways, Brazil, 2007–2026, one row a crash ("agrupados por ocorrência") | Polícia Rodoviária Federal, gov.br/prf, Dados Abertos: save each yearly file by hand under its year |
| `switrs/switrs.sqlite.gz` | Crashes in California, 2001–2020 (1.3 GB, 6.4 GB unpacked) | California Highway Patrol; archived by A. Gude, zenodo.org/records/4284843 |
| `world/ru/<region>.geojson.zip` | Crashes with a casualty, Russia, 2015 to January 2026 | Traffic police; project Karta DTP, dtp-stat.ru/opendata |
| `world/kz_fatal.parquet`, `world/kz_all/` | Crashes with a death, and all recorded crashes, Kazakhstan, 2012–2026 | Committee on Legal Statistics of the Prosecutor General's Office, gis.kgp.kz, service KPSSU/DTP |
| `world/uy/<year>.csv` | People killed on the road, Uruguay, 2013–2019 | UNASEV, catalogodatos.gub.uy (licence: Licencia de DAG de Uruguay) |
| `world/au_fatalities_sep2026.xlsx` | People killed on the road, Australia, edition of September 2026 | Bureau of Infrastructure and Transport Research Economics, datahub.roadsafety.gov.au (copy of the Internet Archive) |
| `world/gb/collisions_1979_latest.csv`, `casualties_1979_latest.csv` | Crashes with a casualty reported to the police (STATS19), Great Britain, 1979–2025 (2.5 GB) | Department for Transport, data.dft.gov.uk/road-accidents-safety-data (Open Government Licence v3.0) |
| `world/fr/caract_<year>.csv`, `usagers_<year>.csv` | Crashes with a casualty, France, 2005–2025 | ONISR, base BAAC, data.gouv.fr (Licence Ouverte) |
| `world/europe/<country>` | Crashes with a person killed or seriously injured (Estonia and Lithuania: with anybody hurt), one row a crash; every row names its source, except in Portugal and Rome one address a report or month | Belgium: Statbel. Catalonia: Servei Català de Trànsit. Czechia: police through nehody.cdv.cz. Estonia: Transport Administration, andmed.eesti.ee. Israel: Central Bureau of Statistics through anyway.co.il. Lithuania: police, data.gov.lt (CC BY 4.0). Madrid: city police, datos.madrid.es. Poland: police (SEWIK), mocniak.pl/sewik. Portugal: district reports of ANSR, ansr.pt. Rome: city police, dati.comune.roma.it. Slovakia: police, minv.sk. Slovenia: police, policija.si |
| `world/norway/crashes_<page>.json.gz` | Crashes with somebody hurt or killed, Norway, 1977–2025, 800 a page (number killed not public) | Norwegian Public Roads Administration, national road database, object type 570, nvdbapiles.atlas.vegvesen.no (NLOD) |
| `world/norway/stations.csv`, `traffic.csv` | Vehicles an hour at permanent stations by latitude, Norway, every second week of 2019 and 2023 | Norwegian Public Roads Administration, trafikkdata.no (NLOD) |
| `world/geonames/cities500.zip` | Places of towns (used for Slovakia) | GeoNames, download.geonames.org (CC BY 4.0) |
| `traffic_europe/traffic_by_station_checked.parquet` | Vehicles by station, day and hour around the switches: Norway 2016–2019, England 2017–2019, Germany 2010–2019 without 2016 | trafikkdata.no; National Highways, webtris.nationalhighways.co.uk; Bundesanstalt für Straßenwesen |
| `foot/` | People on foot and on bicycles at automatic counters: Zurich 2010–2025, Basel 2024–2026, Melbourne 2009–2022 | data.stadt-zuerich.ch; data.bs.ch; data.melbourne.vic.gov.au |
| `weather/cru/` | Monthly mean temperature by country, 1901–2025 | Climatic Research Unit, CRU CY 4.10, crudata.uea.ac.uk |
| `nchs/mort<year>.csv.zip` | Death certificates, United States, 1962–1973 (month and state; 1972 a sample of one half) | National Center for Health Statistics; copies of the National Bureau of Economic Research, data.nber.org/mortality |
| `inegi_dbf/` | Death certificates, Mexico, 1990–1997 (month, no day) | INEGI, inegi.org.mx, Estadísticas de Defunciones Registradas |
| `registers/itf_road_deaths_short_term.csv` | Road deaths by month as reported by 46 countries | International Transport Forum, short-term statistics, sdmx.oecd.org, data flow DF_STFAT |
| `registers/DEFUNCIONES_FUENTE_DEIS_1990_2023_CIFRAS_OFICIALES.zip` | Death register, Chile, 1990–2023 (used from 2000, when it is complete) | Ministry of Health, DEIS, repositoriodeis.minsal.cl |
| `tmas/<year>_<season>.json` | Vehicles by state, day and clock hour at permanent count stations, United States, March, October and November of 2016–2019 | Federal Highway Administration, TMAS, data.transportation.gov |
| `municipios.csv`, `ibge_pop2022.json` | Places and population of Brazil's municipalities | github.com/kelvins/municipios-brasileiros; IBGE, census of 2022 |
| `mx_map/<state>.json` | Map and population of Mexico's municipalities | INEGI, gaia.inegi.org.mx |

The files of Kazakhstan, Great Britain and the International Transport Forum grow with time under the same address; those used here were fetched on 24 December 2026. Later copies hold more months and give slightly other numbers.

The analysis is the author's own and does not represent a position of INEGI, the Ministry of Health of Mexico or any other publisher.

## Tables in `typed/`

| File in `typed/` | What it holds |
|---|---|
| `road_deaths_europe.csv` | People killed by month: France 1954–2025 (ONISR), Norway 1973–2025 (Statistics Norway, yearbooks and table 06794), West Germany 1976–1985 (Statistisches Bundesamt, read from scanned volumes), Finland 1985–2025 (Statistics Finland). The months add up to the published yearly totals, except in West Germany 1979–1981 (0.2 to 0.5% less: late reports without a month) |
| `road_deaths_iran_australia.csv` | Iran, March 2005 to January 2011, by months of the Persian year (Legal Medicine Organization); Australia by state, December 1968 to December 1978 (Bureau of Census and Statistics, monthly bulletins). All rows and columns add up to the printed totals |
| `road_deaths_winters.csv`, `road_deaths_winters_sources.md` | People killed by month: Turkey, Great Britain, Russia, Belarus, Kyrgyzstan, Georgia, Armenia, Morocco, Namibia, Jordan, Colombia, United States 1968–1978, with definitions, breaks and checks |
| `population.csv` | People by country and year, 1975–2025 (World Bank, World Development Indicators, SP.POP.TOTL, update of 16 December 2026, api.worldbank.org) |
| `morocco_by_hour.csv` | Morocco, crashes without and with a death, killed, slightly and seriously injured by hour of the clock, whole years 2011, 2014-2016 and 2018-2024 | Ministry of Transport, Recueil des statistiques des accidents corporels (address in every row; 2015 typed from the page; all columns add up to the printed totals) |
| `dst_by_state_united_states.csv`, `dst_by_state_united_states_sources.md` | Daylight saving time by American state and year, 1959–1973, with the sources and the decisive passages |

**Notes on the codes.** Place of death: Mexico `SITIO_OCUR` 10 public road, 12 other place; Brazil `LOCOCOR` 4 public road, 5 other. Cause: ICD-10 V01–V89; V0x people on foot; before ICD-10 E810–E819 and E826–E829 (ICD-9, Brazil and Mexico), E810–E825 (ICD-7) and E810–E819 (ICD-8) in the United States, where codes 830 to 838 of ICD-8 are accidents on water. Great Britain: severity 1 fatal, 2 serious, 3 slight; casualty type 0 on foot; light 4 dark with lights lit, 5 lights unlit, 6 no lighting. United States: person type 5 (3 until 1981) on foot, without cyclists. People killed on foot in the United States with their age are in `derived/united_states_on_foot.parquet`; ages above 97 (until 2008) and 997 stand for unknown. France: injury 2 killed, 3 in hospital, user 3 on foot, light 5 lamps lit. Kazakhstan, type of crash `fd1r08p1`: 01 collision, 05 person on foot hit. Russia: "Наезд на пешехода" person on foot hit; the source has no crashes of Moscow Oblast for most months of 2016–2021 and none of Kamchatka before 2022. Sleep: Brazil "condutor dormindo"; California `party_drug_physical` I (sleepy or fatigued) or cause "fell asleep", without alcohol. Times at exactly 0:00 often stand for "unknown" and are left out.
