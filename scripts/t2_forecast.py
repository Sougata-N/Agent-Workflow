"""T2 step B: Oct-Dec 2025 correction (prior data only), 2026 original+adjusted forecast, requirement forecast.
Needs .cache/t2/bt.pkl (from t2_backtest.py) and Context Flow downloads in .cache. Deterministic: same inputs -> same outputs."""
import sys, os, json
sys.path.insert(0, os.path.dirname(__file__))
from t2_lib import *
from t2_backtest import mats, CUT
OUT = os.path.join(CACHE, "t2")
THR = 0.20          # monthly deviation threshold (assumed*: |actual/forecast - 1| > 20%)
Z = 1.65            # one-sided 95% service level for safety stock (assumed*)
ASOF = pd.Timestamp("2025-12-31")
HORIZONS = {"2026-03-31": "to 31 Mar 2026", "2026-06-30": "to 30 Jun 2026", "2026-12-31": "to 31 Dec 2026"}

def correct_months(df, orig, actual, key="series_id", months=None):
    """df: daily rows with ds. For each series and month m in months: dev(m-1) = actual/orig-1 from PRIOR month totals;
    if |dev|>THR the month m daily orig is scaled by actual(m-1)/orig(m-1). Returns (daily adjusted, monthly table)."""
    d = df.copy(); d["m"] = d.ds.dt.to_period("M")
    mo = d.groupby([key, "m"]).agg(orig=(orig, "sum"), actual=(actual, lambda x: x.sum(min_count=1))).reset_index()
    mo = mo.sort_values([key, "m"]); mo["factor"] = 1.0; mo["dev_prior"] = np.nan; mo["applied"] = False
    out = []
    for s, g in mo.groupby(key):
        g = g.reset_index(drop=True)
        for i in range(1, len(g)):
            p = g.loc[i - 1]
            if p.orig > 0 and p.actual == p.actual:
                dev = p.actual / p.orig - 1; g.loc[i, "dev_prior"] = dev
                if abs(dev) > THR and g.loc[i, "m"] in months:
                    g.loc[i, "factor"] = p.actual / p.orig; g.loc[i, "applied"] = True
        out.append(g)
    mo = pd.concat(out); d = d.merge(mo[[key, "m", "factor"]], on=[key, "m"], how="left")
    d["adjusted"] = d[orig] * d.factor
    return d.drop(columns=["m"]), mo

def oct_dec_2025():
    bt = pd.read_pickle(os.path.join(OUT, "bt.pkl"))["bt"]
    d = bt[(bt.ds >= "2025-09-01")][["series_id", "ds", "actual", "final", "demand_type", "final_method", "material_group"]].copy()
    per = pd.PeriodIndex(["2025-10", "2025-11", "2025-12"], freq="M")
    dd, mo = correct_months(d, "final", "actual", months=set(per))
    mo = mo[mo.m.isin(per)].copy()
    adj = dd.groupby(["series_id", dd.ds.dt.to_period("M")]).adjusted.sum().rename("adjusted").reset_index().rename(columns={"ds": "m"})
    mo = mo.merge(adj, on=["series_id", "m"])
    mo["abs_err_orig"] = (mo.orig - mo.actual).abs(); mo["abs_err_adj"] = (mo.adjusted - mo.actual).abs()
    mo["gain"] = mo.abs_err_orig - mo.abs_err_adj
    mo["dev_month"] = np.where(mo.orig > 0, mo.actual / mo.orig.replace(0, np.nan) - 1, np.nan)
    mo = mo.merge(d.drop_duplicates("series_id")[["series_id", "demand_type", "final_method"]], on="series_id")
    return mo, dd

def summary(mo):
    s = {}
    for k, g in [("all", mo)] + list(mo.groupby("demand_type")):
        s[k] = {"series_months": int(len(g)), "corrections_applied": int(g.applied.sum()), "actual": float(g.actual.sum()),
                "wape_original": float(g.abs_err_orig.sum() / g.actual.sum()), "wape_adjusted": float(g.abs_err_adj.sum() / g.actual.sum()),
                "gain_qty": float(g.gain.sum()), "gain_on_corrected_only": float(g[g.applied].gain.sum()),
                "corrected_improved": int((g.applied & (g.gain > 0)).sum()), "corrected_worse": int((g.applied & (g.gain < 0)).sum())}
    by_m = {}
    for m, g in mo.groupby(mo.m.astype(str)):
        by_m[m] = {"actual": float(g.actual.sum()), "original": float(g.orig.sum()), "adjusted": float(g.adjusted.sum()), "corrections": int(g.applied.sum()),
                   "wape_original": float(g.abs_err_orig.sum() / g.actual.sum()), "wape_adjusted": float(g.abs_err_adj.sum() / g.actual.sum())}
    return {"overall_and_by_type": s, "by_month": by_m}

if __name__ == "__main__":
    mo, dd = oct_dec_2025()
    print(json.dumps(summary(mo), indent=0)[:3500])
