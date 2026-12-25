"""Downloads the public files into data/raw/, one request at a time, with a pause after each.

usage: 00_fetch_inputs.py [source ...] (default: all)
sources: united_states mexico mexico_cities brazil california russia kazakhstan uruguay australia great_britain
         france norway norway_traffic traffic people_on_foot weather registers places

Files that exist are not fetched again. Brazil's highway crashes have to be saved by hand (see data/README.md)."""

import gzip
import json
import re
import shutil
import sys
import time
import urllib.parse
import urllib.request
import zipfile
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from paths import RAW


def get(url, timeout=120):
    for wait in (5, 15, 45, 0):
        try:
            request = (
                url
                if isinstance(url, urllib.request.Request)
                else urllib.request.Request(url, headers={"User-Agent": "research-script"})
            )
            return urllib.request.urlopen(request, timeout=timeout).read()
        except Exception as error:
            print(
                f"{type(error).__name__}: {str(getattr(url, 'full_url', url))[:100]}; next try in {wait} s",
                flush=True,
            )
            time.sleep(wait)
    raise SystemExit("no answer: " + str(getattr(url, "full_url", url)))


def save(url, target, pause=1.0):
    target.parent.mkdir(parents=True, exist_ok=True)
    if target.exists():
        return
    part = target.with_name(target.name + ".part")  # a file that broke off never carries the final name
    for wait in (5, 15, 45, None):
        try:
            with (
                urllib.request.urlopen(
                    urllib.request.Request(url, headers={"User-Agent": "research-script"}), timeout=120
                ) as answer,
                open(part, "wb") as file,
            ):
                shutil.copyfileobj(answer, file, 1 << 20)
            break
        except Exception as error:
            if wait is None:
                raise SystemExit("no answer: " + url)
            print(f"{type(error).__name__}: {url[:100]}; next try in {wait} s", flush=True)
            time.sleep(wait)
    part.rename(target)
    print(target.relative_to(RAW), f"{target.stat().st_size:,} bytes", flush=True)
    time.sleep(pause)


def united_states():
    """Fatality Analysis Reporting System, National Highway Traffic Safety Administration"""
    for y in range(1975, 2025):
        save(
            f"https://static.nhtsa.gov/nhtsa/downloads/FARS/{y}/National/FARS{y}NationalCSV.zip",
            RAW / f"fars/{y}.zip",
        )


def mexico():
    """Death files of INEGI as published by the Ministry of Health (DGIS)"""
    names = ["1998-1999", "2000-2001", "2002-2003", "2004-2011", "2012-2013", *map(str, range(2014, 2026))]
    for n in names:
        save(
            f"http://www.dgis.salud.gob.mx/descargas/datosabiertos/defunciones/DEFUN_{n}.zip",
            RAW / f"inegi/DEFUN_{n}.zip",
        )


def mexico_cities():
    """Road crashes in urban and suburban areas (ATUS), INEGI, release of 12 November 2026"""
    save(
        "https://www.inegi.org.mx/contenidos/programas/accidentes/datosabiertos/conjunto_de_datos_atus_anual_csv.zip",
        RAW / "atus/atus_anual_csv_1997_2025.zip",
    )


def brazil():
    """Mortality Information System (SIM), Ministry of Health; the files before 2006 hold no hour and serve
    for the registers by month"""
    for y in range(1979, 2025):
        save(
            f"https://s3.sa-east-1.amazonaws.com/ckan.saude.gov.br/SIM/csv/Mortalidade_Geral_{y}_csv.zip",
            RAW / f"sim/{y}.zip",
        )


def california():
    """SWITRS as archived by A. Gude, about 1.3 GB (6.4 GB unpacked)"""
    save(
        "https://zenodo.org/api/records/4284843/files/switrs.sqlite.gz/content",
        RAW / "switrs/switrs.sqlite.gz",
    )


