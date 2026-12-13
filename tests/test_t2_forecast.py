"""T2 checks on published forecast files (no Neon access needed)."""
import json, os
import pandas as pd, numpy as np

D = os.path.join(os.path.dirname(__file__), "..", "public", "data")
def L(n):
    d = json.load(open(os.path.join(D, n + ".json"))); return pd.DataFrame(d["rows"], columns=d["columns"])

def test_forecast_shape():
    f = L("forecast")
    assert f.series_id.nunique() == 97 and f.groupby("series_id").ds.nunique().eq(365).all()
    assert f.ds.min() == "2026-01-01" and f.ds.max() == "2026-12-31"
    assert (f.original >= 0).all() and (f.p10 <= f.p90).all()
    assert np.allclose(f.adjusted, f.original * f.factor, atol=0.01)
    z = f[f.method == "zero_plus_planned"]
    assert z.series_id.nunique() == 21 and z.reason.notna().all() and np.allclose(z.original, z.planned_maintenance_qty)

def test_holdout_and_coverage():
    h = L("forecast_holdout")
    assert len(h) == 76 * 365 and h.ds.min() == "2025-01-01"
    for ty, g in h.groupby("demand_type"):
        cov = ((g.actual >= g.final_p10) & (g.actual <= g.final_p90)).mean()
        assert 0.75 <= cov <= 0.85, (ty, cov)

def test_requirement_rules():
    r = L("requirement_forecast")
    assert set(r.horizon_end) == {"2026-03-31", "2026-06-30", "2026-12-31"} and r.material_id.nunique() == 97
    assert np.allclose(r.gross_qty, r.forecast_adjusted_qty + r.project_qty, atol=0.02)
    assert np.allclose(r.net_qty, np.maximum(0, r.gross_qty + r.safety_stock_qty - r.stock_qty.fillna(0) - r.open_po_due_qty), atol=0.05)
    assert (r.net_qty >= 0).all()

def test_adjustment_uses_prior_month_only():
    a = L("forecast_adjustment"); b = a[a.phase.str.startswith("BACKTEST")]
    assert len(b) == 228
    app = b[b.applied]
    assert (app.prior_month_deviation_pct.abs() > 0.20).all()
    assert (b[~b.applied].correction_factor == 1).all()

def test_manifest_and_no_labels():
    m = json.load(open(os.path.join(D, "manifest.json")))
    assert m["version"] in (6, 7) and all(c["ok"] for c in m["checks"])
    names = {f["file"]: f["rows"] for f in m["files"]}
    for n in ("forecast", "forecast_holdout", "forecast_adjustment", "requirement_forecast"):
        assert names[n + ".json"] == len(L(n))
    for f in os.listdir(D):
        if f.endswith(".json"): assert "test_case_label" not in open(os.path.join(D, f)).read()
