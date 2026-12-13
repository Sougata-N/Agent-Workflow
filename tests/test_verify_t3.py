"""T3 independent verification (QA seat, not the builder).

Recomputes from public/data/ alone, without importing the build scripts, so the
published insight files are checked against the rules in the brief rather than
against the code that produced them:
  - idle bands (Active 0-90, SM 91-180, NM 181-365, Obsolete >365)
  - overstock (>1.5x max) and excess (above max, overstock items only)
  - DOH>180, SM/NM/obsolete value and obsolescence conversion by FY
  - savings and opportunity arithmetic
  - KPI actuals 1-13
  - variable-pay slabs (4.4 days -> 25%) and the SMI incentive/penalty bands
  - POC comparisons
  - public/ holds no label data
"""
import json
import math
import os

import pandas as pd
import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "public", "data")
HOLDING_RATE = 0.08


def obj(name):
    with open(os.path.join(DATA, name + ".json")) as f:
        return json.load(f)


def tbl(name):
    d = obj(name)
    return pd.DataFrame(d["rows"], columns=d["columns"])


@pytest.fixture(scope="module")
def mat():
    return tbl("materials")


@pytest.fixture(scope="module")
def live(mat):
    return mat[mat.in_totals == True].copy()  # noqa: E712


# ---------------------------------------------------------------- idle bands
def idle_class(d):
    if d is None or (isinstance(d, float) and math.isnan(d)):
        return "NO_MOVEMENT"
    d = int(d)
    return "ACTIVE" if d <= 90 else "SM" if d <= 180 else "NM" if d <= 365 else "OBSOLETE"


@pytest.mark.parametrize("days,expected", [
    (0, "ACTIVE"), (90, "ACTIVE"), (91, "SM"), (180, "SM"),
    (181, "NM"), (365, "NM"), (366, "OBSOLETE"), (None, "NO_MOVEMENT"),
])
def test_idle_band_boundaries(days, expected):
    assert idle_class(days) == expected


def test_published_rule_class_matches_idle_days(live):
    mine = live.idle_days.apply(idle_class)
    bad = live[mine != live.rule_class]
    assert bad.empty, bad[["material_id", "idle_days", "rule_class"]].to_dict("records")


# ------------------------------------------------------- overstock / excess
def test_overstock_rule_is_above_1_5x_max(live):
    mine = live.available_qty > 1.5 * live.max_stock_qty
    assert (mine == live.overstock_rule).all()
    assert int(mine.sum()) == 6


def test_excess_is_above_max_on_overstock_items_only(live):
    mine_qty = (live.available_qty - live.max_stock_qty).clip(lower=0).where(live.overstock_rule, 0.0)
    assert round(float(mine_qty.sum()), 3) == round(float(live.excess_qty.sum()), 3)
    mine_val = mine_qty * live.unit_cost_inr
    assert round(float(mine_val.sum()), 2) == round(float(live.excess_value_inr.sum()), 2)
    # non-overstock items carry no excess
    assert float(live.loc[~live.overstock_rule, "excess_qty"].sum()) == 0.0


def test_inventory_summary_total_reconciles(live):
    inv = tbl("inventory_summary")
    tot = inv[(inv.dimension == "total")]
    assert round(float(tot.inventory_value_inr.sum()), 2) == round(float(live.inventory_value_inr.sum()), 2)
    assert round(float(tot.excess_value_inr.sum()), 2) == round(float(live.excess_value_inr.sum()), 2)
    assert int(tot.materials.sum()) == len(live)


# ----------------------------------------------------------------- area 2/3
def test_doh_over_180_count(live):
    assert int((live.doh_calc.fillna(0) > 180).sum()) == 24
    ss = tbl("insight_stock_status")
    assert int(ss.doh_over_180.sum()) == 24
    flagged = set(ss[ss.doh_over_180].material_id)
    assert flagged == set(live[live.doh_calc.fillna(0) > 180].material_id)