def russia():
    """Project Karta DTP, from the records of the traffic police; one file a region"""
    page = get("https://dtp-stat.ru/opendata/").decode("utf8", "ignore")
    for path in sorted(set(re.findall(r'href="(/media/opendata/[^"]+geojson\.zip)"', page))):
        target = RAW / "world/ru" / path.split("/")[-1]
        if not (target.exists() and zipfile.is_zipfile(target)):
            save("https://dtp-stat.ru" + path, target)


def kazakhstan():
    """Public map of road crashes, Committee on Legal Statistics of the Prosecutor General's Office: crashes
    with a death"""
    target = RAW / "world/kz_fatal.parquet"
    if target.exists():
        return
    url = "https://gis.kgp.kz/arcgis/rest/services/KPSSU/DTP/FeatureServer/0/query?"
    fields = "objectid,rta_date,yr,area_code,fd1r05p1,fd1r08p1,fd1r07p2,fd1r07p3,fd1r13p1,fd1r13p2"
    rows, start = [], 0
    while True:
        query = dict(
            where="fd1r13p2>0",
            outFields=fields,
            returnGeometry="true",
            outSR=4326,
            orderByFields="objectid",
            resultOffset=start,
            resultRecordCount=2000,
            f="json",
        )
        page = json.loads(get(url + urllib.parse.urlencode(query)))
        features = page.get("features", [])
        rows += [
            f["attributes"]
            | {"lon": (f.get("geometry") or {}).get("x"), "lat": (f.get("geometry") or {}).get("y")}
            for f in features
        ]
        if not features or not page.get("exceededTransferLimit"):
            break
        start += len(features)
        time.sleep(1.5)
    target.parent.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(rows).to_parquet(target)
    print(f"world/kz_fatal.parquet {len(rows):,} crashes")


def kazakhstan_all():
    """The same source: all recorded crashes, for the effect by severity"""
    url = "https://gis.kgp.kz/arcgis/rest/services/KPSSU/DTP/FeatureServer/0/query?"
    fields = "objectid,rta_date,area_code,fd1r05p1,fd1r08p1,fd1r07p2,fd1r13p1,fd1r13p2"
    folder = RAW / "world/kz_all"
    folder.mkdir(parents=True, exist_ok=True)
    last = max([int(p.stem.split("_")[1]) for p in folder.glob("*.parquet")], default=-1)
    while True:
        query = dict(
            where=f"objectid>{last}",
            outFields=fields,
            returnGeometry="true",
            outSR=4326,
            orderByFields="objectid",
            resultRecordCount=2000,
            f="json",
        )
        features = json.loads(get(url + urllib.parse.urlencode(query))).get("features", [])
        if not features:
            break
        X = pd.DataFrame(
            [
                f["attributes"]
                | {"lon": (f.get("geometry") or {}).get("x"), "lat": (f.get("geometry") or {}).get("y")}
                for f in features
            ]
        )
        last = int(X.objectid.max())
        X.to_parquet(folder / f"part_{last}.parquet")
        time.sleep(1.2)


def uruguay():
    """People killed on the road, National Road Safety Agency (UNASEV)"""
    page = json.loads(
        get("https://catalogodatos.gub.uy/api/3/action/package_show?id=unasev-fallecidos_siniestros_transito")
    )
    for r in page["result"]["resources"]:
        if r["format"].upper() == "CSV":
            save(r["url"], RAW / f"world/uy/{re.search(r'20[0-9][0-9]', r['name']).group()}.csv")


def australia():
    """Australian Road Deaths Database, edition of September 2026, copy kept by the Internet Archive"""
    save(
        "https://web.archive.org/web/20261014053402id_/https://datahub.roadsafety.gov.au/sites/default/files/documents/"
        "bitre_fatalities_sep2026.xlsx",
        RAW / "world/au_fatalities_sep2026.xlsx",
    )


def great_britain():
    """Road crashes with a casualty reported to the police (STATS19), Department for Transport, about 2.5 GB"""
    for kind in ("collision", "casualty"):
        save(
            f"https://data.dft.gov.uk/road-accidents-safety-data/dft-road-casualty-statistics-{kind}-1979-latest-published-year.csv",
            RAW / f"world/gb/{kind}s_1979_latest.csv".replace("casualtys", "casualties"),
        )


