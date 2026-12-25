"""Traffic-police tables 'number of crashes, killed, injured' by region, cumulative from January.
Reads the archived PDF and XLS files, writes police_region_cumulative.csv and checks every sum."""

import glob
import os
import re
import subprocess

import pandas as pd
import xlrd

# working folder with the downloaded originals
SOURCES = os.environ.get("CLOCK_LAWS_SOURCES", "data/raw/sources")

B = SOURCES + "/deaths_russia/"
G = B + "raw/gibdd/"
# (canonical name, regular expression on the squeezed lower-case name)
REG = [
    ("Moscow Oblast", "^московская"),
    ("Moscow City", "москва"),
    ("Leningrad Oblast", "^ленинградская"),
    ("St Petersburg", "^г.*петербург$"),
    ("Belgorod", "белгород"),
    ("Bryansk", "брянск"),
    ("Vladimir", "владимирск"),
    ("Voronezh", "воронеж"),
    ("Ivanovo", "ивановск"),
    ("Kaluga", "калужск"),
    ("Kostroma", "костромск"),
    ("Kursk", "^курская"),
    ("Lipetsk", "липецк"),
    ("Oryol", "орловск"),
    ("Ryazan", "рязанск"),
    ("Smolensk", "смоленск"),
    ("Tambov", "тамбовск"),
    ("Tver", "тверская"),
    ("Tula", "тульск"),
    ("Yaroslavl", "ярославск"),
    ("Karelia", "карелия"),
    ("Komi", "коми$"),
    ("Arkhangelsk", "архангельск"),
    ("Vologda", "вологодск"),
    ("Kaliningrad", "калининград"),
    ("Murmansk", "мурманск"),
    ("Novgorod", "^новгородск"),
    ("Pskov", "псковск"),
    ("Nenets", "^ненецк"),
    ("Adygea", "адыгея"),
    ("Kalmykia", "калмыкия"),
    ("Krasnodar", "краснодар"),
    ("Astrakhan", "астраханск"),
    ("Volgograd", "волгоградск"),
    ("Rostov", "ростовск"),
    ("Dagestan", "дагестан"),
    ("Ingushetia", "ингуш"),
    ("Kabardino-Balkaria", "^кабард|^кабар\\.|балкарская"),
    ("Karachay-Cherkessia", "^карач"),
    ("North Ossetia", "осетия"),
    ("Chechnya", "чеченск"),
    ("Stavropol", "ставропольск"),
    ("Bashkortostan", "башкорт"),
    ("Mari El", "марий"),
    ("Mordovia", "мордовия"),
    ("Tatarstan", "татарстан"),
    ("Udmurtia", "удмурт"),
    ("Chuvashia", "чуваш"),
    ("Perm", "пермск"),
    ("Kirov", "кировск"),
    ("Nizhny Novgorod", "нижегородск"),
    ("Orenburg", "оренбургск"),
    ("Penza", "пензенск"),
    ("Samara", "самарск"),
    ("Saratov", "саратовск"),
    ("Ulyanovsk", "ульяновск"),
    ("Kurgan", "курганск"),
    ("Sverdlovsk", "свердловск"),
    ("Tyumen", "тюменск"),
    ("Chelyabinsk", "челябинск"),
    ("Khanty-Mansi", "ханты"),
    ("Yamalo-Nenets", "ямало"),
    ("Altai Republic", "^республика алтай"),
    ("Buryatia", "^респ.*бурятия"),
    ("Tuva", "тыва"),
    ("Khakassia", "хакасия"),
    ("Altai Krai", "алтайский"),
    ("Zabaykalsky", "забайкал"),
    ("Chita Oblast", "читинск"),
    ("Krasnoyarsk", "красноярск"),
    ("Irkutsk", "иркутск"),
    ("Kemerovo", "кемеровск"),
    ("Novosibirsk", "новосибирск"),
    ("Omsk", "^омская"),
    ("Tomsk", "^томская"),
    ("Sakha", "саха(?!лин)"),
    ("Primorsky", "приморск"),
    ("Kamchatka", "камчат"),
    ("Khabarovsk", "хабаровск"),
    ("Amur", "амурск"),
    ("Magadan", "магаданск"),
    ("Sakhalin", "сахалинск"),
    ("Jewish AO", "еврейск"),
    ("Chukotka", "чукот"),
    ("Aginsky (later Zabaykalsky)", "агинск"),
    ("Ust-Orda (later Irkutsk)", "усть-орд"),
    ("Komi-Permyak", "коми-перм"),
    ("Koryak", "коряк"),
    ("Evenk", "эвенк"),
    ("Taimyr", "таймыр"),
    ("Crimea", "крым"),
    ("Sevastopol", "севастополь"),
]
LAT = str.maketrans("AOCEPXHKMTBaocepxy", "АОСЕРХНКМТВаосерху")


def canon(n):
    s = " ".join(str(n).translate(LAT).replace("*", "").lower().split())
    if not s:
        return None
    if "федерация" in s and "росс" in s:
        return "RUSSIA"
    if re.search(r"округ$|фо$|федеральный|округу$", s) and not re.search("авт", s):
        return "DISTRICT " + s
    if re.search("ленин.*петербург|петербург.*ленин", s):
        return "SPB+LEN"
    for c, p in REG:
        if re.search(p, s):
            return c
    return None


