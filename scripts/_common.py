"""Shared helpers for the data build (reads .cache/*.csv downloaded from Context Flow)."""
import json, math, os, datetime as dt
import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CACHE = os.path.join(ROOT, ".cache")
OUT = os.path.join(ROOT, "public", "data")
PLANT = "HZL_DEMO_01"
ASOF = "2025-12-31"
REG = []      # registry of written tables, used for SCHEMA.md and manifest
CHECKS = []   # (name, ok, detail)

def clean(v):
    if v is None: return None
    try:
        if pd.isna(v): return None
    except (TypeError, ValueError):
        pass
    if hasattr(v, "item"): v = v.item()
    if isinstance(v, float):
        if math.isnan(v) or math.isinf(v): return None
        return round(v, 6)
    return v

def check(name, ok, detail=""):
    CHECKS.append({"name": name, "ok": bool(ok), "detail": detail})
    print(("PASS " if ok else "FAIL ") + name, detail)

def write_table(name, df, purpose, grain, sources, caveats="", extra=None):
    """Write public/data/<name>.json as {columns, rows} (compact), register it."""
    cols = list(df.columns)
    rows = [[clean(v) for v in r] for r in df.itertuples(index=False, name=None)]
    doc = {"file": name + ".json", "asOf": ASOF, "columns": cols, "rows": rows}
    if extra: doc.update(extra)
    path = os.path.join(OUT, name + ".json")
    with open(path, "w") as f:
        json.dump(doc, f, separators=(",", ":"), allow_nan=False)
    size = os.path.getsize(path)
    types = {}
    for i, c in enumerate(cols):
        vals = [r[i] for r in rows if r[i] is not None]
        t = "null" if not vals else ("number" if all(isinstance(x, (int, float)) and not isinstance(x, bool) for x in vals) else "string")
        types[c] = t
    REG.append({"file": name + ".json", "purpose": purpose, "grain": grain, "sources": sources,
                "caveats": caveats, "rows": len(rows), "bytes": size, "fields": types})
    return doc

def write_obj(name, obj, purpose, grain, sources, caveats="", rows=1):
    path = os.path.join(OUT, name + ".json")
    with open(path, "w") as f:
        json.dump(obj, f, separators=(",", ":"), allow_nan=False)
    REG.append({"file": name + ".json", "purpose": purpose, "grain": grain, "sources": sources,
                "caveats": caveats, "rows": rows, "bytes": os.path.getsize(path), "fields": {}})

def load_facts():
    f = pd.read_csv(os.path.join(CACHE, "facts.csv"))
    out = {}
    for k, g in f.groupby("ds"):
        out[k] = pd.DataFrame([json.loads(x) for x in g.payload])
    return out

def idle_class(d):
    """Rule bands: Active 0-90, SM 91-180, NM 181-365, Obsolete >365 (HZL to confirm*)."""
    if d is None or pd.isna(d): return "NO_MOVEMENT"
    d = int(d)
    return "ACTIVE" if d <= 90 else "SM" if d <= 180 else "NM" if d <= 365 else "OBSOLETE"

FLAG_MAP = {"ACTIVE": "ACTIVE", "SLOW_MOVING": "SM", "NON_MOVING": "NM", "OBSOLETE": "OBSOLETE"}

def fiscal_year(date_str):
    d = pd.Timestamp(date_str)
    y = d.year if d.month >= 4 else d.year - 1
    return "FY%d-%02d" % (y, (y + 1) % 100)

def fiscal_half(date_str):
    d = pd.Timestamp(date_str)
    return fiscal_year(date_str) + (" H1" if 4 <= d.month <= 9 else " H2")

def load_cons():
    c = pd.read_csv(os.path.join(CACHE, "cons.csv"))
    return c

def load_materials():
    m = pd.read_csv(os.path.join(CACHE, "materials.csv"))
    c = load_cons()
    last = c[c.issue_261_qty > 0].groupby("material_id").posting_date.max()
    m["last_issue_261_date"] = m.material_id.map(last)
    asof = pd.Timestamp(ASOF)
    m["idle_days"] = m.last_issue_261_date.map(lambda x: None if pd.isna(x) else (asof - pd.Timestamp(x)).days)
    m["rule_class"] = m.idle_days.map(idle_class)
    m["has_stock"] = m.storage_location_id.notna()
    m["warehouse"] = m.storage_location_id.fillna("NONE")
    mx = m.max_stock_qty
    m["overstock_rule"] = m.has_stock & (m.available_qty > 1.5 * mx)
    def st(r):
        if not r.has_stock: return "NO_STOCK"
        if r.overstock_rule: return "OVERSTOCK"
        if r.available_qty < r.safety_stock_qty:
            # No documented split rule between UNDERSTOCK and CRITICAL_SHORTAGE: keep the source split* (HZL to confirm)
            return r.flag_inventory_status if r.flag_inventory_status in ("UNDERSTOCK", "CRITICAL_SHORTAGE") else "UNDERSTOCK"
        return "NORMAL"
    m["status_rule"] = m.apply(st, axis=1)
    m["excess_qty"] = m.apply(lambda r: round(r.available_qty - r.max_stock_qty, 3) if r.overstock_rule else 0.0, axis=1)
    m["excess_value_inr"] = (m.excess_qty * m.unit_cost_inr).round(2)
    m["in_totals"] = m.has_stock
    return m
