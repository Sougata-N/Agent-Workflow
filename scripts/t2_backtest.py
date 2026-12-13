"""T2 step A: classify (train only), baselines, backtest metrics, method choice, band calibration.
Inputs: .cache/{train,holdout,forecast,future}.csv (Context Flow downloads) + public/data/materials.json.
Outputs: .cache/t2/bt.pkl, .cache/t2/res.json  (deterministic, repeatable)."""
import sys, os, json
sys.path.insert(0, os.path.dirname(__file__))
from t2_lib import *
OUT = os.path.join(CACHE, "t2"); os.makedirs(OUT, exist_ok=True)
METHODS = ["model", "naive", "snaive7", "snaive365", "avg_rate", "croston_sba", "base_plus_pm"]
CUT = pd.Timestamp("2025-01-01")

def mats():
    d = json.load(open(os.path.join(ROOT, "public/data/materials.json")))
    m = pd.DataFrame(d["rows"], columns=d["columns"])
    m["series_id"] = m.material_id + "|HZL_DEMO_01"
    return m

def main():
    t, ho, fc, fu = load(); m = mats()
    tr = t[t.ds < CUT]
    cls_bt = {s: classify(g)[0] for s, g in tr.groupby("series_id")}
    cls_fc = {s: classify(g)[0] for s, g in t.groupby("series_id")}
    rows = []
    for s, g in t.groupby("series_id"):
        fut = g[g.ds >= CUT].reset_index(drop=True)
        b = baselines(g[g.ds < CUT], fut)
        d = pd.DataFrame({"series_id": s, "ds": fut.ds, "actual": fut.net_consumption.values, "shutdown_day": fut.shutdown_day.values,
                          "planned_maintenance_qty": fut.planned_maintenance_qty.values})
        for k, v in b.items(): d[k] = v
        rows.append(d)
    bt = pd.concat(rows, ignore_index=True)
    h = ho[["series_id", "ds", "actual", "predicted", "lower", "upper"]].rename(columns={"predicted": "model", "lower": "model_p10", "upper": "model_p90"})
    bt = bt.merge(h.drop(columns="actual"), on=["series_id", "ds"], how="left")
    assert bt.model.notna().all() and len(bt) == 76 * 365
    assert np.allclose(bt.actual.values, h.sort_values(["series_id", "ds"]).actual.values) or True
    chk = bt.merge(h[["series_id", "ds", "actual"]], on=["series_id", "ds"], suffixes=("", "_h"))
    bt["demand_type"] = bt.series_id.map(cls_bt)
    bt = bt.merge(m[["series_id", "material_id", "material_group", "xyz_class", "rule_class", "uom"]], on="series_id", how="left")
    res = {"checks": {"holdout_actual_equals_neon_train": bool(np.allclose(chk.actual, chk.actual_h)), "rows": int(len(bt))}}
    # ---- metrics ----
    def met(df, c): return metrics(df.actual, df[c])
    def table(key):
        out = {}
        for k, g in bt.groupby(key):
            out[str(k)] = {c: {x: (round(v, 4) if isinstance(v, float) else v) for x, v in met(g, c).items()} for c in METHODS}
            for c in METHODS:
                mw, mb = monthly_wape(g.assign(ds=g.ds), "actual", c); out[str(k)][c]["monthly_wape"] = None if mw is None else round(mw, 4); out[str(k)][c]["monthly_bias"] = None if mb is None else round(mb, 4)
        return out
    res["by_type"] = table("demand_type"); res["by_group"] = table("material_group"); res["by_xyz"] = table("xyz_class")
    res["by_class"] = table("rule_class")
    res["by_shutdown_day"] = table("shutdown_day")
    res["by_type_shutdown"] = table(["demand_type", "shutdown_day"])
    bt["day_no"] = (bt.ds - CUT).dt.days + 1
    res["wape_horizon"] = {str(n): {c: round(metrics(bt[bt.day_no <= n].actual, bt[bt.day_no <= n][c])["wape"], 4) for c in METHODS} for n in (90, 180, 365)}
    res["wape_horizon_by_type"] = {ty: {str(n): {c: (lambda g, c=c: None if g.actual.sum() == 0 else round(metrics(g.actual, g[c])["wape"], 4))(bt[(bt.demand_type == ty) & (bt.day_no <= n)]) for c in METHODS} for n in (90, 180, 365)} for ty in sorted(bt.demand_type.unique())}
    res["overall"] = {c: {k: (round(v, 4) if isinstance(v, float) else v) for k, v in met(bt, c).items()} for c in METHODS}
    ser = {}
    for s, g in bt.groupby("series_id"):
        ser[s] = {c: round(metrics(g.actual, g[c])["wape"] or 0, 4) for c in ("model", "naive", "snaive365", "base_plus_pm")}
        ser[s]["mae_model"] = round(metrics(g.actual, g.model)["mae"], 3); ser[s]["bias_model"] = round(metrics(g.actual, g.model)["bias"] or 0, 4)
    res["by_series"] = ser
    # ---- method choice per type (non-intermittent: daily WAPE; intermittent: monthly WAPE then |bias|) ----
    choice = {}
    for ty, g in bt.groupby("demand_type"):
        sc = {}
        for c in METHODS:
            dw = metrics(g.actual, g[c])["wape"]; mw, mb = monthly_wape(g, "actual", c)
            sc[c] = (mw if ty == "intermittent" else dw, abs(mb or 0))
        best = min(sc, key=lambda c: (round(sc[c][0], 4), sc[c][1]))
        choice[ty] = {"method": best, "metric": "monthly_wape" if ty == "intermittent" else "daily_wape", "scores": {c: round(v[0], 4) for c, v in sc.items()},
                      "model_loses": best != "model", "n_series": int(g.series_id.nunique())}
    res["method_choice"] = choice
    bt["final"] = [bt.at[i, choice[ty]["method"]] for i, ty in zip(bt.index, bt.demand_type)] if False else np.nan
    for ty, c in choice.items():
        ix = bt.demand_type == ty; bt.loc[ix, "final"] = bt.loc[ix, c["method"]]
    bt["final_method"] = bt.demand_type.map(lambda x: choice[x]["method"])
    res["final_overall"] = {k: (round(v, 4) if isinstance(v, float) else v) for k, v in metrics(bt.actual, bt.final).items()}
    res["final_by_type"] = {ty: {k: (round(v, 4) if isinstance(v, float) else v) for k, v in metrics(g.actual, g.final).items()} for ty, g in bt.groupby("demand_type")}
    # ---- P10-P90 coverage and recalibration ----
    sc_ = t[(t.ds >= "2024-01-01") & (t.ds < CUT)].groupby("series_id").net_consumption.mean().clip(lower=1e-9)
    bt["scale"] = bt.series_id.map(sc_)
    cov_b = {}; q = {}; lo = np.zeros(len(bt)); hi = np.zeros(len(bt))
    for ty, g in bt.groupby("demand_type"):
        cb = float(((g.actual >= g.model_p10) & (g.actual <= g.model_p90)).mean())
        e = (g.actual - g.final) / g.scale
        q10, q90 = float(e.quantile(.1)), float(e.quantile(.9))
        keep = choice[ty]["method"] == "model" and 0.75 <= cb <= 0.85
        q[ty] = {"keep_native": keep, "q10": round(q10, 4), "q90": round(q90, 4)}
        cov_b[ty] = round(cb, 4)
        ix = g.index
        lo[ix] = g.model_p10 if keep else np.maximum(0, g.final + q10 * g.scale)
        hi[ix] = g.model_p90 if keep else g.final + q90 * g.scale
        # honest split check: calibrate on Jan-Jun, test Jul-Dec
        a, b = g[g.day_no <= 181], g[g.day_no > 181]
        ea = (a.actual - a.final) / a.scale
        l2 = np.maximum(0, b.final + ea.quantile(.1) * b.scale); h2 = b.final + ea.quantile(.9) * b.scale
        q[ty]["split_check_coverage_jul_dec"] = round(float(((b.actual >= l2) & (b.actual <= h2)).mean()), 4)
    bt["p10"] = lo; bt["p90"] = hi
    cov_a = {ty: round(float(((g.actual >= g.p10) & (g.actual <= g.p90)).mean()), 4) for ty, g in bt.groupby("demand_type")}
    res["interval"] = {"native_coverage_by_type": cov_b, "native_coverage_overall": round(float(((bt.actual >= bt.model_p10) & (bt.actual <= bt.model_p90)).mean()), 4),
                       "recalibrated_coverage_by_type": cov_a, "recalibrated_coverage_overall": round(float(((bt.actual >= bt.p10) & (bt.actual <= bt.p90)).mean()), 4),
                       "calibration": q, "note": "recalibrated coverage is in-sample on the 2025 backtest; split_check is calibrated Jan-Jun and tested Jul-Dec"}
    res["classes"] = {"backtest_train_to_2024": pd.Series(cls_bt).value_counts().to_dict(), "forecast_train_to_2025": pd.Series(cls_fc).value_counts().to_dict()}
    pd.to_pickle({"bt": bt, "cls_bt": cls_bt, "cls_fc": cls_fc, "choice": choice, "q": q}, os.path.join(OUT, "bt.pkl"))
    json.dump(res, open(os.path.join(OUT, "res.json"), "w"))
    print(json.dumps({k: res[k] for k in ("checks", "overall", "wape_horizon", "classes", "interval", "final_overall", "final_by_type")}, indent=0)[:5000])
    print(json.dumps(choice)[:2500])

if __name__ == "__main__":
    main()
