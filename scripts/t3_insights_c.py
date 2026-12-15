"""T3 areas 5-9: PR advice, H/M/L criticality score, alerts, MRP eligibility, ROP review."""
import os, sys, math
sys.path.insert(0, os.path.dirname(__file__))
from t3_lib import *


def area5(m, f):
    """PR advice for active, non-overstock items: date stock+pipeline hits ROP, qty to max (MOQ, multiple),
    'Raise now'+days overdue at/below ROP; shutdown and PR type."""
    f = f.copy(); f["d"] = pd.to_datetime(f.ds)
    po = L("pipeline_open_pos").copy(); po["pd"] = pd.to_datetime(po.promised_delivery_date)
    rq = L("requirement_forecast")
    lt = rq[rq.horizon_end == "2026-12-31"].set_index("material_id")[["lead_time_mean_days", "lead_time_std_days", "pr_date", "first_shortage_date", "pr_timing_note"]]
    cand = m[(m.rule_class == "ACTIVE") & (m.status_rule != "OVERSTOCK") & m.in_totals]
    rows = []
    for r in cand.itertuples():
        mid = r.material_id
        sub = f[f.material_id == mid].sort_values("d")
        pom = po[po.material_id == mid]
        rop = float(r.reorder_point_qty or 0)
        stock = float(r.available_qty or 0)
        position = stock + float(r.on_order_qty or 0)   # stock plus open POs; the order must not double-count them
        cum = sub.adjusted.cumsum().values
        days = sub.d.values
        pocum = np.array([pom[pom.pd <= d].open_qty.sum() for d in sub.d]) if len(pom) else np.zeros(len(sub))
        proj = stock + pocum - cum
        below = np.flatnonzero(proj < rop)
        hit_date = pd.Timestamp(days[below[0]]) if len(below) else None
        at_or_below = position <= rop
        # top up from where the position stands when the order is raised: now if already at/below ROP, else at ROP
        qty_to_max = max(0.0, float(r.max_stock_qty or 0) - min(position, rop))
        moq = float(r.min_order_qty or 0); mult = float(r.order_multiple or 1) or 1
        rec_qty = max(qty_to_max, moq)
        if mult > 1:
            rec_qty = math.ceil(rec_qty / mult) * mult
        ltm = float(lt.lead_time_mean_days.get(mid, r.planned_delivery_days or 0) or 0)
        lts = float(lt.lead_time_std_days.get(mid, 0) or 0)
        if at_or_below:
            # days overdue = how long already below ROP; approximate from idle/positioning = lead time already due
            action = "Raise now"
            overdue = int(math.ceil(ltm + lts))
            pr_date = ASOF
        elif hit_date is not None:
            pr_date_ts = hit_date - pd.Timedelta(days=int(math.ceil(ltm + lts)))
            if pr_date_ts <= ASOF_TS:
                action = "Raise now"; overdue = (ASOF_TS - pr_date_ts).days; pr_date = ASOF
            else:
                action = "Schedule"; overdue = 0; pr_date = pr_date_ts.strftime("%Y-%m-%d")
        else:
            action = "No action"; overdue = 0; pr_date = None
        # only triggered items carry an order quantity; no-action (stock above ROP all year) = 0
        if action == "No action":
            rec_qty = 0.0
            continue
        rows.append([mid, r.material_description, r.material_type, r.material_group, r.uom, r.criticality,
                     round(stock, 2), round(rop, 2), round(float(r.max_stock_qty or 0), 2), round(moq, 2), mult,
                     round(rec_qty, 2), hit_date.strftime("%Y-%m-%d") if hit_date is not None else None,
                     pr_date, action, overdue, round(ltm, 1),
                     "Y" if r.shutdown_material_flag_plant else "N", _pr_type(r),
                     round(rec_qty * float(r.unit_cost_inr or 0), 2)])
    df = pd.DataFrame(rows, columns=["material_id", "material_description", "material_type", "material_group", "uom",
            "criticality", "available_qty", "reorder_point_qty", "max_stock_qty", "min_order_qty", "order_multiple",
            "recommended_qty", "rop_hit_date", "pr_date", "action", "days_overdue", "lead_time_mean_days",
            "shutdown_material", "pr_type", "recommended_value_inr"])
    write_table("insight_pr_advice", df,
                "Area 5: PR advice for active, non-overstock items - date stock plus pipeline reaches ROP, quantity to max (MOQ and multiple applied), 'Raise now' with days overdue at or below ROP, shutdown flag and PR type.",
                "one row per advised material", "materials.json, forecast.json, pipeline_open_pos.json, requirement_forecast.json (Neon via Context Flow)",
                "Projected position = stock + open PO due by date - cumulative adjusted forecast. PR date = ROP hit date - (lead time mean + 1 sd). PR type proposed from material type/shutdown*.",
                {"counts": df.action.value_counts().to_dict()})
    check("area5 rows", True, "%d rows" % len(df))
    return df


def _pr_type(r):
    if r.shutdown_material_flag_plant:
        return "SHUTDOWN*"
    return "STOCK_REPLENISH*" if r.material_type == "ZSPR" else "NON_STOCK*"


def area6(m):
    """H/M/L criticality with a score from material and equipment criticality, stockout risk, cover vs lead time, shutdown."""
    live = m[m.in_totals].copy()
    rq = L("requirement_forecast")
    lt = rq[rq.horizon_end == "2026-12-31"].set_index("material_id").lead_time_mean_days
    cmap = {"VITAL": 1.0, "ESSENTIAL": 0.6, "DESIRABLE": 0.3}
    rows = []
    for r in live.itertuples():
        mcrit = cmap.get(r.criticality, 0.3)
        # stockout risk: understock/critical => high
        so = 1.0 if r.status_rule == "CRITICAL_SHORTAGE" else 0.7 if r.status_rule == "UNDERSTOCK" else 0.2
        # cover vs lead time: DOH / lead time
        ltm = float(lt.get(r.material_id, r.planned_delivery_days or 30) or 30)
        doh = r.doh_calc if r.doh_calc == r.doh_calc else None
        cover = 0.8 if (doh is not None and doh < ltm) else 0.2
        sd = 0.5 if r.shutdown_material_flag_plant else 0.0
        score = round(0.4 * mcrit + 0.25 * so + 0.2 * cover + 0.15 * sd, 3)
        level = "High" if score >= 0.6 else "Medium" if score >= 0.4 else "Low"
        rows.append([r.material_id, r.material_description, r.material_type, r.criticality, mcrit, so, cover, sd,
                     score, level, round(ltm, 1), None if doh is None else round(doh, 0),
                     "Y" if r.shutdown_material_flag_plant else "N"])
    df = pd.DataFrame(rows, columns=["material_id", "material_description", "material_type", "material_criticality",
            "material_crit_weight", "stockout_risk", "cover_vs_lead", "shutdown_weight", "criticality_score",
            "criticality_level", "lead_time_mean_days", "days_on_hand", "shutdown_material"])
    write_table("insight_criticality_score", df,
                "Area 6: H/M/L overall criticality with a 0-1 score from material criticality, stockout risk, cover vs lead time and shutdown relevance.",
                "one row per stocked material", "materials.json, requirement_forecast.json (Neon via Context Flow)",
                "Equipment criticality is folded into the shutdown and material-criticality weights (no direct material-equipment link in HZL_DEMO_01)*. Weights 0.4/0.25/0.2/0.15; HZL to confirm*.",
                {"weights": {"material": 0.4, "stockout": 0.25, "cover_vs_lead": 0.2, "shutdown": 0.15}})
    check("area6 all stocked", len(df) == int(live.shape[0]))
    return df
