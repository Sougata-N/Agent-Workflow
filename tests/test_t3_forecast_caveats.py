"""T3: the two T2 QA findings are published, measured from the data, and reflected in the alert feed."""
import json, os
import numpy as np
import pandas as pd
import pytest

D = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "public", "data")


def J(n):
    return json.load(open(os.path.join(D, n + ".json")))


def L(n):
    d = J(n)
    return pd.DataFrame(d["rows"], columns=d["columns"])


@pytest.fixture(scope="module")
def caveats():
    return J("insight_forecast_caveats")


@pytest.fixture(scope="module")
def fa(caveats):
    return next(f for f in caveats["findings"] if f["finding"].startswith("A"))


@pytest.fixture(scope="module")
def fb(caveats):
    return next(f for f in caveats["findings"] if f["finding"].startswith("B"))


def test_published_and_listed_in_manifest_and_schema():
    man = J("manifest")
    assert any(f["file"] == "insight_forecast_caveats.json" for f in man["files"])
    s = open(os.path.join(D, "SCHEMA.md")).read()
    assert "insight_forecast_caveats.json" in s
    assert man["insights"]["areas"] == 17        # the addendum is not an 18th checklist area


def test_finding_a_maintenance_input_matches_the_source(fa):
    mr = L("maintenance_requirements")
    y25, y26 = mr[mr.requirement_date.str[:4] == "2025"], mr[mr.requirement_date.str[:4] == "2026"]
    mi = fa["maintenance_input"]
    assert mi["2025_statuses"] == sorted(set(y25.status)) == ["COMPLETED"]
    assert mi["2026_statuses"] == sorted(set(y26.status)) == ["PLANNED"]
    assert mi["2025_qty"] == pytest.approx(float(y25.required_qty.sum()), abs=0.01)
    assert mi["2026_qty"] == pytest.approx(float(y26.required_qty.sum()), abs=0.01)
    assert mi["2026_qty"] < mi["2025_qty"] / 10          # this is the whole finding


def test_finding_a_per_series_numbers_recompute_from_published_forecast(fa):
    F, H = L("forecast"), L("forecast_holdout")
    a25 = H.groupby("series_id").actual.sum()
    f26 = F.groupby("series_id").adjusted.sum()
    ids = set(F[F.demand_type == "intermittent"].series_id)
    assert {r["series_id"] for r in fa["series"]} == ids
    for r in fa["series"]:
        s = r["series_id"]
        assert r["actual_2025_qty"] == pytest.approx(float(a25[s]), abs=0.02)
        assert r["forecast_2026_qty"] == pytest.approx(float(f26[s]), abs=0.02)
        if r["actual_2025_qty"] > 0:
            assert r["coverage_2026_vs_2025"] == pytest.approx(r["forecast_2026_qty"] / r["actual_2025_qty"], abs=1e-3)
        assert r["advisory_demand_floor_qty"] == pytest.approx(r["actual_2025_qty"], abs=0.02)
        assert r["floor_gap_qty"] == pytest.approx(max(0.0, r["advisory_demand_floor_qty"] - r["forecast_2026_qty"]), abs=0.02)
        assert r["floor_gap_qty"] >= 0 and r["reason"]


def test_finding_a_flag_rule_and_total(fa):
    flagged = [r for r in fa["series"] if r["review_flag"] != "OK"]
    for r in fa["series"]:
        want = r["actual_2025_qty"] > 1000 and (r["coverage_2026_vs_2025"] or 1) < 0.5
        assert (r["review_flag"] != "OK") == want, r["series_id"]
    assert fa["summary"]["flagged_series"] == len(flagged)
    assert fa["summary"]["unforecast_vs_2025_run_rate_inr"] == pytest.approx(sum(r["floor_gap_value_inr"] for r in flagged), abs=1.0)


def test_finding_a_floor_is_advisory_only_published_forecast_unchanged(fa):
    """The floor must not have been silently applied: the published 2026 forecast still shows the gap."""
    F = L("forecast")
    f26 = F.groupby("series_id").adjusted.sum()
    for r in fa["series"]:
        if r["review_flag"] != "OK":
            assert float(f26[r["series_id"]]) < r["advisory_demand_floor_qty"]
    assert "advisory" in fa["treatment"].lower()


def test_finding_a_raises_an_alert_per_flagged_material(fa):
    al = L("insight_alerts")
    mp = al[al.alert_type == "MAINTENANCE_PLAN_INCOMPLETE"]
    flagged = {r["material_id"] for r in fa["series"] if r["review_flag"] != "OK"}
    assert set(mp.material_id) == flagged and len(flagged) > 0
    assert (mp.basis == "Prediction").all() and (mp.severity == "High").all()
    assert mp.owner.str.len().gt(0).all() and mp.action.str.len().gt(10).all()


def test_finding_b_out_of_sample_split_recomputes(fb):
    H = L("forecast_holdout")
    for ty, v in fb["by_demand_type"].items():
        g = H[H.demand_type == ty]
        te = g[(g.ds >= "2025-07-01") & (g.ds <= "2025-12-31")]
        col = {"model": "model_mean"}.get(v["published_choice_in_sample"], v["published_choice_in_sample"])
        if v["metric"] == "monthly_wape":
            m = te.assign(_m=te.ds.str[:7]).groupby(["series_id", "_m"])[["actual", col]].sum()
            got = float((m.actual - m[col]).abs().sum() / m.actual.sum())
        else:
            got = float((te.actual - te[col]).abs().sum() / te.actual.sum())
        assert v["out_of_sample_score_of_published_choice"] == pytest.approx(got, abs=1e-3), ty
        assert v["chosen_on"].startswith("2025-01-01") and v["scored_on"].startswith("2025-07-01")


def test_finding_b_reports_where_the_choice_would_change(fb):
    d = fb["by_demand_type"]
    assert set(d) == {"steady", "variable", "declining", "intermittent"}
    for ty, v in d.items():
        assert v["same_choice"] == (v["out_of_sample_choice"] == v["published_choice_in_sample"])
        assert len(v["all_scores_out_of_sample"]) == 7
    assert fb["summary"]["same_choice_out_of_sample"] == sum(1 for v in d.values() if v["same_choice"])
    assert "in-sample" in fb["statement"].lower()


def test_caveats_file_carries_no_labels_or_sql():
    txt = open(os.path.join(D, "insight_forecast_caveats.json")).read()
    for bad in ("test_case_label", "SELECT ", "password", "ALL_PLANTS"):
        assert bad.lower() not in txt.lower()