def france():
    """Road crashes with a casualty (BAAC), Observatoire national interministériel de la sécurité routière, on
    data.gouv.fr; the addresses of the yearly files change"""
    page = json.loads(
        get(
            "https://www.data.gouv.fr/api/1/datasets/bases-de-donnees-annuelles-des-accidents-corporels-de-la-circulation-routiere-annees-de-2005-a-2025/"
        )
    )
    for r in page["resources"]:
        found = re.fullmatch(r"(car\w*|usagers)[-_](20[0-2]\d)\.csv", r["title"].strip().lower())
        if found:
            save(
                r["url"],
                RAW / f"world/fr/{'caract' if found[1].startswith('car') else 'usagers'}_{found[2]}.csv",
            )


def norway():
    """Road crashes with a casualty, national road database NVDB, object type 570, Norwegian Public Roads
    Administration (Statens vegvesen)"""
    folder, k = RAW / "world/norway", 0
    folder.mkdir(parents=True, exist_ok=True)
    url = "https://nvdbapiles.atlas.vegvesen.no/vegobjekter/api/v4/vegobjekter/570?antall=1000&inkluder=egenskaper&inkluderAntall=false"
    while url:
        target = folder / f"crashes_{k:04d}.json.gz"  # 800 crashes a page; a page leads to the next one
        page = (
            json.load(gzip.open(target))
            if target.exists()
            else json.loads(
                get(
                    urllib.request.Request(
                        url,
                        headers={
                            "User-Agent": "research-script",
                            "X-Client": "research-script",
                            "Accept": "application/json",
                        },
                    )
                )
            )
        )
        if not target.exists():
            with gzip.open(target, "wt", encoding="utf-8") as file:
                json.dump(page, file, ensure_ascii=False)
            time.sleep(0.3)
        info, k = page["metadata"], k + 1
        url = info["neste"]["href"] if info.get("neste") and info["returnert"] > 0 else None


def norway_traffic():
    """Vehicles an hour at up to 12 permanent stations a degree of latitude, every second week of 2019 and
    2023, trafikkdata.no, Statens vegvesen"""
    url, folder = "https://trafikkdata-api.atlas.vegvesen.no/", RAW / "world/norway"
    if (folder / "traffic.csv").exists():
        return
    folder.mkdir(parents=True, exist_ok=True)
    ask = lambda query: json.loads(
        get(
            urllib.request.Request(
                url,
                data=json.dumps({"query": query}).encode(),
                headers={"Content-Type": "application/json", "User-Agent": "research-script"},
            )
        )
    )["data"]
    points = ask(
        "{ trafficRegistrationPoints(searchQuery:{roadCategoryIds:[E,R],trafficType:VEHICLE,isOperational:true}) "
        "{ id location { coordinates { latLon { lat lon } } } dataTimeSpan { firstData } } }"
    )["trafficRegistrationPoints"]
    P = pd.DataFrame(
        [
            dict(
                station=p["id"],
                **p["location"]["coordinates"]["latLon"],
                first=p["dataTimeSpan"]["firstData"],
            )
            for p in points
        ]
    )
    P = P[P["first"].str[:10] <= "2018-12-31"].sort_values("station")
    P = P[P.groupby(P.lat.astype(int)).cumcount() < 12]
    P[["station", "lat", "lon"]].to_csv(folder / "stations.csv", index=False)
    rows = []
    for year in (2019, 2023):
        monday = pd.Timestamp(year, 1, 7) - pd.Timedelta(days=pd.Timestamp(year, 1, 7).weekday())
        while monday.year <= year and monday < pd.Timestamp(year, 12, 18):
            for a, b in ((0, 4), (4, 7)):  # at most 100 hours an answer
                first, last = (
                    (monday + pd.Timedelta(days=x)).strftime("%Y-%m-%dT00:00:00+01:00") for x in (a, b)
                )
                for g in range(0, len(P), 12):
                    part = P.station.iloc[g : g + 12].tolist()
                    answer = ask(
                        "{"
                        + " ".join(
                            f'a{i}: trafficData(trafficRegistrationPointId:"{p}") {{ volume {{ byHour(from:"{first}",to:"{last}") {{ edges {{ node {{ from total '
                            f"{{ volumeNumbers {{ volume }} coverage {{ percentage }} }} }} }} }} }} }}"
                            for i, p in enumerate(part)
                        )
                        + "}"
                    )
                    for i, p in enumerate(part):
                        for edge in (
                            ((answer.get(f"a{i}") or {}).get("volume") or {})
                            .get("byHour", {})
                            .get("edges", [])
                        ):
                            total = edge["node"]["total"]
                            rows.append(
                                (
                                    p,
                                    edge["node"]["from"],
                                    (total.get("volumeNumbers") or {}).get("volume"),
                                    (total.get("coverage") or {}).get("percentage"),
                                )
                            )
                    time.sleep(0.15)
            monday += pd.Timedelta(days=14)
    pd.DataFrame(rows, columns=["station", "from", "volume", "coverage"]).to_csv(
        folder / "traffic.csv", index=False
    )


