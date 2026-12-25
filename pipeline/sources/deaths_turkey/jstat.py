"""Reads a file in the JSON-stat format of the Turkish statistical institute into a table."""

import itertools
import json

import pandas as pd


def load(f):
    d = json.load(open(f))
    d = d.get("data", d) if "id" not in d else d
    if isinstance(d, str):
        d = json.loads(d)
    ids, _size = d["id"], d["size"]
    cats = []
    for i in ids:
        c = d["dimension"][i]["category"]
        ix = c.get("index")
        k = sorted(ix, key=ix.get) if isinstance(ix, dict) else (ix or list(c["label"]))
        cats.append([(x, c["label"].get(x, x)) for x in k])
    v = d["value"]
    rows = []
    for n, co in enumerate(itertools.product(*cats)):
        x = v.get(str(n)) if isinstance(v, dict) else v[n]
        if x is not None:
            rows.append([c[1] for c in co] + [x])
    return pd.DataFrame(rows, columns=ids + ["value"]), d
