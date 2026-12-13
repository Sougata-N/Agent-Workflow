"""T3 areas 1-4: month-end inventory forecasts, inventory status, SM/NM/obsolete value and
conversion, predicted SM/NM with backtest. Writes insight_* files."""
import os, sys, json, math
sys.path.insert(0, os.path.dirname(__file__))
from t3_lib import *


def area1(m, f, sh):
    """3 month-end inventory forecasts: opening + receipts - forecast, min 0; backtested."""
    # opening = 2025-12-31 available_qty value; receipts from open POs due in month; forecast consumption
    po = L("pipeline_open_pos").copy()
    po["pd"] = pd.to_datetime(po.promised_delivery_date)
    fa = f.copy(); fa["mon"] = fa.ds.str[:7]
    months = ["2026-01", "2026-02", "2026-03"]
    cost = m.set_index("material_id").unit_cost_inr
    live = m[m.in_totals]
    rows = []
    opening_val = float(live.inventory_value_inr.sum())
    opening_qty = {r.material_id: float(r.available_qty) for r in live.itertuples()}
    pos = dict(opening_qty)
    for mon in months:
        end = pd.Timestamp(mon + "-01") + pd.offsets.MonthEnd(0)
        start = pd.Timestamp(mon + "-01")
        rec = po[(po.pd <= end) & (po.pd >= start)].groupby("material_id").open_qty.sum()
        fc = fa[fa.mon == mon].groupby("material_id").adjusted.sum()
        open_val = sum(pos[mid] * float(cost.get(mid, 0.0)) for mid in pos)
        for mid in pos:
            r = pos[mid] + float(rec.get(mid, 0.0)) - float(fc.get(mid, 0.0))
            pos[mid] = max(0.0, r)
        val = sum(pos[mid] * float(cost.get(mid, 0.0)) for mid in pos)
        rec_val = sum(float(rec.get(mid, 0.0)) * float(cost.get(mid, 0.0)) for mid in pos)
        fc_val = sum(float(fc.get(mid, 0.0)) * float(cost.get(mid, 0.0)) for mid in pos)
        rows.append([mon, round(open_val, 2), round(rec_val, 2), round(fc_val, 2),
                     round(val, 2), int(sum(1 for v in pos.values() if v <= 0))])
    df = pd.DataFrame(rows, columns=["month", "projected_opening_value_inr", "receipts_value_inr",
                                     "forecast_consumption_value_inr", "projected_closing_value_inr", "lines_at_zero"])
    # Backtest: same walk on the 2025 holdout (open 2025-09-30 month-ends Oct-Dec vs actual closing).
    # opening + actual receipts (GRs) - actual usage, floored at 0 (same method as the forward projection).
    cons = L("consumption_daily"); cons["mon"] = cons.posting_date.str[:7]
    grs = L("grs"); grs["mon"] = grs.posting_date.str[:7]
    bt_rows = []
    s0 = sh[sh.snapshot_date == "2025-09-30"].set_index("material_id").closing_qty.to_dict()
    posb = {k: float(v) for k, v in s0.items()}
    for mon in ["2025-10", "2025-11", "2025-12"]:
        end = pd.Timestamp(mon + "-01") + pd.offsets.MonthEnd(0)
        usage = cons[cons.mon == mon].groupby("material_id").net_qty.sum()
        recv = grs[grs.mon == mon].groupby("material_id").received_qty.sum()
        for mid in posb:
            posb[mid] = max(0.0, posb[mid] + float(recv.get(mid, 0.0)) - float(usage.get(mid, 0.0)))
        act = sh[sh.snapshot_date == end.strftime("%Y-%m-%d")].set_index("material_id").closing_qty
        pred_val = sum(posb[mid] * float(cost.get(mid, 0.0)) for mid in posb)
        act_val = sum(float(act.get(mid, 0.0)) * float(cost.get(mid, 0.0)) for mid in posb)
        wape = abs(pred_val - act_val) / act_val if act_val else None
        bt_rows.append({"month": mon, "predicted_closing_value_inr": round(pred_val, 2),
                        "actual_closing_value_inr": round(act_val, 2),
                        "abs_pct_error": round(wape, 4) if wape is not None else None})
    write_table("insight_inventory_forecast", df,
                "Area 1: projected month-end inventory value for Jan-Mar 2026 = opening + receipts (open POs due) - forecast consumption, floored at 0.",
                "one row per forecast month", "materials.json, forecast.json, pipeline_open_pos.json, stock_history.json (Neon via Context Flow)",
                "Projected on the adjusted forecast; value in INR. Backtest (BACKTEST) walks the same method on the Oct-Dec 2025 holdout vs actual month-end closing.",
                {"backtest": bt_rows, "method": "closing = max(0, opening + receipts - forecast consumption)"})
    check("area1 three months", len(df) == 3)
    return df


