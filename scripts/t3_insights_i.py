"""T3 addendum: the two T2 QA findings, quantified from the published data.

Finding A - intermittent 2026 planned-maintenance coverage. The 2025 holdout's
planned_maintenance_qty comes from COMPLETED maintenance orders (known only after
the fact), so the base+planned-maintenance fallback scores very well on 2025. For
2026 only PLANNED rows exist, so the same method forecasts far less demand than the
2025 run rate for the same items. This module measures the gap per series, puts a
review flag and a run-rate demand floor beside it, and leaves the published forecast
untouched (the floor is advisory, not a silent re-forecast).

Finding B - the per-type method was chosen on the same 2025 holdout it is scored on.
This module re-runs the choice out of sample: pick the method on Jan-Jun 2025, score
it on Jul-Dec 2025, and report that score next to the in-sample one.
"""
import pandas as pd, numpy as np
from t3_lib import L, Lobj, write_obj, check, ASOF

H1, H2 = ("2025-01-01", "2025-06-30"), ("2025-07-01", "2025-12-31")
METHODS = ["model_mean", "naive", "snaive7", "snaive365", "avg_rate", "croston_sba", "base_plus_pm"]
PUB = {"model_mean": "model"}


def _wape(a, f):
    a, f = np.asarray(a, float), np.asarray(f, float)
    s = np.abs(a).sum()
    return float(np.abs(a - f).sum() / s) if s else None


def _mwape(g, col):
    m = g.assign(_m=g.ds.str[:7]).groupby(["series_id", "_m"])[["actual", col]].sum()
    s = m.actual.sum()
    return float((m.actual - m[col]).abs().sum() / s) if s else None


def finding_a(m):
    """Per intermittent series: 2025 actual vs 2026 forecast, and the maintenance input behind it."""
    F, H, mr = L("forecast"), L("forecast_holdout"), L("maintenance_requirements")
    cost = m.set_index("material_id").unit_cost_inr.to_dict()
    desc = m.set_index("material_id").material_description.to_dict()
    ids = sorted(F[F.demand_type == "intermittent"].series_id.unique())
    a25 = H[H.series_id.isin(ids)].groupby("series_id").actual.sum()
    f26 = F[F.series_id.isin(ids)].groupby("series_id").adjusted.sum()
    pm25 = H[H.series_id.isin(ids)].groupby("series_id").planned_maintenance_qty.sum()
    pm26 = F[F.series_id.isin(ids)].groupby("series_id").planned_maintenance_qty.sum()
    rows, short_inr = [], 0.0
    for s in ids:
        mid = s.split("|")[0]
        a, f = float(a25.get(s, 0.0)), float(f26.get(s, 0.0))
        p25, p26 = float(pm25.get(s, 0.0)), float(pm26.get(s, 0.0))
        cov = round(f / a, 4) if a > 0 else None
        floor = round(a, 2)                                   # 2025 run rate as an advisory floor
        gap = round(max(0.0, floor - f), 2)
        gap_inr = round(gap * float(cost.get(mid, 0.0)), 2)
        flagged = bool(a > 1000 and cov is not None and cov < 0.5)
        if flagged:
            short_inr += gap_inr
        rows.append({
            "series_id": s, "material_id": mid, "material_description": desc.get(mid),
            "actual_2025_qty": round(a, 2), "forecast_2026_qty": round(f, 2),
            "coverage_2026_vs_2025": cov,
            "planned_maintenance_2025_qty": round(p25, 2), "planned_maintenance_2026_qty": round(p26, 2),
            "maintenance_share_of_2025_demand": round(p25 / a, 4) if a > 0 else None,
            "advisory_demand_floor_qty": floor, "floor_gap_qty": gap, "floor_gap_value_inr": gap_inr,
            "review_flag": "Review - 2026 maintenance plan incomplete" if flagged else "OK",
            "reason": ("2025 planned_maintenance_qty comes from COMPLETED orders (%.0f units, %.0f%% of 2025 demand); "
                       "only PLANNED rows exist for 2026 (%.0f units), so the base+planned-maintenance fallback "
                       "forecasts %.0f against %.0f actual in 2025" % (p25, 100 * p25 / a if a else 0, p26, f, a))
            if flagged else "2026 forecast is within half the 2025 run rate; no floor applied",
        })
    y25 = mr[mr.requirement_date.str[:4] == "2025"]
    y26 = mr[mr.requirement_date.str[:4] == "2026"]
    n_flag = sum(1 for r in rows if r["review_flag"] != "OK")
    return {
        "finding": "A - intermittent 2026 planned-maintenance coverage",
        "severity": "Medium-high",
        "statement": ("The intermittent fallback (base rate + planned maintenance) is calibrated on 2025, where "
                      "planned_maintenance_qty comes from COMPLETED maintenance orders and is therefore known only "
                      "after the fact. For 2026 only PLANNED maintenance rows exist, so the same method forecasts "
                      "much less demand for the same items. Backtest accuracy for this demand type does not transfer "
                      "to 2026."),
        "maintenance_input": {
            "2025_rows": int(len(y25)), "2025_statuses": sorted(set(y25.status)),
            "2025_qty": round(float(y25.required_qty.sum()), 2),
            "2026_rows": int(len(y26)), "2026_statuses": sorted(set(y26.status)),
            "2026_qty": round(float(y26.required_qty.sum()), 2)},
        "series": rows,
        "summary": {"intermittent_series": len(rows), "flagged_series": n_flag,
                    "unforecast_vs_2025_run_rate_inr": round(short_inr, 2),
                    "unforecast_vs_2025_run_rate_cr": round(short_inr / 1e7, 2)},
        "treatment": ("The published 2026 forecast is left as built - the floor is advisory, not a silent re-forecast. "
                      "Flagged materials carry a MAINTENANCE_PLAN_INCOMPLETE alert (basis Prediction) so the planner "
                      "either loads the 2026 maintenance plan or accepts the floor before these items drive a PR."),
        "ask_of_hzl": "Load the 2026 planned maintenance plan for the flagged materials, or confirm the 2025 run rate as the floor*",
    }


