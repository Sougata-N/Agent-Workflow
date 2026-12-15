"""T3 areas 7-9: alerts, MRP eligibility, ROP history + suggested ROP/SS review."""
import os, sys
sys.path.insert(0, os.path.dirname(__file__))
from t3_lib import *


def area7(m, pr_advice, pred_sm_nm, qa_finding_a=None):
    """Alerts with severity, owner, action and Rule or Prediction."""
    live = m[m.in_totals]
    po = L("pipeline_open_pos"); prs = L("prs")
    rows = []
    def add(mid, typ, sev, owner, action, basis, detail):
        rows.append([mid, typ, sev, owner, action, basis, detail])
    for r in live.itertuples():
        if r.status_rule == "OVERSTOCK":
            add(r.material_id, "OVERSTOCK", "Medium", "Inventory planner", "Review for redistribution/hold ordering", "Rule",
                "available %.1f > 1.5 x max %.1f" % (r.available_qty, r.max_stock_qty))
        if r.status_rule in ("UNDERSTOCK", "CRITICAL_SHORTAGE"):
            sev = "High" if r.status_rule == "CRITICAL_SHORTAGE" else "Medium"
            add(r.material_id, r.status_rule, sev, "Buyer", "Raise/expedite replenishment", "Rule",
                "available %.1f < safety stock %.1f" % (r.available_qty, r.safety_stock_qty))
        if r.rule_class in ("SM", "NM", "OBSOLETE"):
            add(r.material_id, r.rule_class, "Medium" if r.rule_class != "OBSOLETE" else "High", "Category manager",
                "Review for redeployment/disposal", "Rule", "idle %d days" % int(r.idle_days))
    for r in pred_sm_nm.itertuples():
        add(r.material_id, "PREDICTED_%s" % r.predicted_class, "Medium", "Category manager", "Pre-empt lapse: plan drawdown", "Prediction",
            "%s risk %s by %s" % (r.risk_level, r.risk_score, r.horizon_end))
    for r in pr_advice.itertuples():
        if r.action == "Raise now":
            add(r.material_id, "PR_TIMING_OVERDUE", "High", "Buyer", "Raise PR now", "Prediction",
                "PR overdue by %d days; recommend %.0f" % (r.days_overdue, r.recommended_qty))
    # overdue open POs
    for r in po.itertuples():
        if r.overdue_vs_asof:
            add(r.material_id, "OVERDUE_PO", "Medium", "Buyer", "Expedite open PO", "Rule",
                "PO %s promised %s, overdue %d days" % (r.po_number, r.promised_delivery_date, -int(r.days_to_promised)))
    # overdue PRs (approved, not yet converted, request old)
    opr = prs[(prs.status.isin(["OPEN", "APPROVED"])) & (prs.required_date < ASOF)]
    ordered = set(zip(L("pos").pr_number, L("pos").pr_item))   # a PR already converted to a PO is not overdue
    opr = opr[[k not in ordered for k in zip(opr.pr_number, opr.pr_item)]]
    for r in opr.itertuples():
        add(r.material_id, "OVERDUE_PR", "Medium", "Buyer", "Progress PR to PO", "Rule",
            "PR %s required %s is past due" % (r.pr_number, r.required_date))
    # forecast caveat carried from the T2 QA: intermittent items whose 2026 maintenance plan is incomplete
    if qa_finding_a:
        for s in qa_finding_a["series"]:
            if s["review_flag"] != "OK":
                add(s["material_id"], "MAINTENANCE_PLAN_INCOMPLETE", "High", "Maintenance planner",
                    "Load the 2026 maintenance plan or accept the advisory demand floor before this item drives a PR",
                    "Prediction",
                    "2026 forecast %.0f vs 2025 actual %.0f (coverage %.0f%%); advisory floor gap %.0f (%.2f Cr)" % (
                        s["forecast_2026_qty"], s["actual_2025_qty"], 100 * (s["coverage_2026_vs_2025"] or 0),
                        s["floor_gap_qty"], s["floor_gap_value_inr"] / 1e7))
    df = pd.DataFrame(rows, columns=["material_id", "alert_type", "severity", "owner", "action", "basis", "detail"])
    df = df.merge(m[["material_id", "material_description", "material_type"]], on="material_id", how="left")
    write_table("insight_alerts", df,
                "Area 7: alert feed - over/understock, SM/NM, predicted SM/NM, PR timing, overdue PR and PO, each with severity, owner, action and Rule or Prediction basis.",
                "one row per alert", "materials.json, pipeline_open_pos.json, prs.json, insight_pr_advice.json, insight_predicted_sm_nm.json (Neon via Context Flow)",
                "Rule-based and prediction-based alerts are separated by the basis column. Excess-on-order is covered by OVERSTOCK with open-PO detail.",
                {"counts_by_severity": df.severity.value_counts().to_dict(), "counts_by_basis": df.basis.value_counts().to_dict()})
    check("area7 alerts", len(df) > 0)
    return df


