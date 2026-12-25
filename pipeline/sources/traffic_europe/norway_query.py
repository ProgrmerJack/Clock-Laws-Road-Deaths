"""Norway: one request for the hourly volume of a counting point (trafikkdata.no)."""

import datetime as dt
import json
import time
import urllib.request
from zoneinfo import ZoneInfo

Z = ZoneInfo("Europe/Oslo")
U = dt.timezone.utc


def windows(a, b):
    s = dt.datetime.combine(a, dt.time(), Z).astimezone(U)
    e = dt.datetime.combine(b + dt.timedelta(1), dt.time(), Z).astimezone(U)
    while s < e:
        n = min(s + dt.timedelta(hours=100), e)
        yield s.astimezone(Z).isoformat(), n.astimezone(Z).isoformat()
        s = n


def q(p, y):
    w = [*windows(dt.date(y, 2, 15), dt.date(y, 4, 30)), *windows(dt.date(y, 10, 1), dt.date(y, 12, 20))]
    a = " ".join(
        f'w{i}:byHour(from:"{f}",to:"{t}"){{edges{{node{{from total{{volumeNumbers{{volume}} coverage{{percentage}}}}}}}}}}'
        for i, (f, t) in enumerate(w)
    )
    return f'{{trafficData(trafficRegistrationPointId:"{p}"){{volume{{{a}}}}}}}'


if __name__ == "__main__":
    for p, y in (("52742V2282262", 2019), ("52742V2282262", 2015), ("52742V2282262", 2008)):
        t = time.time()
        r = urllib.request.Request(
            "https://trafikkdata-api.atlas.vegvesen.no/",
            json.dumps({"query": q(p, y)}).encode(),
            {"Content-Type": "application/json", "User-Agent": "research-script"},
        )
        b = urllib.request.urlopen(r, timeout=80).read(6_000_000)
        d = json.loads(b)
        print(p, y, len(b), round(time.time() - t, 2), d.get("errors"))
        v = d["data"]["trafficData"]["volume"]
        n = [e["node"] for k in v for e in v[k]["edges"]]
        print(len(n), sum(x["total"]["volumeNumbers"] is not None for x in n), n[0])
        time.sleep(1.2)
