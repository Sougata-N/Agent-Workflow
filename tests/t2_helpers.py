"""Shared loaders for the independent T2 verification tests (read public/data only; never import the build pipeline's outputs)."""
import json, os, functools
import numpy as np, pandas as pd

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
D = os.path.join(ROOT, "public", "data")
PLANT = "HZL_DEMO_01"
CUT = "2025-01-01"


@functools.lru_cache(maxsize=None)
def L(name):
    d = json.load(open(os.path.join(D, name + ".json")))
    return pd.DataFrame(d["rows"], columns=d["columns"])


@functools.lru_cache(maxsize=None)
def J(name):
    return json.load(open(os.path.join(D, name + ".json")))


@functools.lru_cache(maxsize=None)
def daily():
    """Independent daily net consumption per series 2022-01-01..2025-12-31 from consumption_daily.json, shutdown flag from shutdowns.json."""
    c = L("consumption_daily").copy()
    c["series_id"] = c.material_id + "|" + PLANT
    c = c.rename(columns={"posting_date": "ds", "net_qty": "y"})
    sd = L("shutdowns")
    days = set()
    for r in sd.itertuples():
        days.update(d.strftime("%Y-%m-%d") for d in pd.date_range(r.planned_start_date, r.planned_end_date))
    c["shutdown_day"] = c.ds.isin(days).astype(int)
    pm = L("maintenance_requirements").groupby(["material_id", "requirement_date"]).required_qty.sum().rename("pm").reset_index()
    c = c.merge(pm, left_on=["material_id", "ds"], right_on=["material_id", "requirement_date"], how="left")
    c["pm"] = c.pm.fillna(0.0)
    return c[["series_id", "material_id", "ds", "y", "shutdown_day", "pm"]].sort_values(["series_id", "ds"]).reset_index(drop=True)


def wape(a, f):
    a, f = np.asarray(a, float), np.asarray(f, float)
    return float(np.abs(a - f).sum() / a.sum())


def bias(a, f):
    a, f = np.asarray(a, float), np.asarray(f, float)
    return float((f.sum() - a.sum()) / a.sum())


def mae(a, f):
    return float(np.abs(np.asarray(a, float) - np.asarray(f, float)).mean())