def num(x):
    if isinstance(x, (int, float)):
        return float(x)
    s = str(x).strip().replace("\xa0", "").replace(" ", "").replace(",", ".")
    if s.startswith("стаб"):
        return 0.0
    if s in ("", "-", "–", "."):
        return None
    try:
        return float(s)
    except ValueError:
        return s


P = r"(-?\d+(?:[.,]\d+)?|стаб\.?|-|в\s*\S+\s*р\S*)"


def from_pdf(f):
    t = subprocess.run(["pdftotext", "-layout", f, "-"], capture_output=True, text=True).stdout
    rows = []
    bad = []
    for l in t.split("\n"):
        s = " ".join(l.split())
        m = re.match(
            r"^(.*?[^\d\s,.-].*?)\s+(\d+)\s+"
            + P
            + r"\s+(\d+)\s+"
            + P
            + r"\s+(\d+)\s+"
            + P
            + r"(?:\s+(\d+(?:[.,]\d+)?))?$",
            s,
        )
        if m:
            rows.append((m[1], m[2], m[3], m[4], m[5], m[6], m[7]))
        elif s.startswith("Чукотский") and re.search(r"\d", s):
            # rows with blanks: crashes, %, killed, %, injured (blank %, blank injured); checked by the
            # national sum
            k = s.split("округ")[1].split()
            q = [x for x in k]
            rows.append(("Чукотский авт.округ", None, None, "CHECK " + " ".join(q), None, None, None))
        elif re.search(r"\d", s) and canon(re.sub(r"[\d,.\s-]+$", "", s)):
            bad.append(s)
    if not any(r[0].startswith("Чукот") for r in rows) and "Чукотск" in t:
        rows.append(("Чукотский авт.округ", None, None, "CHECK blank", None, None, None))
    return t[:600], rows, bad


def from_xls(f):
    ws = xlrd.open_workbook(f).sheet_by_index(0)
    rows = []
    head = ""
    bad = []
    kcol = None
    for i in range(ws.nrows):
        v = ws.row_values(i)
        if i < 8:
            head += " ".join(str(c) for c in v) + "\n"
            for j, c in enumerate(v):
                if isinstance(c, str) and c.strip().lower().startswith("погибло") and kcol is None:
                    kcol = j
            continue_ = canon(v[0]) is None
            if continue_:
                continue
        c = canon(v[0])
        if c is None:
            if any(isinstance(x, float) for x in v) and str(v[0]).strip():
                bad.append(str(v[:6]))
            continue
        rows.append(
            (v[0], v[1], v[2], v[kcol], v[kcol + 1], v[kcol + 2], v[kcol + 3] if len(v) > kcol + 3 else None)
        )
    return head, rows, bad


def main():
    out = []
    for f in sorted(glob.glob(G + "s_*")):
        b = os.path.basename(f)
        m = re.search(r"s_(\d{14})_(?:files_otchet_)?1_(\d{4})(?:-(\d+))?\.(pdf|xls)$", b) or re.search(
            r"s_(\d{14})_files_tab(14)_(\d\d)_73\.(xls)$", b
        )
        if not m:
            continue
        ts, y, mo, ext = m[1], int(m[2]), int(m[3] or 12), m[4]
        if y == 14:
            y = 2014
        head, rows, bad = (from_pdf if ext == "pdf" else from_xls)(f)
        h = " ".join(head.split())
        mm = re.search(r"за\s[^)]{3,40}", h)
        d = {}
        for r in rows:
            c = canon(r[0])
            if c is None:
                bad.append(str(r))
                continue
            if c in d:
                bad.append("DOUBLE " + c + str(r))
                continue
            d[c] = r
        nat = num(d["RUSSIA"][3])
        reg = {
            c: num(r[3])
            for c, r in d.items()
            if c != "RUSSIA" and not c.startswith("DISTRICT") and c != "SPB+LEN"
        }
        s = sum(v for v in reg.values() if isinstance(v, float))
        chk = d.get("Chukotka", [0] * 4)[3]
        print(
            f"{b[:60]:60s} {y}-{mo:02d} [{mm[0] if mm else ''}] nat {nat:.0f} sum {s:.0f} diff {s - nat:+.0f} n={len(reg)}",
            "UNREAD:" if bad else "",
            bad[:6],
            chk if isinstance(chk, str) and "CHECK" in chk else "",
        )
        for c, r in d.items():
            if c.startswith("DISTRICT"):
                continue
            out.append(
                dict(
                    region=c,
                    year=y,
                    to_month=mo,
                    crashes=num(r[1]),
                    crashes_pct=num(r[2]),
                    killed=num(r[3]),
                    killed_pct=num(r[4]),
                    injured=num(r[5]),
                    file=b,
                    ts=ts,
                )
            )
    pd.DataFrame(out).to_csv(B + "work/police_region_cumulative.csv", index=False)


if __name__ == "__main__":
    main()
