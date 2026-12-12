"""T2 step C: build public/data forecast files. Run after t2_backtest.py. Repeatable (no randomness)."""
import sys, os, json
sys.path.insert(0, os.path.dirname(__file__))
from t2_lib import *
from t2_backtest import mats, CUT
from t2_forecast import correct_months, oct_dec_2025, summary, THR, Z, ASOF, HORIZONS
OUT = os.path.join(ROOT, "public", "data"); T2 = os.path.join(CACHE, "t2")
PLANT = "HZL_DEMO_01"; GEN = os.environ.get("T2_GEN", "2026-12-12T18:50:00Z")
EXP = {"experimentId": "6b1d8c65f624f0875def47cb", "assetId": "6b1d8c3218d083fc09824bdf", "forecastAssetId": "6b1d8d91f624f0875def47d7", "futureAssetId": "6b1d8c5718d083fc09824be0"}
R = lambda v, n=4: None if v is None or (isinstance(v, float) and (np.isnan(v) or np.isinf(v))) else round(float(v), n)
REG = []

def put(name, df=None, obj=None, purpose="", grain="", sources="", caveats=""):
    p = os.path.join(OUT, name + ".json")
    if df is not None:
        rows = [[None if (isinstance(v, float) and (np.isnan(v) or np.isinf(v))) or v is pd.NaT or v is None else (v.item() if hasattr(v, "item") else v) for v in r] for r in df.itertuples(index=False, name=None)]
        doc = {"file": name + ".json", "asOf": "2025-12-31", "columns": list(df.columns), "rows": rows}
        if obj: doc.update(obj)
        n = len(rows)
    else:
        doc = obj; n = 1
    json.dump(doc, open(p, "w"), separators=(",", ":"), allow_nan=False)
    REG.append({"file": name + ".json", "rows": n, "bytes": os.path.getsize(p), "purpose": purpose, "grain": grain, "sources": sources, "caveats": caveats,
                "fields": ({c: ("string" if df[c].dtype == object else "number") for c in df.columns} if df is not None else {})})