def test_sm_nm_obsolete_value(live):
    g = (live[live.rule_class.isin(["SM", "NM", "OBSOLETE"])]
         .groupby("rule_class").inventory_value_inr.sum().round(2).to_dict())
    pub = {r[0]: r[2] for r in obj("insight_sm_nm_obsolete")["rows"]}
    assert pub == g
    assert round(sum(g.values()), 2) == 4436979415.58


def test_obsolescence_conversion_by_fy(mat):
    obs = tbl("obsolete_since").merge(mat[["material_id", "in_totals"]], on="material_id", how="left")
    obs = obs[obs.in_totals == True]  # noqa: E712

    def fy(x):
        d = pd.Timestamp(x)
        y = d.year if d.month >= 4 else d.year - 1
        return "FY%d-%02d" % (y, (y + 1) % 100)

    obs["fy"] = obs.rule_obsolete_since.map(fy)
    mine = obs.groupby("fy").inventory_value_inr.sum().round(2).to_dict()
    pub = {r["fy"]: r["newly_obsolete_value_inr"]
           for r in obj("insight_sm_nm_obsolete")["obsolescence_conversion_by_fy"]}
    assert pub == mine


def test_obsolete_since_is_last_issue_plus_366(mat):
    obs = tbl("obsolete_since")
    last = mat.set_index("material_id").last_issue_261_date
    for r in obs.itertuples():
        li = last.get(r.material_id)
        if li and r.rule_obsolete_since:
            exp = (pd.Timestamp(li) + pd.Timedelta(days=366)).strftime("%Y-%m-%d")
            assert r.rule_obsolete_since == exp, r.material_id


# ------------------------------------------------------------ areas 11 / 12
def test_savings_arithmetic(live, mat):
    adv = tbl("insight_pr_advice")
    cost = mat.set_index("material_id").unit_cost_inr
    cand = live[(live.rule_class == "ACTIVE") & (live.status_rule != "OVERSTOCK")]
    base = {r.material_id: max(0.0, float(r.max_stock_qty or 0) - float(r.available_qty or 0))
            for r in cand.itertuples()}
    a = {r.material_id: float(r.recommended_qty) for r in adv.itertuples()}
    base_val = sum(v * float(cost.get(k, 0)) for k, v in base.items())
    adv_val = sum(a.get(k, 0.0) * float(cost.get(k, 0)) for k in base)
    s = obj("insight_savings")["summary"]
    assert round(base_val, 2) == s["baseline_order_to_max_value_inr"]
    assert round(adv_val, 2) == s["advised_value_inr"]
    assert round(base_val - adv_val, 2) == s["order_value_saving_inr"]
    assert round((base_val - adv_val) * HOLDING_RATE, 2) == s["annual_holding_saving_inr"]
    assert s["holding_rate"] == HOLDING_RATE
    assert s["baseline_pr_count"] == len(cand)
    assert s["advised_pr_count"] == len(adv)
    assert s["pr_count_reduction"] == len(cand) - len(adv)
    assert not set(a) - set(base), "advice outside the active non-overstock candidate set"


def test_opportunity_counts_each_material_once(live):
    total = float(live.inventory_value_inr.sum())
    opp = {}
    for r in live.itertuples():
        v, cat = 0.0, None
        if r.overstock_rule and r.excess_value_inr:
            v, cat = float(r.excess_value_inr), "EXCESS"
        if r.rule_class in ("SM", "NM", "OBSOLETE") and float(r.inventory_value_inr) > v:
            v, cat = float(r.inventory_value_inr), r.rule_class
        if v > 0:
            opp[r.material_id] = v
    s = obj("insight_opportunity")["summary"]
    rows = tbl("insight_opportunity")
    assert len(rows) == len(opp) == rows.material_id.nunique()
    assert round(sum(opp.values()), 2) == s["opportunity_value_inr"]
    assert round(total, 2) == s["total_inventory_value_inr"]
    assert round(s["opportunity_value_inr"] / total * 100, 2) == s["opportunity_pct_of_inventory"]
    assert round(s["opportunity_value_inr"] - total * s["target_pct"] / 100, 2) == s["gap_to_target_inr"]
    wc = s["working_capital_released_inr"]
    assert round(s["opportunity_value_inr"] * 0.3, 2) == wc["3m"]
    assert round(s["opportunity_value_inr"] * 0.6, 2) == wc["6m"]
    assert s["opportunity_value_inr"] == wc["12m"]