def registers():
    """Road deaths by month: death certificates of the United States (1962 to 1973, copies of the National
    Bureau of Economic Research) and of Mexico (1990 to 1997), the monthly statistics of the International
    Transport Forum, the death register of Chile"""
    for y in [y for y in range(1962, 1974) if y != 1966]:
        save(f"https://data.nber.org/mortality/{y}/mort{y}.csv.zip", RAW / f"nchs/mort{y}.csv.zip")
    for years in ("1990_1994", "1995_1999"):
        name = f"defunciones_generales_base_datos_{years}_dbf.zip"
        save(
            f"https://www.inegi.org.mx/contenidos/programas/mortalidad/microdatos/defunciones/datos/{name}",
            RAW / f"inegi_dbf/{name}",
        )
    save(
        "https://sdmx.oecd.org/public/rest/data/OECD.ITF,DSD_ST@DF_STFAT,1.0/all?dimensionAtObservation=AllDimensions&format=csvfilewithlabels",
        RAW / "registers/itf_road_deaths_short_term.csv",
    )
    name = "DEFUNCIONES_FUENTE_DEIS_1990_2023_CIFRAS_OFICIALES.zip"
    save(f"https://repositoriodeis.minsal.cl/DatosAbiertos/VITALES/{name}", RAW / f"registers/{name}")


def traffic():
    """Hourly traffic at the permanent count stations of the United States (Federal Highway Administration,
    TMAS), March, October, November of 2016 to 2019"""
    tables = {2016: "qjsn-7dw8", 2017: "354n-8ysa", 2018: "4z2n-nkpd", 2019: "2hya-qc6x"}
    for year, table in tables.items():
        for season, months in (("spring", ("3",)), ("autumn", ("10", "11"))):
            target, rows = RAW / f"tmas/{year}_{season}.json", []
            if target.exists():
                continue
            # the server adds up one month for ten minutes or more; several requests at once make it fall
            # silent
            for month in months:
                query = {
                    "$select": "state_cd,month,day,hours,sum(veh_count) as v,count(*) as n",
                    "$where": f"month='{month}'",
                    "$group": "state_cd,month,day,hours",
                    "$limit": 50000,
                }
                rows += json.loads(
                    get(
                        f"https://data.transportation.gov/resource/{table}.json?"
                        + urllib.parse.urlencode(query),
                        timeout=1800,
                    )
                )
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(json.dumps(rows))


