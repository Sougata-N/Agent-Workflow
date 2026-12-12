"""T2 step D: requirement_forecast, forecast_backtest, forecast_series; then SCHEMA.md + manifest.json update.
Run after t2_build.py (stage1.pkl). Repeatable."""
import sys, os, json, math
sys.path.insert(0, os.path.dirname(__file__))
from t2_lib import *
from t2_build import put, OUT, T2, GEN, EXP, R, PLANT, REG as _REG
from t2_forecast import Z, HORIZONS, THR

def L(n):
    d = json.load(open(os.path.join(OUT, n + ".json"))); return pd.DataFrame(d["rows"], columns=d["columns"])

def main():
    S = pd.read_pickle(os.path.join(T2, "stage1.pkl")); A, ser, mo, m, t, REG = S["A"], S["ser"], S["mo"], S["m"], S["t"], S["REG"]
    res = json.load(open(os.path.join(T2, "res.json"))); B = pd.read_pickle(os.path.join(T2, "bt.pkl")); choice = B["choice"]
    import t2_build; t2_build.REG[:] = REG; REG = t2_build.REG
    lt = L("lead_times"); po = L("pipeline_open_pos"); pj = L("projects")
    lt["w"] = lt.po_count
    def ltm(g):
        n = g.po_count.sum(); mean = (g.mean_days * g.po_count).sum() / n
        var = ((g.po_count * ((g.std_days.fillna(0)) ** 2 + (g.mean_days - mean) ** 2)).sum()) / n   # pooled spread across suppliers
        return pd.Series({"lt_mean": mean, "lt_std": math.sqrt(var), "lt_n": n})
    LT = lt.groupby("material_id").apply(ltm).reset_index()
    asof = pd.Timestamp("2025-12-31")
    A["d"] = pd.to_datetime(A.ds)
    # projects on due dates, kept separate
    pj["required_date"] = pd.to_datetime(pj.required_date)
    res_rows = []; tl_rows = []
    sd = t[t.ds >= "2025-01-01"].groupby("series_id").net_consumption.agg(["mean", "std"])
    nz0 = lambda v: 0.0 if v is None or v != v else float(v)
    for _, r in m.iterrows():
        mid, sid = r.material_id, r.series_id
        a = A[A.series_id == sid].sort_values("d")
        pjm = pj[pj.material_id == mid]; pom = po[po.material_id == mid].copy()
        pom["pd"] = pd.to_datetime(pom.promised_delivery_date)
        l = LT[LT.material_id == mid]
        lm = float(l.lt_mean.iloc[0]) if len(l) else nz0(r.planned_delivery_days); ls = float(l.lt_std.iloc[0]) if len(l) else 0.0
        lt_src = "PO-to-GR history (mean/spread across suppliers)" if len(l) else "master planned delivery days (no PO history); spread 0"
        moving = sid in set(ser.series_id)
        if moving:
            dmean, dstd = float(sd.loc[sid, "mean"]), float(sd.loc[sid, "std"])
            ss_calc = Z * math.sqrt(lm * dstd ** 2 + (dmean ** 2) * ls ** 2)
            ss_basis = "z=1.65* x sqrt(LT x sd_daily^2 + mean_daily^2 x sd_LT^2), daily stats from 2025"
        else:
            dmean = dstd = 0.0; ss_calc = 0.0; ss_basis = "no baseline demand (obsolete/NM/no movement): safety stock 0"
        nz = lambda v: 0.0 if v is None or v != v else float(v)
        stock = nz(r.available_qty); ss_cur = nz(r.safety_stock_qty)
        # timing: projected position = stock + open PO by date - cum adjusted forecast - cum projects
        cum = a.adjusted.cumsum().values; days = a.d.values
        pcum = np.array([pjm[pjm.required_date <= d].required_qty.sum() for d in a.d]) if len(pjm) else np.zeros(len(a))
        pocum = np.array([pom[pom.pd <= d].open_qty.sum() for d in a.d]) if len(pom) else np.zeros(len(a))
        pos = stock + pocum - cum - pcum
        below = np.flatnonzero(pos < ss_calc) if (moving or len(pjm)) else []
        short_date = pd.Timestamp(days[below[0]]) if len(below) else None
        pr_date = None; pr_note = "No shortage against safety stock in 2026"
        if short_date is not None:
            pr_date = short_date - pd.Timedelta(days=int(math.ceil(lm + ls)))
            if pr_date <= asof: pr_note = "Raise now: lead time (mean + 1 sd) already exceeds the time to the shortage date"
            else: pr_note = "PR due = shortage date - (lead time mean + 1 sd)"
        reason = (a.reason.dropna().iloc[0] if a.reason.notna().any() else "")
        for hz, lab in HORIZONS.items():
            e = pd.Timestamp(hz); ix = a.d <= e
            fo, fa = float(a.original[ix].sum()), float(a.adjusted[ix].sum())
            pq = float(pjm[pjm.required_date <= e].required_qty.sum()); gross = fa + pq
            opd = float(pom[pom.pd <= e].open_qty.sum())
            net = max(0.0, gross + ss_calc - stock - opd)
            cost = nz(r.unit_cost_inr)
            res_rows.append({"material_id": mid, "plant_id": PLANT, "series_id": sid, "material_type": r.material_type, "material_group": r.material_group, "uom": r.uom, "rule_class": r.rule_class,
                "demand_type": a.demand_type.iloc[0] if len(a) else None, "method": a.method.iloc[0] if len(a) else None, "horizon_end": hz, "horizon_label": lab,
                "forecast_original_qty": round(fo, 2), "forecast_adjusted_qty": round(fa, 2), "planned_maintenance_in_forecast_qty": round(float(a.planned_maintenance_qty[ix].sum()), 2),
                "project_qty": round(pq, 2), "gross_qty": round(gross, 2), "safety_stock_qty": round(ss_calc, 2), "safety_stock_current_qty": round(ss_cur, 2), "stock_qty": round(stock, 2),
                "open_po_due_qty": round(opd, 2), "net_qty": round(net, 2), "unit_cost_inr": cost, "gross_value_inr": round(gross * cost, 2), "net_value_inr": round(net * cost, 2),
                "lead_time_mean_days": R(lm, 1), "lead_time_std_days": R(ls, 1), "lead_time_source": lt_src, "safety_stock_basis": ss_basis,
                "first_shortage_date": short_date.strftime("%Y-%m-%d") if short_date is not None else None, "pr_date": pr_date.strftime("%Y-%m-%d") if pr_date is not None else None, "pr_timing_note": pr_note,
                "has_stock": bool(r.has_stock), "in_totals": bool(r.in_totals), "reason": reason or ("Zero baseline demand plus planned requirements" if not moving else "")})
    RQ = pd.DataFrame(res_rows)
    # reconciliation: gross = adjusted + project; net >= 0; maintenance not added
    assert np.allclose(RQ.gross_qty, RQ.forecast_adjusted_qty + RQ.project_qty, atol=0.02) and (RQ.net_qty >= 0).all()
    put("requirement_forecast", RQ, obj={"formula": "gross = adjusted forecast (includes planned maintenance) + project requirement on its due date; net = max(0, gross + safety stock - stock - open PO due by horizon end)",
                                       "stockAsOf": "2025-12-31", "horizons": list(HORIZONS)},
        purpose="Requirement per material and plant cumulative 2026-01-01 to 31 Mar / 30 Jun / 31 Dec 2026: gross, safety stock from lead-time mean/spread, stock, open PO due, net (min 0), INR, first shortage date and PR date",
        grain="material x plant x horizon (97 materials x 3 horizons)", sources="forecast.json (adjusted), projects.json, pipeline_open_pos.json, lead_times.json, materials.json (stock, current SS, unit cost) - Neon via Context Flow",
        caveats="Project requirements (12 lines, source data_origin SYNTHETIC) are on their due dates and not part of the forecast. Planned maintenance is inside the forecast only (no double count). Safety stock z=1.65* (95%) is assumed, HZL to confirm; current Neon SS shown beside it. Quantities are per uom; INR = qty x unit cost. in_totals=false rows (no stock row) are excluded from totals. Open POs are counted at promised date (overdue POs count as due now).")
    # backtest summary file
    bt_obj = {"BACKTEST": "model and baselines use data to 2024-12-31; scored on 2025", "experiment": EXP, "classes": res["classes"], "overall": res["overall"], "wape_horizon": res["wape_horizon"],
              "wape_horizon_by_type": res["wape_horizon_by_type"], "by_type": res["by_type"], "by_group": res["by_group"], "by_xyz": res["by_xyz"], "by_rule_class": res["by_class"],
              "by_shutdown_day": res["by_shutdown_day"], "by_type_shutdown": res["by_type_shutdown"], "method_choice": choice, "final_overall": res["final_overall"], "final_by_type": res["final_by_type"], "interval": res["interval"]}
    json.dump(bt_obj, open(os.path.join(OUT, "forecast_backtest.json"), "w"), separators=(",", ":"), allow_nan=False)
    REG.append({"file": "forecast_backtest.json", "rows": 1, "bytes": os.path.getsize(os.path.join(OUT, "forecast_backtest.json")), "fields": {},
                "purpose": "Backtest metrics (BACKTEST): daily MAE/WAPE/bias, WAPE at 90/180/365 days and monthly WAPE, by demand type, material group, XYZ, class and shutdown day vs naive, seasonal naive, average rate, Croston/SBA, base+planned maintenance; method chosen per demand type; P10-P90 coverage before/after recalibration",
                "grain": "one object (metrics by slice)", "sources": "forecast_holdout.json", "caveats": "Never read a single overall RMSE: use per-type results. Wape = sum|a-f|/sum a, bias = (sum f - sum a)/sum a, quantities only within the same uom (all spares EA/L/SET summed as quantity units - treat overall as indicative*)."})
    put("forecast_series", ser, purpose="Series master for the forecast: demand type (classified from training period only), method chosen for 2026, per-series 2025 backtest WAPE for model and baselines",
        grain="series_id (76 moving materials at HZL_DEMO_01)", sources="Neon via Context Flow (net 261-262 history); script classification",
        caveats="demand_type_backtest uses 2022-2024 only; demand_type_forecast uses 2022-2025 for the 2026 forecast. Spikes are kept. Moving items = a 261 issue on or after 2025-07-04 (last 180 days).")
    print("req", len(RQ), RQ.groupby("horizon_end")[["gross_value_inr", "net_value_inr"]].sum().round(0).to_dict())
    pd.to_pickle({"RQ": RQ, "REG": REG}, os.path.join(T2, "stage2.pkl"))

if __name__ == "__main__":
    main()