def main():
    t, ho, fc, fu = load(); m = mats(); B = pd.read_pickle(os.path.join(T2, "bt.pkl")); res = json.load(open(os.path.join(T2, "res.json")))
    bt, cls_bt, cls_fc, choice, qc = B["bt"], B["cls_bt"], B["cls_fc"], B["choice"], B["q"]
    uom = m.set_index("series_id").uom.to_dict(); mat_of = lambda s: s.split("|")[0]
    # ---------- series table ----------
    ser = []
    for s, g in t.groupby("series_id"):
        c = classify(g[g.ds < CUT]); c2 = classify(g)
        ser.append({"series_id": s, "material_id": mat_of(s), "plant_id": PLANT, "demand_type_backtest": c[0], "demand_type_forecast": c2[0], "zero_share_train": R(c2[1]), "top5pct_share": R(c2[2]), "cv_nonshutdown": R(c2[3]), "yoy_ratio": R(c2[4])})
    ser = pd.DataFrame(ser).merge(m[["series_id", "material_type", "material_group", "xyz_class", "rule_class", "uom", "unit_cost_inr", "criticality"]], on="series_id")
    ser["method_2026"] = ser.demand_type_forecast.map(lambda x: choice[x]["method"])
    ps = res["by_series"]
    for k in ("model", "naive", "snaive365", "base_plus_pm"): ser["wape_2025_" + k] = ser.series_id.map(lambda s: ps[s][k])
    ser["bias_2025_model"] = ser.series_id.map(lambda s: ps[s]["bias_model"])
    ser["mae_2025_model"] = ser.series_id.map(lambda s: ps[s]["mae_model"])
    # ---------- 2026 original forecast (per-type chosen method) ----------
    fct = fu.merge(fc[["series_id", "ds", "net_consumption_forecast"]], on=["series_id", "ds"], how="left")
    assert fct.net_consumption_forecast.notna().all() and len(fct) == 76 * 365
    parts = []
    for s, g in t.groupby("series_id"):
        f = fct[fct.series_id == s].reset_index(drop=True); b = baselines(g, f)
        meth = ser.set_index("series_id").method_2026[s]
        f["model_mean"] = f.net_consumption_forecast
        f["original"] = f.model_mean if meth == "model" else b[meth]
        f["method"] = meth; f["demand_type"] = ser.set_index("series_id").demand_type_forecast[s]
        parts.append(f)
    F = pd.concat(parts, ignore_index=True)
    F["original"] = F.original.clip(lower=0)
    scale = t[t.ds >= "2024-01-01"].groupby("series_id").net_consumption.mean().clip(lower=1e-9)
    F["scale"] = F.series_id.map(scale)
    F["p10"] = [max(0.0, o + qc[ty]["q10"] * sc) for o, ty, sc in zip(F.original, F.demand_type, F.scale)]
    F["p90"] = [o + qc[ty]["q90"] * sc for o, ty, sc in zip(F.original, F.demand_type, F.scale)]
    # ---------- Oct-Dec 2025 correction (prior data only) ----------
    mo, _ = oct_dec_2025()
    # ---------- 2026 corrections: Jan 2026 uses Dec-2025 original-vs-actual deviation; Feb-Dec have no actuals yet -> factor 1 ----------
    dec = bt[(bt.ds >= "2025-12-01")].groupby("series_id").agg(orig=("final", "sum"), actual=("actual", "sum"))
    dec["dev"] = dec.actual / dec.orig.replace(0, np.nan) - 1
    fac = {s: (r.actual / r.orig if (r.orig > 0 and abs(r.dev) > THR) else 1.0) for s, r in dec.iterrows()}
    F["m"] = F.ds.dt.to_period("M")
    F["factor"] = [fac.get(s, 1.0) if mm == pd.Period("2026-01") else 1.0 for s, mm in zip(F.series_id, F.m)]
    F["adjusted"] = F.original * F.factor
    F["adj_p10"] = F.p10 * F.factor; F["adj_p90"] = F.p90 * F.factor
    # ---------- zero-demand listed items (obsolete / NM / no movement) ----------
    pmq = fu.assign(material_id=fu.series_id.str.split("|").str[0])
    mr = json.load(open(os.path.join(OUT, "maintenance_requirements.json"))); mr = pd.DataFrame(mr["rows"], columns=mr["columns"])
    mr = mr[(mr.requirement_date >= "2026-01-01") & (mr.requirement_date <= "2026-12-31")]
    zr = m[~m.series_id.isin(ser.series_id)].copy()
    why = {"OBSOLETE": "Obsolete (idle > 365 days*): baseline demand 0; only planned maintenance requirements are forecast",
           "NM": "Non-moving (idle 181-365 days): baseline demand 0; only planned maintenance requirements are forecast",
           "NO_MOVEMENT": "No 261 movement in history: baseline demand 0; only planned maintenance requirements are forecast"}
    cal = pd.date_range("2026-01-01", "2026-12-31"); zl = []
    shut = fu.drop_duplicates("ds").set_index("ds").shutdown_day.reindex(cal.strftime("%Y-%m-%d")).fillna(0).values
    for _, r in zr.iterrows():
        q = mr[mr.material_id == r.material_id].groupby("requirement_date").required_qty.sum()
        qv = pd.Series(cal.strftime("%Y-%m-%d")).map(q).fillna(0).values
        zl.append(pd.DataFrame({"series_id": r.series_id, "ds": cal, "material_type": r.material_type, "shutdown_day": shut, "planned_maintenance_qty": qv,
                                "model_mean": 0.0, "original": qv, "method": "zero_plus_planned", "demand_type": r.rule_class.lower(), "p10": qv, "p90": qv, "factor": 1.0, "adjusted": qv, "adj_p10": qv, "adj_p90": qv, "reason": why.get(r.rule_class, "No baseline demand")}))
    Z0 = pd.concat(zl, ignore_index=True)
    F["reason"] = F.method.map({"model": "Context Flow model (AutoML fast, RMSE)", "croston_sba": "Baseline Croston/SBA beat the model on 2025 holdout for this demand type",
                                 "base_plus_pm": "Baseline base daily rate + planned_maintenance_qty beat the model (monthly WAPE) for intermittent items"}.get)
    A = pd.concat([F, Z0], ignore_index=True)
    A["uom"] = A.series_id.map(uom); A["material_id"] = A.series_id.map(mat_of)
    A["ds"] = A.ds.dt.strftime("%Y-%m-%d")
    cols = ["series_id", "material_id", "ds", "uom", "demand_type", "method", "shutdown_day", "planned_maintenance_qty", "model_mean", "original", "p10", "p90", "factor", "adjusted", "adj_p10", "adj_p90", "reason"]
    A["adjusted"] = A.adjusted.round(3); 
    for c in ("model_mean", "original", "p10", "p90", "adj_p10", "adj_p90", "factor"): A[c] = A[c].round(4 if c == "factor" else 3)
    A = A[cols].sort_values(["series_id", "ds"]).reset_index(drop=True)
    assert len(A) == (76 + len(zr)) * 365 and A.groupby("series_id").ds.nunique().eq(365).all()
    put("forecast", A, obj={"experiment": EXP, "horizon": "2026-01-01..2026-12-31", "covariates": "material_type, shutdown_day, planned_maintenance_qty, season_index (all four passed as known covariates for 2026)"},
        purpose="Daily 2026 net consumption forecast per material|plant: original (per-demand-type best method), P10-P90 (recalibrated from backtest errors), adjusted (monthly correction) and listed zero-demand items",
        grain="series_id x day (2026-01-01..2026-12-31), 76 moving series + zero-demand listed materials",
        sources="Neon via Context Flow: facts-train/future syncs (fact_material_movement parts, dim_shutdown_event, fact_maintenance_requirement, seasonality_monthly), AutoML experiment forecast asset; baselines computed by script",
        caveats="model_mean = Context Flow mean forecast (blank-free); original = chosen method per demand type; adjusted differs from original only where a correction factor is listed in forecast_adjustment. Planned maintenance quantity is inside the forecast (covariate / base+pm), so requirement_forecast does not add it again. Zero-demand rows: forecast = planned maintenance requirements only.")
    # ---------- holdout ----------
    H = bt.copy(); H["ds"] = H.ds.dt.strftime("%Y-%m-%d"); H["uom"] = H.series_id.map(uom)
    H = H[["series_id", "material_id", "ds", "uom", "demand_type", "shutdown_day", "planned_maintenance_qty", "actual", "model", "model_p10", "model_p90", "naive", "snaive7", "snaive365", "avg_rate", "croston_sba", "base_plus_pm", "final_method", "final", "p10", "p90"]].rename(columns={"model": "model_mean", "final": "final_forecast", "p10": "final_p10", "p90": "final_p90"})
    for c in H.columns[7:]:
        if H[c].dtype != object: H[c] = H[c].round(3)
    put("forecast_holdout", H, obj={"backtest": "BACKTEST - model and baselines trained on data to 2024-12-31, scored on 2025 actuals", "metrics_file": "forecast_backtest.json"},
        purpose="2025 backtest (BACKTEST, not a live forecast): actual vs Context Flow model vs naive, seasonal naive, average rate, Croston/SBA, base+planned maintenance; final = chosen method per demand type; P10-P90 native and recalibrated",
        grain="series_id x day (2025-01-01..2025-12-31), 76 moving series", sources="Neon via Context Flow (actuals: net 261-262 movements); Context Flow forecast-evaluation download (model); baselines by script",
        caveats="Actuals are Neon movements, not test_case_labels. Demand type is classified from 2022-2024 only. final_p10/final_p90 calibration is in-sample on 2025 (see forecast_backtest.json split check).")
    # ---------- adjustment ----------
    a1 = mo.assign(phase="BACKTEST Oct-Dec 2025 (prior data only)", month=mo.m.astype(str), original_qty=mo.orig, actual_qty=mo.actual, deviation_pct=mo.dev_month, prior_month_deviation_pct=mo.dev_prior, correction_factor=mo.factor, adjusted_qty=mo.adjusted, gain_qty=mo.gain)
    a1 = a1[["phase", "series_id", "month", "demand_type", "original_qty", "actual_qty", "deviation_pct", "prior_month_deviation_pct", "applied", "correction_factor", "adjusted_qty", "gain_qty"]]
    mon = F.groupby(["series_id", "m"]).agg(original_qty=("original", "sum"), adjusted_qty=("adjusted", "sum"), correction_factor=("factor", "first"), demand_type=("demand_type", "first")).reset_index()
    mon["month"] = mon.m.astype(str); mon["phase"] = "FORECAST 2026 (Jan from Dec-2025 actuals; Feb-Dec await actuals)"
    mon["actual_qty"] = np.nan; mon["deviation_pct"] = np.nan; mon["gain_qty"] = np.nan
    mon["prior_month_deviation_pct"] = [dec.dev.get(s) if mm == pd.Period("2026-01") else np.nan for s, mm in zip(mon.series_id, mon.m)]
    mon["applied"] = mon.correction_factor != 1.0
    a2 = mon[a1.columns]
    AD = pd.concat([a1, a2], ignore_index=True); AD["uom"] = AD.series_id.map(uom); AD["material_id"] = AD.series_id.map(mat_of)
    for c in ("original_qty", "actual_qty", "adjusted_qty", "gain_qty"): AD[c] = AD[c].round(2)
    for c in ("deviation_pct", "prior_month_deviation_pct", "correction_factor"): AD[c] = AD[c].round(4)
    AD["applied"] = AD.applied.astype(bool)
    sm = summary(mo)
    put("forecast_adjustment", AD, obj={"rule": "Month m is corrected when the PRIOR month's |actual/original - 1| > 20% (assumed*): original(m) x actual(m-1)/original(m-1). Only prior data is used.", "backtest_summary": sm,
                                          "corrections_2026": [{"series_id": r.series_id, "month": r.month, "factor": r.correction_factor, "prior_month_deviation_pct": r.prior_month_deviation_pct} for r in a2[a2.applied].itertuples()]},
        purpose="Monthly correction ledger: Oct-Dec 2025 backtest (original, actual, deviation, adjusted, gain) and the 2026 corrections applied to the adjusted series",
        grain="series_id x month", sources="forecast_holdout (actuals from Neon), forecast", caveats="Gain = |original-actual| - |adjusted-actual| in quantity (uom per row). 2026: only January can be corrected (December 2025 actuals are the latest); later months are corrected as actuals arrive, using the same script.")
    json.dump({"A": None}, open(os.path.join(T2, "ok"), "w"))
    pd.to_pickle({"A": A, "ser": ser, "mo": mo, "REG": REG, "m": m, "t": t, "AD": AD, "fac": fac, "dec": dec}, os.path.join(T2, "stage1.pkl"))
    print("stage1 ok", len(A), len(H), len(AD), "corrections 2026:", int(a2.applied.sum()))

if __name__ == "__main__":
    main()