# ------------------------------------------------------------------ KPIs
@pytest.fixture(scope="module")
def kpi_rows():
    return {r[0]: dict(zip(obj("insight_kpis")["columns"], r)) for r in obj("insight_kpis")["rows"]}


def test_thirteen_kpis_each_with_target_status_period(kpi_rows):
    assert sorted(kpi_rows) == list(range(1, 14))
    for n, r in kpi_rows.items():
        assert r["target"], n
        assert r["status"], n
        assert r["period"], n


@pytest.mark.parametrize("n,code,how", [
    (1, "GROSS_INVENTORY_VALUE_INR", "min"),
    (2, "NON_MOVING_VALUE_INR", "min"),
    (3, "SLOW_MOVING_VALUE_INR", "min"),
    (4, "OBSOLETE_VALUE_INR", "mean"),
])
def test_kpi_1_4_baseline_and_actual(kpi_rows, n, code, how):
    k = tbl("kpis")
    prior = k[(k.kpi_code == code) & (k.fiscal_year == "FY2024-25")].kpi_value.astype(float)
    assert kpi_rows[n]["baseline"] == round(float(getattr(prior, how)()), 2)
    latest = k[k.kpi_code == code].sort_values("snapshot_date").kpi_value.astype(float).iloc[-1]
    assert kpi_rows[n]["actual"] == round(float(latest), 2)


def test_kpi_2_3_actual_matches_rule_based_value(kpi_rows, live):
    by = live.groupby("rule_class").inventory_value_inr.sum().round(2)
    assert kpi_rows[2]["actual"] == by["NM"]
    assert kpi_rows[3]["actual"] == by["SM"]


def test_kpi_6_is_inventory_backtest_accuracy(kpi_rows):
    errs = [r["abs_pct_error"] for r in obj("insight_inventory_forecast")["backtest"]]
    assert kpi_rows[6]["actual"] == round((1 - sum(errs) / len(errs)) * 100, 1)


def test_kpi_8_vital_insurance_cover(kpi_rows, live):
    sel = live[(live.criticality == "VITAL") | (live.insurance_spare_flag == True)]  # noqa: E712
    assert kpi_rows[8]["actual"] == round(float((sel.available_qty >= sel.safety_stock_qty).mean()) * 100, 1)


def test_kpi_9_rop_reviewed(kpi_rows):
    rr = tbl("insight_rop_review")
    assert kpi_rows[9]["actual"] == round(float((rr.review_flag == False).mean()) * 100, 1)  # noqa: E712


def test_kpi_11_pr_date_coverage(kpi_rows, live):
    adv = tbl("insight_pr_advice")
    act = live[(live.rule_class == "ACTIVE") & (live.status_rule != "OVERSTOCK")]
    assert kpi_rows[11]["actual"] == round(len(set(act.material_id) & set(adv.material_id)) / len(act) * 100, 1)


def test_kpi_13_nom_against_prior_fy_average(kpi_rows):
    k = tbl("kpis")
    prior = k[(k.kpi_code == "DAYS_ON_HAND") & (k.fiscal_year == "FY2024-25")].kpi_value.astype(float)
    assert kpi_rows[13]["baseline"] == round(float(prior.mean()), 2)
    latest = k[k.kpi_code == "DAYS_ON_HAND"].sort_values("snapshot_date").kpi_value.astype(float).iloc[-1]
    assert kpi_rows[13]["actual"] == round(float(latest), 2)


