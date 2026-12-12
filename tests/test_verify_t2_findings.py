"""QA S-3 (verifying T2): findings that are NOT arithmetic errors but weaken what the numbers mean. Kept as strict-False xfail so the suite stays green and the finding stays visible."""
import numpy as np, pytest
from t2_helpers import L, J


def _intermittent_ids():
    return L("forecast").query("demand_type == 'intermittent'").series_id.unique()


def test_finding_backtest_and_2026_use_the_same_kind_of_planned_maintenance_input_DOCUMENTED():
    """Documented facts (these pass): 2025 pm in the holdout comes from COMPLETED orders (known after the fact); 2026 pm comes from PLANNED rows only."""
    mr = L("maintenance_requirements"); y25 = mr[mr.requirement_date.str[:4] == "2025"]; y26 = mr[mr.requirement_date.str[:4] == "2026"]
    assert set(y25.status) == {"COMPLETED"} and set(y26.status) == {"PLANNED"}
    assert y25.required_qty.sum() > 1_000_000 and y26.required_qty.sum() < 25_000


@pytest.mark.xfail(strict=False, reason="FINDING: intermittent fallback 'base_plus_pm' scores WAPE 0.005 in the 2025 backtest because 2025 planned_maintenance_qty (completed orders, ~1.0M units) explains ~96% of demand; "
                   "for 2026 only ~1.4k units of PLANNED maintenance exist for the same materials, so the 2026 forecast for 8 of 10 intermittent items collapses to ~5.4k units/yr vs ~130k in 2025. Backtest accuracy does not transfer.")
def test_intermittent_2026_forecast_is_consistent_with_2025_actuals():
    F, H = L("forecast"), L("forecast_holdout"); ids = _intermittent_ids()
    a25 = H[H.series_id.isin(ids)].groupby("series_id").actual.sum(); f26 = F[F.series_id.isin(ids)].groupby("series_id").original.sum()
    big = a25[a25 > 1000].index
    assert (f26[big] / a25[big]).between(0.5, 1.5).all()


@pytest.mark.xfail(strict=False, reason="FINDING: the raw Context Flow mean is negative for 2 intermittent series (model_mean sums -28,049 and -21,828); published 'original' is clipped at 0 so no negative is exposed, but the model column itself is not physically valid there.")
def test_model_mean_never_negative():
    assert (L("forecast").model_mean >= 0).all()


def test_selection_is_on_the_scored_holdout_so_chosen_per_type_wape_is_optimistic_DOCUMENTED():
    """The per-type method is picked on 2025 and then scored on 2025; the published 'chosen-per-type' WAPE is therefore in-sample. The docs say so for the band but not for the method choice."""
    txt = open("docs/REPORT.md").read().lower()
    assert "chosen-per-type" in txt and "in-sample" in txt