def finding_b():
    """Re-choose the per-type method out of sample: pick on H1 2025, score on H2 2025."""
    H = L("forecast_holdout")
    pub = Lobj("forecast_backtest")["method_choice"]
    out = {}
    for ty, g in H.groupby("demand_type"):
        tr = g[(g.ds >= H1[0]) & (g.ds <= H1[1])]
        te = g[(g.ds >= H2[0]) & (g.ds <= H2[1])]
        monthly = ty == "intermittent"
        sc_tr = {c: (_mwape(tr, c) if monthly else _wape(tr.actual, tr[c])) for c in METHODS}
        sc_te = {c: (_mwape(te, c) if monthly else _wape(te.actual, te[c])) for c in METHODS}
        pick_oos = min((c for c in METHODS if sc_tr[c] is not None), key=lambda c: sc_tr[c])
        pick_in = pub[ty]["method"]
        pick_in_col = next(k for k, v in list(PUB.items()) + [(c, c) for c in METHODS] if v == pick_in or k == pick_in)
        out[ty] = {
            "published_choice_in_sample": pick_in,
            "published_in_sample_score": pub[ty]["scores"][pick_in],
            "metric": "monthly_wape" if monthly else "daily_wape",
            "out_of_sample_choice": PUB.get(pick_oos, pick_oos),
            "chosen_on": "2025-01-01..2025-06-30", "scored_on": "2025-07-01..2025-12-31",
            "out_of_sample_score_of_published_choice": None if sc_te[pick_in_col] is None else round(sc_te[pick_in_col], 4),
            "out_of_sample_score_of_oos_choice": None if sc_te[pick_oos] is None else round(sc_te[pick_oos], 4),
            "same_choice": PUB.get(pick_oos, pick_oos) == pick_in,
            "all_scores_out_of_sample": {PUB.get(c, c): (None if sc_te[c] is None else round(sc_te[c], 4)) for c in METHODS},
        }
    agree = sum(1 for v in out.values() if v["same_choice"])
    return {
        "finding": "B - the per-type method is scored on the data it was chosen on",
        "severity": "Low",
        "statement": ("The published per-type method and its WAPE are both taken from the full 2025 holdout, so that "
                      "score is in-sample. Re-choosing on Jan-Jun 2025 and scoring on Jul-Dec 2025 gives the honest "
                      "out-of-sample figure below."),
        "by_demand_type": out,
        "summary": {"demand_types": len(out), "same_choice_out_of_sample": agree,
                    "note": "Where the choice changes, the in-sample score overstates what the method will do on unseen months."},
    }


def area_qa(m):
    a, b = finding_a(m), finding_b()
    obj = {"file": "insight_forecast_caveats.json", "asOf": ASOF,
           "label": "QA findings carried forward from the T2 forecast verification; measured on published data, not a re-forecast.",
           "findings": [a, b]}
    write_obj("insight_forecast_caveats", obj,
              "T2 QA findings carried into T3: intermittent 2026 planned-maintenance coverage (per-series gap, advisory "
              "demand floor and review flag) and the per-type method choice re-scored out of sample (chosen on Jan-Jun "
              "2025, scored on Jul-Dec 2025).",
              "one object: two findings, one row per intermittent series and one block per demand type",
              "forecast.json, forecast_holdout.json, forecast_backtest.json, maintenance_requirements.json, materials.json (Neon via Context Flow)",
              "The advisory floor is not applied to the published forecast*. Out-of-sample scores use a half-year split of the same 2025 holdout, which is the only labelled period available.")
    check("area_qa finding A flagged series", a["summary"]["flagged_series"] >= 0,
          "%d of %d intermittent series flagged, %.2f Cr vs 2025 run rate" % (
              a["summary"]["flagged_series"], a["summary"]["intermittent_series"], a["summary"]["unforecast_vs_2025_run_rate_cr"]))
    check("area_qa finding B out-of-sample choice", b["summary"]["demand_types"] > 0,
          "%d of %d demand types keep the published method out of sample" % (
              b["summary"]["same_choice_out_of_sample"], b["summary"]["demand_types"]))
    return a, b
