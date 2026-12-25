"""Unpack Rosstat's monthly reports and keep the text of the two tables (accidents on transport; deaths by
cause)."""

import glob
import os
import re
import shutil
import subprocess

# working folder with the downloaded originals
SOURCES = os.environ.get("CLOCK_LAWS_SOURCES", "data/raw/sources")

base = SOURCES + "/deaths_russia/raw/ros/"
arch = {
    2005: "social.zip",
    2006: "social(1).zip",
    2007: "social(2).zip",
    2008: "social(4).zip",
    2009: "social.rar",
    2010: "social (1).rar",
    2011: "social(3).rar",
    2012: "social(4).rar",
    2013: "social(5).rar",
    2014: "social(6).rar",
    2015: "social(7).rar",
    2016: "social(8).rar",
    2017: "social(9).rar",
    2019: "social19.rar",
}


def X(a, d):
    r = subprocess.run(["unrar", "x", "-o+", "-inul", a, d + "/"], capture_output=True)
    if r.returncode != 0:
        subprocess.run(["7z", "x", "-y", "-o" + d, a], capture_output=True)


out = base + "soctxt/"
os.makedirs(out, exist_ok=True)
for y, a in arch.items():
    if not os.path.exists(base + a):
        print("no", a)
        continue
    w = base + "work/"
    shutil.rmtree(w, ignore_errors=True)
    os.makedirs(w)
    X(base + a, w)
    for inner in sorted(glob.glob(w + "*")):
        if not re.search(r"\.(zip|rar)$", inner, re.I):
            continue
        n = os.path.basename(inner).lower()[:-4]
        o = f"{out}{y}_{n}.txt"
        if os.path.exists(o):
            continue
        d = w + "x_" + n
        os.makedirs(d)
        X(inner, d)
        for _k in (1, 2):
            for z in [
                p for p in glob.glob(d + "/**/*", recursive=True) if re.search(r"\.(zip|rar)$", p, re.I)
            ]:
                zd = z[:-4] + "_u"
                if not os.path.exists(zd):
                    os.makedirs(zd)
                    X(z, zd)
        docs = [p for p in glob.glob(d + "/**/*", recursive=True) if re.search(r"\.docx?$", p, re.I)]
        pdfs = [p for p in glob.glob(d + "/**/*", recursive=True) if re.search(r"\.pdf$", p, re.I)]
        t = d + "/txt"
        os.makedirs(t, exist_ok=True)
        if docs:
            subprocess.run(
                [
                    "timeout",
                    "150",
                    "soffice",
                    "-env:UserInstallation=file://" + base + "lo",
                    "--headless",
                    "--convert-to",
                    "txt:Text",
                    "--outdir",
                    t,
                ]
                + docs,
                capture_output=True,
            )
        for p in pdfs:
            subprocess.run(
                ["pdftotext", "-layout", p, t + "/" + os.path.basename(p) + ".txt"], capture_output=True
            )
        with open(o, "w") as f:
            for p in sorted(glob.glob(t + "/*.txt")):
                f.write(
                    f"\n##### FILE {os.path.basename(p)}\n"
                    + open(p, encoding="utf8", errors="replace").read()
                )
        print(y, n, len(docs), len(pdfs), os.path.getsize(o), flush=True)
    shutil.rmtree(w)
# 2016 and 2017 are plain PDF files osn-MM-YYYY.pdf inside social(8).rar and social(9).rar
for a in ("social(8).rar", "social(9).rar"):
    w = base + "work/"
    shutil.rmtree(w, ignore_errors=True)
    os.makedirs(w)
    X(base + a, w)
    for p in glob.glob(w + "osn-*.pdf"):
        m = re.search(r"osn-(\d\d)-(\d{4})", p)
        o = f"{out}{m[2]}_doc{m[1]}.txt"
        if not os.path.exists(o):
            subprocess.run(["pdftotext", "-layout", p, o])
    shutil.rmtree(w)
