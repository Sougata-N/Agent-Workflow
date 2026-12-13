"""T3 insights shared helpers. Reads published public/data/*.json (T1+T2 outputs).
Insights are computed by script from published data and the forecast; rules beat source flags.
Labels (scoring/) are used only for scoring areas 3/4/10 and are never published.
"""
import json, os, math, re, datetime as dt
import pandas as pd, numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "public", "data")
SCORING = os.path.join(ROOT, "scoring")
PLANT = "HZL_DEMO_01"
ASOF = "2025-12-31"
ASOF_TS = pd.Timestamp(ASOF)
HOLDING_RATE = 0.08            # 8%/yr holding cost (HZL to confirm*)
REG = []                       # registry rows for SCHEMA + manifest
CHECKS = []

def L(n):
    d = json.load(open(os.path.join(OUT, n + ".json")))
    if "columns" in d:
        return pd.DataFrame(d["rows"], columns=d["columns"])
    return d

def Lobj(n):
    return json.load(open(os.path.join(OUT, n + ".json")))

def labels():
    d = json.load(open(os.path.join(SCORING, "test_case_labels.json")))
    return pd.DataFrame(d["rows"], columns=d["columns"])

def clean(v):
    if v is None:
        return None
    try:
        if pd.isna(v):
            return None
    except (TypeError, ValueError):
        pass
    if hasattr(v, "item"):
        v = v.item()
    if isinstance(v, float):
        if math.isnan(v) or math.isinf(v):
            return None
        return round(v, 6)
    if isinstance(v, (np.integer,)):
        return int(v)
    return v

def check(name, ok, detail=""):
    CHECKS.append({"name": name, "ok": bool(ok), "detail": str(detail)})
    print(("PASS " if ok else "FAIL ") + name, detail)

def write_table(name, df, purpose, grain, sources, caveats="", extra=None):
    cols = list(df.columns)
    rows = [[clean(v) for v in r] for r in df.itertuples(index=False, name=None)]
    doc = {"file": name + ".json", "asOf": ASOF, "columns": cols, "rows": rows}
    if extra:
        doc.update(extra)
    path = os.path.join(OUT, name + ".json")
    with open(path, "w") as f:
        json.dump(doc, f, separators=(",", ":"), allow_nan=False)
    types = {}
    for i, c in enumerate(cols):
        vals = [r[i] for r in rows if r[i] is not None]
        t = "null" if not vals else ("number" if all(isinstance(x, (int, float)) and not isinstance(x, bool) for x in vals) else "string")
        types[c] = t
    REG.append({"file": name + ".json", "purpose": purpose, "grain": grain, "sources": sources,
                "caveats": caveats, "rows": len(rows), "bytes": os.path.getsize(path), "fields": types})
    return doc

def write_obj(name, obj, purpose, grain, sources, caveats="", rows=1):
    path = os.path.join(OUT, name + ".json")
    with open(path, "w") as f:
        json.dump(obj, f, separators=(",", ":"), allow_nan=False)
    REG.append({"file": name + ".json", "purpose": purpose, "grain": grain, "sources": sources,
                "caveats": caveats, "rows": rows, "bytes": os.path.getsize(path), "fields": {}})

def fiscal_year(date_str):
    d = pd.Timestamp(date_str)
    y = d.year if d.month >= 4 else d.year - 1
    return "FY%d-%02d" % (y, (y + 1) % 100)

def fiscal_quarter(date_str):
    d = pd.Timestamp(date_str)
    fm = (d.month - 4) % 12
    return fiscal_year(date_str) + " Q%d" % (fm // 3 + 1)

def idle_class(d):
    if d is None or (isinstance(d, float) and math.isnan(d)):
        return "NO_MOVEMENT"
    d = int(d)
    return "ACTIVE" if d <= 90 else "SM" if d <= 180 else "NM" if d <= 365 else "OBSOLETE"

def norm_text(s):
    """Normalise a description for duplicate detection: lowercase, strip punctuation, sort tokens."""
    if s is None:
        return ""
    t = re.sub(r"[^a-z0-9 ]", " ", str(s).lower())
    toks = sorted(t.split())
    return " ".join(toks)

def lev(a, b):
    """Levenshtein distance (small strings)."""
    if a == b:
        return 0
    if not a:
        return len(b)
    if not b:
        return len(a)
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        cur = [i]
        for j, cb in enumerate(b, 1):
            cur.append(min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (ca != cb)))
        prev = cur
    return prev[-1]

def sim_score(a, b):
    na, nb = norm_text(a), norm_text(b)
    if not na or not nb:
        return 0.0
    d = lev(na, nb)
    return round(1 - d / max(len(na), len(nb)), 4)
