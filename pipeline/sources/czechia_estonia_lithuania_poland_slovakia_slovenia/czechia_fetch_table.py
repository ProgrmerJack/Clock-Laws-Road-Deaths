"""Page through the public table of nehody.cdv.cz (Czech police data, CDV) one request at a time.
Sets: k = p13a>0; s = p13b>0; kf / sf = same and a pedestrian record (p29 in 1..5)."""

import calendar
import json
import os
import re
import subprocess
import sys
import time

# working folder with the downloaded originals
SOURCES = os.environ.get("CLOCK_LAWS_SOURCES", "data/raw/sources")

O = SOURCES + "/czechia_estonia_lithuania_poland_slovakia_slovenia/raw/cz/cdv/"
os.makedirs(O, exist_ok=True)


def get(d0, d1, page, cond, foot):
    f = [("span", "year"), ("dateFrom", d0), ("dateTo", d1), ("types[]", "nehody")]
    b = "conditions[comparision][0]"
    f += [
        (b + "[name][val]", cond),
        (b + "[name][text]", cond),
        (b + "[comp][val]", "more"),
        (b + "[comp][text]", "více než"),
        (b + "[spinner][val]", "0"),
    ]
    if foot:
        for i in range(5):
            s = f"conditions[select][{i}]"
            f += [
                (s + "[name][val]", "p29"),
                (s + "[name][text]", "p29"),
                (s + "[coder][val]", str(i + 1)),
                (s + "[coder][text]", str(i + 1)),
            ]
    f += [
        ("area[code]", ""),
        ("area[name]", ""),
        ("orderBy", "p1"),
        ("orderByDirection", "ASC"),
        ("page", str(page)),
    ]
    c = [
        "curl",
        "-sS",
        "-A",
        "research-script",
        "--max-time",
        "100",
        "--max-filesize",
        "20000000",
        "https://nehody.cdv.cz/handlers/loadTable.php",
    ]
    for k, v in f:
        c += ["--data-urlencode", f"{k}={v}"]
    for a in range(4):
        r = subprocess.run(c, capture_output=True, text=True).stdout
        time.sleep(1.2)
        try:
            j = json.loads(r)
            if j.get("uspech") == 1:
                return j
        except Exception:
            pass
        print("retry", d0, cond, foot, page, r[:150], flush=True)
        time.sleep(20)
    raise SystemExit("stopped")


def rows(h):
    out = []
    for r in re.findall(r"<tr.*?</tr>", h, re.S):
        c = [re.sub(r"<[^>]*>", "", x).strip() for x in re.findall(r"<td.*?</td>", r, re.S)]
        if c:
            out.append(c)
    return out


def period(tag, d0, d1, cond, foot):
    fn = f"{O}{tag}_{d0}.json"
    if os.path.exists(fn):
        return
    j = get(d0, d1, 1, cond, foot)
    n = int(j["count"])
    R = rows(j["htmlTable"])
    p = 1
    while len(R) < n:
        p += 1
        q = rows(get(d0, d1, p, cond, foot)["htmlTable"])
        if not q:
            break
        R += q
    json.dump({"count": n, "rows": R}, open(fn, "w"), ensure_ascii=False)
    print(tag, d0, d1, n, len(R), p, flush=True)


if __name__ == "__main__":
    tag = sys.argv[1]
    cond = {"k": "p13a", "s": "p13b"}[tag[0]]
    foot = tag.endswith("f")
    step = 3 if tag[0] == "k" else 1
    for y in range(int(sys.argv[2]), int(sys.argv[3]) + 1):
        for m in range(1, 13, step):
            e = m + step - 1
            period(tag, f"{y}-{m:02d}-01", f"{y}-{e:02d}-{calendar.monthrange(y, e)[1]}", cond, foot)