def test_kpi_status_direction(kpi_rows):
    for n, pct in [(1, -10), (2, -10), (3, -20), (4, -5)]:
        r = kpi_rows[n]
        goal = r["baseline"] * (1 + pct / 100.0)
        assert r["status"] == ("On track" if r["actual"] <= goal else "Behind")


# --------------------------------------------------------- variable pay
def nom_rate(days):
    if days is None or days <= 1:
        return 0.0
    if days <= 2:
        return 0.10
    if days <= 3:
        return 0.15
    if days <= 4:
        return 0.20
    if days <= 7:
        return 0.25
    return 0.35


@pytest.mark.parametrize("days,rate", [
    (0.5, 0.0), (1, 0.0), (1.01, 0.10), (2, 0.10), (2.5, 0.15), (3, 0.15),
    (3.5, 0.20), (4, 0.20), (4.4, 0.25), (7, 0.25), (7.1, 0.35), (12, 0.35),
])
def test_nom_slabs_including_4_point_4(days, rate):
    assert nom_rate(days) == rate


def smi_bands(pct):
    a = abs(pct)
    if a <= 5:
        return (0.0, 1.0)
    if a <= 10:
        return (0.0, 2.0)
    if a <= 20:
        return (0.0, 5.0)
    if a <= 25:
        return (5.0, 5.0)
    if a <= 30:
        return (8.0, 5.0)
    return (None, 5.0)


@pytest.mark.parametrize("pct,band", [
    (0, (0.0, 1.0)), (5, (0.0, 1.0)), (-5, (0.0, 1.0)), (7, (0.0, 2.0)), (10, (0.0, 2.0)),
    (15, (0.0, 5.0)), (20, (0.0, 5.0)), (22, (5.0, 5.0)), (25, (5.0, 5.0)),
    (27, (8.0, 5.0)), (30, (8.0, 5.0)), (31, (None, 5.0)), (98.03, (None, 5.0)),
])
def test_smi_incentive_penalty_bands(pct, band):
    assert smi_bands(pct) == band


def test_variable_pay_statement_recomputes():
    vp = obj("insight_variable_pay")
    k = tbl("kpis")
    prior = k[(k.kpi_code == "DAYS_ON_HAND") & (k.fiscal_year == "FY2024-25")].kpi_value.astype(float)
    now = float(k[k.kpi_code == "DAYS_ON_HAND"].sort_values("snapshot_date").kpi_value.iloc[-1])
    base = round(float(prior.mean()), 2)
    cut = round(base - round(now, 2), 2)
    assert vp["nom_baseline_days"] == base
    assert vp["nom_now_days"] == round(now, 2)
    assert vp["nom_days_cut"] == cut
    assert vp["nom_slab_rate"] == nom_rate(cut)

    smi = k[k.kpi_code == "SLOW_MOVING_VALUE_INR"].sort_values("snapshot_date")
    qe = smi[smi.snapshot_date.str[5:7].isin(["03", "06", "09", "12"])].kpi_value.astype(float)
    change = round((float(qe.iloc[-1]) - float(qe.iloc[-2])) / float(qe.iloc[-2]) * 100, 2)
    assert vp["smi_change_pct_vs_prior_qtr"] == change
    assert vp["smi_falls"] is (change < 0)
    assert vp["nom_falls"] is (cut > 0)
    assert vp["payable_both_fall"] is (change < 0 and cut > 0)
    inc, pen = smi_bands(change)
    assert vp["smi_incentive_rate"] == inc and vp["smi_penalty_rate"] == pen
    # nothing is payable unless BOTH fall
    if not vp["payable_both_fall"]:
        assert vp["gross_variable_pay_inr"] == 0.0
        assert vp["nom_component_inr"] == 0.0
        assert vp["smi_component_inr"] == 0.0
    assert "Simulated" in vp["note"] or "Illustrative" in vp["note"]


