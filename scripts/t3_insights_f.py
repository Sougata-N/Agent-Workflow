"""T3 area 13: budget vs actual for CY2024/CY2025 by month, quarter and FYTD;
category > group > type; consumption and PR from budgets, PO and GR from plan_vs_actual."""
import os, sys, json, math
sys.path.insert(0, os.path.dirname(__file__))
from t3_lib import *


def area13():
    bud = L("budgets")            # consumption + PR budget/actual by month, group, type
    pva = L("plan_vs_actual")     # plan, PO, GR by month, group, type
    cat = L("categories").set_index("material_group").business_category
    bud["business_category"] = bud.material_group.map(cat).fillna("Uncategorised*")
    pva["business_category"] = pva.material_group.map(cat).fillna("Uncategorised*")
    bud["cy"] = bud.calendar_month.str[:4]
    bud["q"] = bud.calendar_month.map(_cq)
    pva["cy"] = pva.calendar_month.str[:4]
    pva["q"] = pva.calendar_month.map(_cq)

    rows = []
    def emit(period_type, period, grp_cols, b, p):
        # merge measures on the grouping
        for key, sub_b in b.groupby(grp_cols):
            key = key if isinstance(key, tuple) else (key,)
            d = dict(zip(grp_cols if isinstance(grp_cols, list) else [grp_cols], key))
            sub_p = p
            for c, v in d.items():
                sub_p = sub_p[sub_p[c] == v]
            rows.append({"period_type": period_type, "period": period,
                "business_category": d.get("business_category"), "material_group": d.get("material_group"),
                "material_type": d.get("material_type"),
                "consumption_budget_inr": round(float(sub_b.consumption_budget_inr.sum()), 2),
                "actual_consumption_inr": round(float(sub_b.actual_consumption_inr.sum()), 2),
                "pr_budget_inr": round(float(sub_b.pr_budget_inr.sum()), 2),
                "actual_pr_inr": round(float(sub_b.actual_pr_inr.sum()), 2),
                "plan_value_inr": round(float(sub_p.plan_value_inr.sum()), 2),
                "actual_po_value_inr": round(float(sub_p.actual_po_value_inr.sum()), 2),
                "actual_gr_value_inr": round(float(sub_p.actual_gr_value_inr.sum()), 2),
                "consumption_variance_inr": round(float(sub_b.consumption_budget_inr.sum() - sub_b.actual_consumption_inr.sum()), 2),
                "pr_variance_inr": round(float(sub_b.pr_budget_inr.sum() - sub_b.actual_pr_inr.sum()), 2),
                "po_variance_plan_minus_po_inr": round(float(sub_p.plan_value_inr.sum() - sub_p.actual_po_value_inr.sum()), 2)})

    grps = ["business_category", "material_group", "material_type"]
    # monthly
    for mon in sorted(set(bud.calendar_month)):
        emit("month", mon, grps, bud[bud.calendar_month == mon], pva[pva.calendar_month == mon])
    # quarterly
    for q in sorted(set(bud.q)):
        emit("quarter", q, grps, bud[bud.q == q], pva[pva.q == q])
    # FYTD (calendar year to date; both full CY2024 and CY2025 here)
    for cy in ["2024", "2025"]:
        emit("cytd", "CY" + cy, grps, bud[bud.cy == cy], pva[pva.cy == cy])
    df = pd.DataFrame(rows)
    # top variances (by abs consumption variance, cytd)
    tv = df[df.period_type == "cytd"].copy()
    tv["abs"] = tv.consumption_variance_inr.abs()
    top = tv.sort_values("abs", ascending=False).head(10)
    top_expl = [{"period": r.period, "business_category": r.business_category, "material_group": r.material_group,
                 "material_type": r.material_type, "consumption_variance_inr": r.consumption_variance_inr,
                 "explanation": ("Actual consumption %s budget by %.0f INR" % (
                     "under" if r.consumption_variance_inr > 0 else "over", abs(r.consumption_variance_inr)))}
                for r in top.itertuples()]
    write_table("insight_budget_vs_actual", df,
                "Area 13: budget vs actual for CY2024 and CY2025 by month, quarter and calendar-YTD, across category > group > type - consumption and PR from budgets, PO and GR from plan vs actual.",
                "period_type x period x category x group x type", "budgets.json, plan_vs_actual.json, categories.json (Neon via Context Flow)",
                "Consumption/PR budget and actual from budgets; PO/GR from plan_vs_actual (both are INR). Category mapping proposed*. Warehouse not in these sources (N/A). Variance = Plan - PO (positive = under plan).",
                {"top_variances_cytd": top_expl})
    check("area13 rows", len(df) > 0, "%d rows" % len(df))
    return df


def _cq(mon):
    y, m = mon.split("-")
    return "%s-Q%d" % (y, (int(m) - 1) // 3 + 1)