def area8(m):
    """MRP Eligible if used >=9/12 months and active, else Manual; months and trend."""
    cons = L("consumption_daily"); cons["mon"] = cons.posting_date.str[:7]
    last12 = ["%d-%02d" % (2025, mth) for mth in range(1, 13)]
    used = cons[(cons.issue_261_qty > 0) & (cons.mon.isin(last12))].groupby("material_id").mon.nunique()
    # trend: compare H2 vs H1 2025 monthly avg issue qty
    h1 = cons[cons.mon.isin(last12[:6])].groupby("material_id").issue_261_qty.sum()
    h2 = cons[cons.mon.isin(last12[6:])].groupby("material_id").issue_261_qty.sum()
    rows = []
    for r in m.itertuples():
        mid = r.material_id
        months = int(used.get(mid, 0))
        active = r.rule_class == "ACTIVE"
        elig = "MRP Eligible" if (months >= 9 and active) else "Manual"
        a, b = float(h1.get(mid, 0)), float(h2.get(mid, 0))
        trend = "rising" if b > a * 1.1 else "falling" if b < a * 0.9 else "flat"
        rows.append([mid, r.material_description, r.material_type, r.uom, r.rule_class, months, elig, trend,
                     round(a, 1), round(b, 1)])
    df = pd.DataFrame(rows, columns=["material_id", "material_description", "material_type", "uom", "rule_class",
            "months_used_last_12", "mrp_recommendation", "demand_trend", "issue_qty_h1_2025", "issue_qty_h2_2025"])
    write_table("insight_mrp_eligibility", df,
                "Area 8: MRP Eligible when used in at least 9 of the last 12 months and active, else Manual; with months used and a H2-vs-H1 2025 demand trend.",
                "one row per material", "materials.json, consumption_daily.json (Neon via Context Flow)",
                "Months counted from 261 issues in 2025. Trend is H2/H1 2025 issue qty (>+/-10%).",
                {"counts": df.mrp_recommendation.value_counts().to_dict()})
    check("area8 all materials", len(df) == len(m))
    return df


def area9(m):
    """ROP history; suggested ROP/SS vs current, flag >10%."""
    rh = L("rop_history")
    rq = L("requirement_forecast")
    r12 = rq[rq.horizon_end == "2026-12-31"].set_index("material_id")
    cons = L("consumption_daily"); cons["d"] = pd.to_datetime(cons.posting_date)
    rate = cons[cons.d > "2024-12-31"].groupby("material_id").net_qty.sum() / 365.0
    rows = []
    for r in m[m.in_totals].itertuples():
        mid = r.material_id
        ltm = float(r12.lead_time_mean_days.get(mid, r.planned_delivery_days or 0) or 0)
        ss_sug = float(r12.safety_stock_qty.get(mid, r.safety_stock_qty) or 0)
        adr = float(rate.get(mid, 0))
        rop_sug = round(adr * ltm + ss_sug, 2)
        cur_rop = float(r.reorder_point_qty or 0)
        cur_ss = float(r.safety_stock_qty or 0)
        rop_dev = (rop_sug - cur_rop) / cur_rop if cur_rop else None
        ss_dev = (ss_sug - cur_ss) / cur_ss if cur_ss else None
        flag = (rop_dev is not None and abs(rop_dev) > 0.10) or (ss_dev is not None and abs(ss_dev) > 0.10)
        rows.append([mid, r.material_description, r.material_type, r.uom, round(adr, 3), round(ltm, 1),
                     cur_rop, rop_sug, round(rop_dev * 100, 1) if rop_dev is not None else None,
                     cur_ss, round(ss_sug, 2), round(ss_dev * 100, 1) if ss_dev is not None else None,
                     bool(flag), int((rh.material_id == mid).sum())])
    df = pd.DataFrame(rows, columns=["material_id", "material_description", "material_type", "uom",
            "avg_daily_demand", "lead_time_mean_days", "current_rop", "suggested_rop", "rop_deviation_pct",
            "current_safety_stock", "suggested_safety_stock", "ss_deviation_pct", "review_flag", "rop_change_count"])
    write_table("insight_rop_review", df,
                "Area 9: suggested ROP and safety stock vs current, flagged when they deviate by more than 10%, with the count of historical ROP changes.",
                "one row per stocked material", "materials.json, rop_history.json, requirement_forecast.json, consumption_daily.json (Neon via Context Flow)",
                "Suggested ROP = avg daily demand (2025) x lead-time mean + suggested safety stock (z=1.65*). ROP history detail in rop_history.json.",
                {"flagged": int(df.review_flag.sum())})
    check("area9 rows", len(df) == int(m.in_totals.sum()))
    return df
