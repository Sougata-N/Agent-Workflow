"""QA S-3 (verifying T2): requirement arithmetic on every row, independent recomputation of inputs, INR, listed zero-demand items."""
import math
import numpy as np, pandas as pd
from t2_helpers import L, J, daily

HZ = ["2026-03-31", "2026-06-30", "2026-12-31"]
Z = 1.65


def R():
    return L("requirement_forecast")


def test_shape_every_material_every_horizon():
    r = R()
    assert len(r) == 97 * 3 and set(r.horizon_end) == set(HZ)
    assert r.groupby("material_id").horizon_end.nunique().eq(3).all()
    assert set(L("materials").material_id) == set(r.material_id)
    assert r.plant_id.eq("HZL_DEMO_01").all()


def test_gross_net_min0_on_every_row():
    r = R()
    assert np.allclose(r.gross_qty, r.forecast_adjusted_qty + r.project_qty, atol=0.02)
    exp = np.maximum(0, r.gross_qty + r.safety_stock_qty - r.stock_qty - r.open_po_due_qty)
    assert np.allclose(r.net_qty, exp, atol=0.05)
    assert (r.net_qty >= 0).all() and (r.gross_qty >= 0).all() and (r.safety_stock_qty >= 0).all()
    clipped = r[(r.gross_qty + r.safety_stock_qty - r.stock_qty - r.open_po_due_qty) < 0]
    assert len(clipped) > 0 and (clipped.net_qty == 0).all()       # the minimum-0 branch is actually exercised


def test_no_double_counting_of_maintenance():
    r = R()
    assert (r.planned_maintenance_in_forecast_qty <= r.forecast_adjusted_qty + 0.02).all()
    assert np.allclose(r.gross_qty, r.forecast_adjusted_qty + r.project_qty, atol=0.02)   # no third term
    assert "includes planned maintenance" in J("requirement_forecast")["formula"]


def test_cumulative_monotone_across_horizons():
    r = R().pivot(index="material_id", columns="horizon_end", values=["forecast_adjusted_qty", "gross_qty", "project_qty", "open_po_due_qty"])
    for k in ("forecast_adjusted_qty", "gross_qty", "project_qty", "open_po_due_qty"):
        assert (r[k][HZ[0]] <= r[k][HZ[1]] + 1e-6).all() and (r[k][HZ[1]] <= r[k][HZ[2]] + 1e-6).all(), k


def test_forecast_project_po_stock_inputs_independently_recomputed():
    r, F, pj, po, m = R(), L("forecast"), L("projects"), L("pipeline_open_pos"), L("materials").set_index("material_id")
    for hz in HZ:
        x = r[r.horizon_end == hz].set_index("material_id")
        fa = F[F.ds <= hz].groupby("material_id").adjusted.sum()
        assert np.allclose(x.forecast_adjusted_qty, fa.reindex(x.index), atol=0.3)
        p = pj[pj.required_date <= hz].groupby("material_id").required_qty.sum().reindex(x.index).fillna(0)
        assert np.allclose(x.project_qty, p, atol=0.02)
        o = po[po.promised_delivery_date <= hz].groupby("material_id").open_qty.sum().reindex(x.index).fillna(0)
        assert np.allclose(x.open_po_due_qty, o, atol=0.02)
        assert np.allclose(x.stock_qty, m.available_qty.reindex(x.index).fillna(0), atol=0.01)
        assert np.allclose(x.unit_cost_inr, m.unit_cost_inr.reindex(x.index).fillna(0), atol=0.01)


def test_inr_values_and_totals():
    r = R()
    tol = 0.01 * r.unit_cost_inr + 1.0     # quantities are published rounded to 0.01 unit, value is computed from the unrounded quantity
    assert ((r.gross_value_inr - r.gross_qty * r.unit_cost_inr).abs() <= tol).all()
    assert ((r.net_value_inr - r.net_qty * r.unit_cost_inr).abs() <= tol).all()
    tot = r[r.in_totals].groupby("horizon_end")[["gross_value_inr", "net_value_inr"]].sum() / 1e7
    exp = {"2026-03-31": (1148.1, 386.7), "2026-06-30": (2408.3, 1356.4), "2026-12-31": (5006.4, 3609.4)}   # INR Cr, as in docs/REPORT.md
    for h, (g, n) in exp.items():
        assert round(tot.at[h, "gross_value_inr"], 1) == g and round(tot.at[h, "net_value_inr"], 1) == n
    assert r[~r.in_totals].material_id.nunique() == 5 and (r[~r.in_totals].net_qty == 0).all() and (r[~r.in_totals].stock_qty == 0).all()


def test_safety_stock_follows_lead_time_mean_and_spread():
    r, lt, d = R(), L("lead_times"), daily()
    x = r[r.horizon_end == HZ[2]].set_index("material_id")
    d25 = d[d.ds >= "2025-01-01"].groupby("material_id").y.agg(["mean", "std"])   # pandas ddof=1, as in the build
    for mid in x.index[x.method.notna() & (x.method != "zero_plus_planned")][::3]:
        g = lt[lt.material_id == mid]
        if len(g):
            n = g.po_count.sum(); mean = (g.mean_days * g.po_count).sum() / n
            sd = math.sqrt((g.po_count * (g.std_days.fillna(0) ** 2 + (g.mean_days - mean) ** 2)).sum() / n)
            assert abs(x.at[mid, "lead_time_mean_days"] - mean) < 0.06 and abs(x.at[mid, "lead_time_std_days"] - sd) < 0.06, mid
        else:
            mean, sd = x.at[mid, "lead_time_mean_days"], 0.0
            assert "no PO history" in x.at[mid, "lead_time_source"]
        ss = Z * math.sqrt(mean * d25.at[mid, "std"] ** 2 + d25.at[mid, "mean"] ** 2 * sd ** 2)
        assert abs(x.at[mid, "safety_stock_qty"] - ss) <= max(0.05, 2e-3 * ss), mid


def test_listed_zero_demand_items_still_present_with_reason():
    r, F = R(), L("forecast")
    z = r[r.method == "zero_plus_planned"]
    assert z.material_id.nunique() == 21 and z.reason.str.len().gt(10).all()
    assert set(z.rule_class) <= {"OBSOLETE", "NM", "NO_MOVEMENT"} and z.safety_stock_qty.eq(0).all()
    zf = F[F.method == "zero_plus_planned"]
    assert np.allclose(zf.original, zf.planned_maintenance_qty) and zf.reason.notna().all()
    assert (r[r.method == "zero_plus_planned"].groupby("material_id").size() == 3).all()


def test_pr_timing_fields_consistent():
    x = R()[lambda d: d.horizon_end == HZ[2]]
    has = x.pr_date.notna()
    assert (has == x.first_shortage_date.notna()).all()
    lag = (pd.to_datetime(x.first_shortage_date[has]) - pd.to_datetime(x.pr_date[has])).dt.days
    assert (abs(lag - np.ceil(x.lead_time_mean_days[has] + x.lead_time_std_days[has])) <= 1).all()
    now = x[has & (pd.to_datetime(x.pr_date) <= pd.Timestamp("2025-12-31"))]
    assert now.pr_timing_note.str.startswith("Raise now").all()
