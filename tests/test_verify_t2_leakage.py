"""QA S-3 (verifying T2): no leakage across the train (<= 2024-12-31) / holdout (2025) split. Baselines and classes are rebuilt from consumption_daily.json cut at 2024-12-31."""
import os, sys
import numpy as np, pandas as pd, pytest
from t2_helpers import L, J, daily, ROOT, wape
sys.path.insert(0, os.path.join(ROOT, "scripts"))
from t2_lib import classify, croston_sba  # pure functions, no Neon/cache access

TRAIN_END = "2024-12-31"


def series():
    return L("forecast_series").set_index("series_id")


def train(s):
    d = daily(); return d[(d.series_id == s) & (d.ds <= TRAIN_END)].reset_index(drop=True)


def test_holdout_is_strictly_2025_and_forecast_strictly_2026():
    H, F = L("forecast_holdout"), L("forecast")
    assert H.ds.min() == "2025-01-01" and H.ds.max() == "2025-12-31"
    assert F.ds.min() == "2026-01-01" and F.ds.max() == "2026-12-31"
    assert daily().ds.max() == "2025-12-31"


def test_naive_seasonal_avg_baselines_use_only_2024_and_earlier():
    H = L("forecast_holdout")
    for s in sorted(series().index)[::4]:
        tr, g = train(s), H[H.series_id == s].sort_values("ds")
        y = tr.y.values
        assert np.allclose(g.naive, y[-1])
        assert np.allclose(g.snaive7.values, np.resize(y[-7:], len(g)), atol=2e-3)
        assert np.allclose(g.snaive365.values, np.resize(y[-365:], len(g)), atol=2e-3)
        assert np.allclose(g.avg_rate, y[-365:].mean(), atol=2e-3)
        assert np.allclose(g.croston_sba, croston_sba(y), atol=2e-3), s


def test_base_plus_pm_rebuilt_from_train_only_matches():
    H = L("forecast_holdout")
    for s in sorted(series().index)[::4]:
        tr = train(s); l = tr.tail(365); reg = l[l.pm == 0]
        base = reg[reg.shutdown_day == 0].y.mean(); sb = reg[reg.shutdown_day == 1].y.mean()
        base = 0.0 if base != base else base; sb = base if sb != sb else sb
        g = H[H.series_id == s].sort_values("ds")
        exp = np.where(g.shutdown_day.values == 1, sb, base) + g.planned_maintenance_qty.values
        assert np.allclose(g.base_plus_pm.values, exp, atol=2e-3), s


def test_covariates_in_holdout_match_independent_rebuild():
    H = L("forecast_holdout"); d = daily(); d = d[d.ds >= "2025-01-01"]
    x = H.merge(d[["series_id", "ds", "shutdown_day", "pm"]], on=["series_id", "ds"], suffixes=("", "_i"))
    assert (x.shutdown_day == x.shutdown_day_i).all()
    assert np.allclose(x.planned_maintenance_qty, x.pm)


def test_demand_type_classified_on_training_period_only():
    fs = series(); d = daily(); sd = d.set_index(["series_id", "ds"]).shutdown_day
    for s in sorted(fs.index)[::3]:
        g = d[d.series_id == s]
        bt = classify(g[g.ds <= TRAIN_END].rename(columns={"y": "net_consumption"}))[0]
        fc = classify(g.rename(columns={"y": "net_consumption"}))[0]
        assert bt == fs.at[s, "demand_type_backtest"], s
        assert fc == fs.at[s, "demand_type_forecast"], s
    H = L("forecast_holdout").drop_duplicates("series_id").set_index("series_id").demand_type
    assert (H == fs.demand_type_backtest.reindex(H.index)).all()   # holdout rows carry the 2022-2024 class, not the 2022-2025 one


def test_model_forecast_is_not_a_copy_of_actuals():
    H = L("forecast_holdout"); nz = H[H.actual > 0]
    assert (np.abs(nz.model_mean - nz.actual) < 1e-6).mean() < 0.01
    assert np.corrcoef(H.model_mean, H.actual)[0, 1] < 0.999
    assert wape(H.actual, H.model_mean) > 0.02     # a leaked model would score ~0


def test_2026_forecast_follows_history_and_adjustment_inputs_are_pre_2026():
    F, a = L("forecast"), L("forecast_adjustment")
    assert F.ds.min() > daily().ds.max()
    jan = a[a.phase.str.startswith("FORECAST") & (a.month == "2026-01") & a.applied]
    assert len(jan) == 11 and (jan.prior_month_deviation_pct.abs() > 0.2).all()
    assert a[a.phase.str.startswith("FORECAST") & (a.month != "2026-01")].applied.eq(False).all()   # no Feb-Dec correction without actuals


def test_selection_effects_are_disclosed_not_hidden():
    """Known soft leakage: the per-type method is chosen on the same 2025 holdout it is scored on, calibration of P10-P90 is in-sample, and 'moving' uses a 2025 issue date."""
    iv = J("forecast_backtest")["interval"]
    assert "in-sample" in iv["note"]
    assert all("split_check_coverage_jul_dec" in v for v in iv["calibration"].values())
    txt = open(os.path.join(ROOT, "docs", "REPORT.md")).read()
    assert "in-sample" in txt and "chosen-per-type" in txt
