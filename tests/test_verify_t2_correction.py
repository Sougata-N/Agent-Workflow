"""QA S-3 (verifying T2): the Oct-Dec 2025 correction is reproduced from the holdout using prior-month data only, and the published gains/WAPE match."""
import numpy as np, pandas as pd, pytest
from t2_helpers import L, J, wape

THR = 0.20
MONTHS = ["2025-10", "2025-11", "2025-12"]


def ledger():
    a = L("forecast_adjustment"); return a[a.phase.str.startswith("BACKTEST")].copy()


def rebuild():
    H = L("forecast_holdout"); H = H.assign(m=H.ds.str[:7])
    mo = H.groupby(["series_id", "m"])[["actual", "final_forecast"]].sum().rename(columns={"final_forecast": "orig"})
    rows = []
    for s in H.series_id.unique():
        for m in MONTHS:
            prev = (pd.Period(m) - 1).strftime("%Y-%m")
            po, pa = mo.at[(s, prev), "orig"], mo.at[(s, prev), "actual"]       # PRIOR month only
            dev = pa / po - 1 if po > 0 else np.nan
            f = pa / po if (po > 0 and abs(dev) > THR) else 1.0
            o, a = mo.at[(s, m), "orig"], mo.at[(s, m), "actual"]
            rows.append(dict(series_id=s, month=m, orig=o, actual=a, factor=f, adjusted=o * f, prior_dev=dev, applied=f != 1.0))
    return pd.DataFrame(rows)


def test_ledger_reproduces_from_independent_rebuild():
    R, P = rebuild().set_index(["series_id", "month"]), ledger().set_index(["series_id", "month"])
    assert len(R) == len(P) == 228
    P = P.loc[R.index]
    assert (R.applied == P.applied).all()
    assert np.allclose(R.factor, P.correction_factor, atol=2e-4)
    assert np.allclose(R.orig, P.original_qty, atol=0.05)
    assert np.allclose(R.actual, P.actual_qty, atol=0.01)
    assert np.allclose(R.adjusted, P.adjusted_qty, rtol=2e-4, atol=0.1)
    assert int(R.applied.sum()) == 30


def test_ledger_columns_orig_actual_dev_adjusted_gain():
    P = ledger()
    assert {"original_qty", "actual_qty", "deviation_pct", "adjusted_qty", "gain_qty"} <= set(P.columns)
    assert np.allclose(P.actual_qty / P.original_qty.replace(0, np.nan) - 1, P.deviation_pct.astype(float), rtol=1e-3, atol=2e-4, equal_nan=True)   # original_qty is published rounded to 0.01
    gain = (P.original_qty - P.actual_qty).abs() - (P.adjusted_qty - P.actual_qty).abs()
    assert np.allclose(gain, P.gain_qty, atol=0.05)


def test_threshold_and_prior_month_only():
    P = ledger()
    assert (P[P.applied].prior_month_deviation_pct.abs() > THR).all()
    assert (P[~P.applied].prior_month_deviation_pct.abs().fillna(0) <= THR + 1e-4).all()
    assert (P[~P.applied].correction_factor == 1).all()
    # factor equals the prior month's actual/original, not anything from the month being corrected
    R = rebuild().set_index(["series_id", "month"]); Q = P.set_index(["series_id", "month"])
    assert np.allclose(R.prior_dev.fillna(0), Q.prior_month_deviation_pct.fillna(0), atol=2e-4)


def test_published_wape_and_gain_summary_reproduce():
    R = rebuild(); R["gain"] = (R.orig - R.actual).abs() - (R.adjusted - R.actual).abs()
    s = J("forecast_adjustment")["backtest_summary"]["overall_and_by_type"]["all"]
    assert wape(R.actual, R.orig) == pytest.approx(s["wape_original"], abs=2e-4)
    assert wape(R.actual, R.adjusted) == pytest.approx(s["wape_adjusted"], abs=2e-4)
    assert R.gain.sum() == pytest.approx(s["gain_qty"], rel=1e-3)
    assert int(R.applied.sum()) == s["corrections_applied"]
    assert int((R.applied & (R.gain > 0)).sum()) == s["corrected_improved"]
    assert int((R.applied & (R.gain < 0)).sum()) == s["corrected_worse"]
    assert s["wape_adjusted"] < s["wape_original"]
    for m, v in J("forecast_adjustment")["backtest_summary"]["by_month"].items():
        g = R[R.month == m]
        assert wape(g.actual, g.orig) == pytest.approx(v["wape_original"], abs=2e-4)
        assert wape(g.actual, g.adjusted) == pytest.approx(v["wape_adjusted"], abs=2e-4)


def test_2026_both_published_and_corrections_listed_and_feed_requirements():
    F, a, r = L("forecast"), J("forecast_adjustment"), L("requirement_forecast")
    assert {"original", "adjusted", "factor"} <= set(F.columns)
    listed = {(c["series_id"], c["month"]) for c in a["corrections_2026"]}
    fac = F[F.factor != 1].assign(month=lambda d: d.ds.str[:7])
    assert {(s, m) for s, m in zip(fac.series_id, fac.month)} == listed and len(listed) == 11
    assert np.allclose(F.adjusted, F.original * F.factor, atol=0.01)
    # requirement forecast is fed by ADJUSTED, not original
    for hz in ("2026-03-31", "2026-12-31"):
        s = F[F.ds <= hz].groupby("series_id")[["original", "adjusted"]].sum()
        x = r[r.horizon_end == hz].set_index("series_id").reindex(s.index)
        assert np.allclose(x.forecast_adjusted_qty, s.adjusted, atol=0.3)
        assert np.allclose(x.forecast_original_qty, s.original, atol=0.3)
    assert (F.adjusted - F.original).abs().sum() > 0