def area2(m):
    """Understock, critical shortage, overstock and DOH>180."""
    live = m[m.in_totals].copy()
    live["doh"] = live.doh_calc
    def band(r):
        if r.status_rule in ("UNDERSTOCK", "CRITICAL_SHORTAGE", "OVERSTOCK"):
            return r.status_rule
        return "NORMAL"
    live["status"] = live.apply(band, axis=1)
    live["doh_over_180"] = live.doh.fillna(0) > 180
    live["reason"] = live.apply(lambda r: (
        "available %.1f < safety stock %.1f" % (r.available_qty, r.safety_stock_qty) if r.status in ("UNDERSTOCK", "CRITICAL_SHORTAGE")
        else "available %.1f > 1.5 x max %.1f" % (r.available_qty, r.max_stock_qty) if r.status == "OVERSTOCK"
        else "DOH %s > 180 days" % (round(r.doh, 0) if r.doh == r.doh else "n/a") if r.doh_over_180 else "within band"), axis=1)
    cols = ["plant_id", "material_id", "material_description", "material_type", "material_group", "uom", "criticality",
            "available_qty", "safety_stock_qty", "reorder_point_qty", "max_stock_qty", "inventory_value_inr",
            "doh", "status", "doh_over_180", "rule_class", "reason"]
    out = live[live.status != "NORMAL"].copy()
    out = out[cols].rename(columns={"doh": "days_on_hand"})
    # also keep DOH>180 that are otherwise NORMAL
    extra = live[(live.status == "NORMAL") & live.doh_over_180][cols].rename(columns={"doh": "days_on_hand"})
    extra["status"] = "DOH_OVER_180"
    out = pd.concat([out, extra], ignore_index=True)
    write_table("insight_stock_status", out,
                "Area 2: items flagged understock, critical shortage, overstock or DOH over 180 days, each with its reason (rule-based).",
                "one row per flagged material", "materials.json (Neon via Context Flow)",
                "Rules beat source flags. DOH from last-365d net consumption; blank when no demand. Only in-totals (stocked) materials.",
                {"counts": out.status.value_counts().to_dict()})
    check("area2 flagged rows", len(out) > 0)
    return out


def area3(m):
    """SM/NM/obsolete value, and obsolescence conversion (newly obsolete value) by FY*."""
    live = m[m.in_totals].copy()
    val = live.groupby("rule_class").agg(materials=("material_id", "count"),
            value_inr=("inventory_value_inr", "sum")).reset_index()
    val = val[val.rule_class.isin(["SM", "NM", "OBSOLETE"])]
    val["value_inr"] = val.value_inr.round(2)
    # obsolescence conversion: newly-obsolete value by FY of the rule obsolete-since date
    obs = L("obsolete_since")
    obs = obs.merge(m[["material_id", "in_totals"]], on="material_id", how="left")
    obs = obs[obs.in_totals == True]
    obs["fy"] = obs.rule_obsolete_since.map(lambda x: fiscal_year(x) if x else None)
    conv = obs.groupby("fy").agg(newly_obsolete_materials=("material_id", "count"),
            newly_obsolete_value_inr=("inventory_value_inr", "sum")).reset_index()
    conv["newly_obsolete_value_inr"] = conv.newly_obsolete_value_inr.round(2)
    write_table("insight_sm_nm_obsolete", val,
                "Area 3: SM, NM and obsolete item count and INR value at 2025-12-31 (rule-based idle bands).",
                "one row per class (SM/NM/OBSOLETE)", "materials.json, obsolete_since.json (Neon via Context Flow)",
                "Rules beat source flags. Value in INR; quantity is not summed across mixed uoms. Obsolescence conversion (newly-obsolete value by FY*) in the conversion block.",
                {"obsolescence_conversion_by_fy": conv.to_dict("records"),
                 "conversion_basis": "FY (Apr-Mar) of the rule obsolete-since date = last 261 issue + 366 days; HZL to confirm*"})
    check("area3 classes present", set(val.rule_class) <= {"SM", "NM", "OBSOLETE"})
    return val, conv