def people_on_foot():
    """Automatic counters: City of Zurich (weeks around the switches, by the city's query service), Canton of
    Basel-Stadt, City of Melbourne"""

    def sql(query):
        return json.loads(
            get(
                "https://data.stadt-zuerich.ch/api/3/action/datastore_search_sql?"
                + urllib.parse.urlencode({"sql": query})
            )
        )["result"]["records"]

    page = json.loads(
        get(
            "https://data.stadt-zuerich.ch/api/3/action/package_show?id=ted_taz_verkehrszaehlungen_werte_fussgaenger_velo"
        )
    )["result"]
    for r in page["resources"]:
        if r.get("datastore_active") and "2010" <= r["name"][:4] <= "2025":
            for month in (3, 10):
                last = pd.Timestamp(int(r["name"][:4]), month, 31)
                start = last - pd.Timedelta(days=(last.dayofweek + 1) % 7 + 22)
                for k in range(0, 45, 9):  # the service gives 32,000 rows at a time
                    a, b = (str((start + pd.Timedelta(days=k + j)).date()) for j in (0, 9))
                    target = RAW / f"foot/zurich/{a}.parquet"
                    if not target.exists():
                        target.parent.mkdir(parents=True, exist_ok=True)
                        pd.DataFrame(
                            sql(
                                f"""SELECT "FK_STANDORT","DATUM","FUSS_IN","FUSS_OUT","VELO_IN","VELO_OUT" FROM "{r["id"]}" WHERE "DATUM" >= '{a}' AND "DATUM" < '{b}' """
                            )
                        ).to_parquet(target)
                        time.sleep(1)
    save(
        "https://data.bs.ch/api/explore/v2.1/catalog/datasets/100013/exports/parquet",
        RAW / "foot/basel.parquet",
    )
    save(
        "https://data.melbourne.vic.gov.au/api/explore/v2.1/catalog/datasets/pedestrian-counting-system-monthly-counts-per-hour/attachments/"
        "pedestrian_counting_system_monthly_counts_per_hour_may_2009_to_14_dec_2022_csv_zip",
        RAW / "foot/melbourne_2009_2022.zip",
    )


def weather():
    """Monthly mean temperature by country, CRU CY 4.10, Climatic Research Unit, University of East Anglia"""
    base = "https://crudata.uea.ac.uk/cru/data/hrg/cru_ts_4.10/crucy.2606161920.v4.10/countries/tmp/"
    for country in (
        "Turkey",
        "United_Kingdom",
        "Russia",
        "Portugal",
        "Belarus",
        "Kyrgyzstan",
        "Georgia",
        "Armenia",
        "Lithuania",
        "Jordan",
        "Morocco",
        "Namibia",
        "Chile",
        "Mexico",
    ):
        name = f"crucy.v4.10.1901.2025.{country}.tmp.per"
        save(base + name, RAW / f"weather/cru/{name}")


def places():
    """Municipalities: Brazil (list with coordinates; census of 2022), Mexico (official map, one file a
    state); towns of the world (GeoNames, for the districts of Slovakia)"""
    save("https://download.geonames.org/export/dump/cities500.zip", RAW / "world/geonames/cities500.zip")
    save(
        "https://raw.githubusercontent.com/kelvins/municipios-brasileiros/main/csv/municipios.csv",
        RAW / "municipios.csv",
    )
    save(
        "https://servicodados.ibge.gov.br/api/v3/agregados/4714/periodos/2022/variaveis/93?localidades=N6[all]",
        RAW / "ibge_pop2022.json",
    )
    for state in range(1, 33):
        save(f"https://gaia.inegi.org.mx/wscatgeo/v2/geo/mgem/{state:02d}", RAW / f"mx_map/{state:02d}.json")


SOURCES = [
    places,
    united_states,
    mexico,
    mexico_cities,
    brazil,
    california,
    russia,
    kazakhstan,
    kazakhstan_all,
    uruguay,
    australia,
    great_britain,
    france,
    norway,
    norway_traffic,
    traffic,
    people_on_foot,
    weather,
    registers,
]

if __name__ == "__main__":
    wanted = sys.argv[1:]
    for source in SOURCES:
        if not wanted or source.__name__ in wanted:
            print("==", source.__name__, "-", source.__doc__.split("\n")[0])
            source()
