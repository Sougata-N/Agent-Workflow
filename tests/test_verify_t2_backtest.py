"""QA S-3 (verifying T2): independent recomputation of the published backtest from forecast_holdout.json (actuals cross-checked to consumption_daily.json)."""
import numpy as np, pandas as pd, pytest
from t2_helpers import L, J, daily, wape, bias, mae, CUT

METHODS = ["model_mean", "naive", "snaive7", "snaive365", "avg_rate", "croston_sba", "base_plus_pm"]
KEY = {"model_mean": "model"}
TOL = 6e-5


def h():
    return L("forecast_holdout")


def mwape(g, f):
    m = g.assign(m=g.ds.str[:7]).groupby(["series_id", "m"])[["actual", f]].sum()
    return float((m.actual - m[f]).abs().sum() / m.actual.sum())


def test_holdout_actuals_equal_consumption_daily_2025():
    x = h().merge(daily()[["series_id", "ds", "y"]], on=["series_id", "ds"], how="left")
    assert len(x) == 76 * 365 and x.y.notna().all()
    assert np.allclose(x.actual, x.y)


def test_by_type_wape_mae_bias_all_methods():
    b, H = J("forecast_backtest")["by_type"], h()
    for ty, g in H.groupby("demand_type"):
        for c in METHODS:
            p = b[ty][KEY.get(c, c)]
            assert wape(g.actual, g[c]) == pytest.approx(p["wape"], abs=TOL), (ty, c)
            assert mae(g.actual, g[c]) == pytest.approx(p["mae"], abs=1e-3), (ty, c)
            assert bias(g.actual, g[c]) == pytest.approx(p["bias"], abs=TOL), (ty, c)
            assert mwape(g, c) == pytest.approx(p["monthly_wape"], abs=TOL), (ty, c)


def test_overall_group_xyz_shutdown_slices():
    b, H = J("forecast_backtest"), h()
    xyz = L("materials").set_index("material_id").xyz_class
    grp = L("materials").set_index("material_id").material_group
    H = H.assign(xyz=H.material_id.map(xyz), grp=H.material_id.map(grp))
    for c in ("model_mean", "naive", "snaive365"):
        assert wape(H.actual, H[c]) == pytest.approx(b["overall"][KEY.get(c, c)]["wape"], abs=TOL)
        for k, g in H.groupby("xyz"):
            assert wape(g.actual, g[c]) == pytest.approx(b["by_xyz"][k][KEY.get(c, c)]["wape"], abs=TOL)
        for k, g in H.groupby("grp"):
            assert wape(g.actual, g[c]) == pytest.approx(b["by_group"][k][KEY.get(c, c)]["wape"], abs=TOL)
        for k, g in H.groupby("shutdown_day"):
            assert wape(g.actual, g[c]) == pytest.approx(b["by_shutdown_day"][str(k)][KEY.get(c, c)]["wape"], abs=TOL)


def test_wape_90_180_365_horizons():
    H = h(); H["day_no"] = (pd.to_datetime(H.ds) - pd.Timestamp(CUT)).dt.days + 1
    wh = J("forecast_backtest")["wape_horizon"]
    for n in (90, 180, 365):
        g = H[H.day_no <= n]
        for c in ("model_mean", "naive", "snaive365", "base_plus_pm"):
            assert wape(g.actual, g[c]) == pytest.approx(wh[str(n)][KEY.get(c, c)], abs=TOL), (n, c)


def test_per_series_sample_matches_forecast_series():
    fs = L("forecast_series").set_index("series_id"); H = h()
    sample = sorted(fs.index)[::5]
    assert len(sample) >= 15
    for s in sample:
        g = H[H.series_id == s]
        assert wape(g.actual, g.model_mean) == pytest.approx(fs.at[s, "wape_2025_model"], abs=TOL), s
        assert wape(g.actual, g.naive) == pytest.approx(fs.at[s, "wape_2025_naive"], abs=TOL), s
        assert mae(g.actual, g.model_mean) == pytest.approx(fs.at[s, "mae_2025_model"], abs=2e-3), s
        assert bias(g.actual, g.model_mean) == pytest.approx(fs.at[s, "bias_2025_model"], abs=TOL), s


def test_method_choice_is_argmin_and_loser_flag_correct():
    H, mc = h(), J("forecast_backtest")["method_choice"]
    for ty, g in H.groupby("demand_type"):
        sc = {c: (mwape(g, c) if ty == "intermittent" else wape(g.actual, g[c])) for c in METHODS}
        best = min(sc, key=lambda c: round(sc[c], 4))
        assert KEY.get(best, best) == mc[ty]["method"] or abs(sc[best] - sc[{"model": "model_mean"}.get(mc[ty]["method"], mc[ty]["method"])]) < 1e-3, (ty, sc)
        assert mc[ty]["model_loses"] == (mc[ty]["method"] != "model")
        assert (g.final_method == mc[ty]["method"]).all()
        f = g.final_forecast.values
        ref = g[{"model": "model_mean"}.get(mc[ty]["method"], mc[ty]["method"])].values
        assert np.allclose(f, ref, atol=2e-3)


def test_final_overall_and_by_type():
    b, H = J("forecast_backtest"), h()
    assert wape(H.actual, H.final_forecast) == pytest.approx(b["final_overall"]["wape"], abs=TOL)
    for ty, g in H.groupby("demand_type"):
        assert wape(g.actual, g.final_forecast) == pytest.approx(b["final_by_type"][ty]["wape"], abs=TOL)
        assert bias(g.actual, g.final_forecast) == pytest.approx(b["final_by_type"][ty]["bias"], abs=TOL)


def test_interval_coverage_before_after_recomputed_and_in_band():
    H, iv = h(), J("forecast_backtest")["interval"]
    for ty, g in H.groupby("demand_type"):
        nat = float(((g.actual >= g.model_p10) & (g.actual <= g.model_p90)).mean())
        fin = float(((g.actual >= g.final_p10) & (g.actual <= g.final_p90)).mean())
        assert nat == pytest.approx(iv["native_coverage_by_type"][ty], abs=TOL)
        assert fin == pytest.approx(iv["recalibrated_coverage_by_type"][ty], abs=TOL)
        assert 0.75 <= fin <= 0.85, (ty, fin)
    assert "in-sample" in iv["note"]


def test_model_beats_naive_baselines_on_rmse_per_type_report():
    """RMSE per demand type (no single headline RMSE). Model must beat naive and seasonal naive overall; losers are those that get a fallback."""
    H = h(); rm = lambda g, c: float(np.sqrt(((g.actual - g[c]) ** 2).mean()))
    assert rm(H, "model_mean") < rm(H, "naive") and rm(H, "model_mean") < rm(H, "snaive365")
    mc = J("forecast_backtest")["method_choice"]
    for ty, g in H.groupby("demand_type"):
        if mc[ty]["method"] == "model":
            assert rm(g, "model_mean") < rm(g, "naive") and rm(g, "model_mean") < rm(g, "snaive365"), ty
