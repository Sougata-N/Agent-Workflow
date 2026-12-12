"""T2 forecast library: classification, baselines, metrics. Inputs come from .cache (Context Flow downloads)."""
import numpy as np, pandas as pd, os
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CACHE = os.path.join(ROOT, ".cache")
H = 365

def load():
    t = pd.read_csv(f"{CACHE}/train.csv", parse_dates=["ds"])
    ho = pd.read_csv(f"{CACHE}/holdout.csv", parse_dates=["timestamp"]).rename(columns={"item_id": "series_id", "timestamp": "ds"})
    fc = pd.read_csv(f"{CACHE}/forecast.csv", parse_dates=["ds"])
    fu = pd.read_csv(f"{CACHE}/future.csv", parse_dates=["ds"])
    return t, ho, fc, fu

def classify(g):
    """g: one series' training rows (ds, net_consumption, shutdown_day). Training period only."""
    y = g.net_consumption.values.astype(float)
    n = len(y)
    zero = float((y == 0).mean())
    tot = y.sum()
    k = max(1, int(0.05 * n))
    top = np.sort(y)[::-1][:k].sum() / tot if tot > 0 else 0.0
    if tot == 0:
        return "no movement", zero, top, np.nan, np.nan
    ns = g[g.shutdown_day == 0].net_consumption.values.astype(float)
    cv = float(ns.std() / ns.mean()) if ns.mean() > 0 else np.nan
    last, prev = y[-365:].mean(), y[-730:-365].mean() if n >= 730 else np.nan
    ratio = last / prev if prev and prev > 0 else np.nan
    recent = y[-90:].mean() / y.mean() if y.mean() > 0 else np.nan
    if zero >= 0.5 or top >= 0.5:
        return "intermittent", zero, top, cv, ratio
    if recent < 0.5 or (ratio == ratio and ratio < 0.85):
        return "declining", zero, top, cv, ratio
    if cv >= 0.35:
        return "variable", zero, top, cv, ratio
    return "steady", zero, top, cv, ratio

def croston_sba(y, alpha=0.1):
    y = np.asarray(y, float)
    nz = np.flatnonzero(y > 0)
    if len(nz) == 0: return 0.0
    z, p, q = y[nz[0]], float(nz[0] + 1), 1
    for i in range(nz[0] + 1, len(y)):
        if y[i] > 0:
            z = alpha * y[i] + (1 - alpha) * z
            p = alpha * q + (1 - alpha) * p
            q = 1
        else:
            q += 1
    return float((1 - alpha / 2) * z / p)

def baselines(train, fut):
    """train: rows of one series up to origin; fut: future rows (ds, shutdown_day, planned_maintenance_qty). Returns dict name->array(len(fut))."""
    y = train.net_consumption.values.astype(float)
    m = len(fut)
    nofut = fut.planned_maintenance_qty.values.astype(float)
    last365 = train.tail(365)
    reg = last365[(last365.planned_maintenance_qty == 0)]
    base = reg[reg.shutdown_day == 0].net_consumption.mean()
    sbase = reg[reg.shutdown_day == 1].net_consumption.mean()
    base = 0.0 if base != base else base
    sbase = base if sbase != sbase else sbase
    sd = fut.shutdown_day.values
    out = {}
    out["naive"] = np.full(m, y[-1])
    out["snaive7"] = np.resize(y[-7:], m)
    s365 = y[-365:]
    out["snaive365"] = np.resize(s365, m) if len(s365) else np.zeros(m)
    out["avg_rate"] = np.full(m, y[-365:].mean())
    out["croston_sba"] = np.full(m, croston_sba(y))
    out["base_plus_pm"] = np.where(sd == 1, sbase, base) + nofut
    return out

def metrics(a, f):
    a, f = np.asarray(a, float), np.asarray(f, float)
    sa = a.sum()
    return dict(n=int(len(a)), mae=float(np.abs(a - f).mean()), wape=float(np.abs(a - f).sum() / sa) if sa > 0 else None,
                bias=float((f - a).sum() / sa) if sa > 0 else None, actual=float(sa), forecast=float(f.sum()))

def monthly_wape(df, acol, fcol):
    g = df.assign(m=df.ds.dt.to_period("M")).groupby(["series_id", "m"])[[acol, fcol]].sum()
    sa = g[acol].sum()
    return float((g[acol] - g[fcol]).abs().sum() / sa) if sa > 0 else None, float((g[fcol].sum() - sa) / sa) if sa > 0 else None