def test_variable_pay_net_of_initiatives():
    ini = tbl("initiatives")
    net = float(ini.apply(lambda r: r.inventory_value_impact_inr if r.effect == "DECREASE"
                          else -r.inventory_value_impact_inr, axis=1).sum())
    assert obj("insight_variable_pay")["net_initiative_value_inr"] == round(net, 2)


# ------------------------------------------------------------------- POC
def test_poc_covers_the_required_items():
    poc = obj("insight_poc")
    items = " | ".join(i["item"] for i in poc["poc_items"])
    for want in ["1 ", "2 ", "4 ", "5 ", "8 ", "10 ", "Understand" if False else "Understock"]:
        assert want in items, want
    for i in poc["poc_items"]:
        measured = i.get("predicted_vs_actual_pct") is not None or "backtest" in i or "pairs" in i or "covered" in i
        assert measured or i.get("note"), i["item"]


def test_poc_item1_meets_90_and_matches_the_backtest():
    poc = obj("insight_poc")
    item = [i for i in poc["poc_items"] if i["item"].startswith("1 ")][0]
    errs = [r["abs_pct_error"] for r in obj("insight_inventory_forecast")["backtest"]]
    assert item["predicted_vs_actual_pct"] == round((1 - sum(errs) / len(errs)) * 100, 1)
    assert item["target_pct"] == 90
    assert item["meets_90"] is (item["predicted_vs_actual_pct"] >= 90)


def test_poc_backtest_is_oct_dec_2025():
    months = [r["month"] for r in obj("insight_inventory_forecast")["backtest"]]
    assert months == ["2025-10", "2025-11", "2025-12"]


def test_poc_label_scores_are_counts_only():
    scores = obj("insight_poc")["label_scores"]
    assert set(scores) >= {"3_SM", "3_NM", "3_OBSOLETE", "4_predicted_sm_nm_vs_declining", "10_duplicates"}
    for name, s in scores.items():
        for key in ("found", "missed", "false_alarms"):
            assert isinstance(s[key], int), name
        if "label_count" in s:
            assert s["found"] + s["missed"] == s["label_count"], name


def test_poc_reduction_target_is_ten_percent():
    assert obj("insight_poc")["reduction_vs_target"]["target_pct"] == 10
    assert obj("insight_opportunity")["summary"]["target_pct"] == 10.0


# --------------------------------------------------- no label data in public/
def test_public_holds_no_label_rows():
    """Label material ids and verdicts must never be published - only aggregate scores."""
    poc = json.dumps(obj("insight_poc"))
    import re
    assert not re.findall(r"HZL\d+", poc), "material ids leaked into the POC file"
    for f in os.listdir(DATA):
        if not f.endswith(".json"):
            continue
        d = json.load(open(os.path.join(DATA, f)))
        cols = d.get("columns", []) if isinstance(d, dict) else []
        for c in cols:
            assert "test_case" not in str(c).lower(), (f, c)
            assert str(c).lower() not in ("label", "labels", "ground_truth", "expected_class"), (f, c)


def test_no_label_file_is_published():
    names = os.listdir(DATA)
    assert "test_case_labels.json" not in names
    assert not [n for n in names if "label" in n.lower()]


def test_public_holds_no_credentials_sql_or_all_plants_rows():
    import re
    for f in os.listdir(DATA):
        if not f.endswith(".json"):
            continue
        t = open(os.path.join(DATA, f), encoding="utf-8", errors="replace").read()
        for pat in [r"postgres(ql)?://", r"\bpassword\b", r"api[_-]?key", r"\bsecret\b",
                    r"SELECT\s+.+\s+FROM\s", r"ALL_PLANTS"]:
            assert not re.search(pat, t, re.I), (f, pat)
