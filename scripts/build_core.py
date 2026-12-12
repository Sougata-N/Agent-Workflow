import pandas as pd
from _common import *

def build():
    F = load_facts(); m = load_materials(); c = load_cons()
    # ---- checks on source ----
    check("consumption rows", len(c) == 118951, str(len(c)))
    check("net 261-262 total", int(c.net_qty.sum()) == int(c.issue_261_qty.sum() - c.return_262_qty.sum()), str(c.net_qty.sum()))
    check("materials = 97 (ZSPR 58 + ZSPN 39)", len(m) == 97 and set(m.material_type) == {"ZSPR", "ZSPN"})
    check("no-stock codes marked", int((~m.has_stock).sum()) == 5, str(m[~m.has_stock].material_id.tolist()))
    check("idle days from 261 issues equals source last_consumption", int(((m.last_issue_261_date.fillna("") != m.last_consumption_date.fillna("")) & m.has_stock).sum()) == 0)
    # mismatches (rules beat flags)
    fm = m.flag_movement_class.map(FLAG_MAP)
    m["class_mismatch"] = m.has_stock & (fm != m.rule_class)
    m["status_mismatch"] = m.has_stock & (m.flag_inventory_status != m.status_rule)
    dm = m.dim_nm_sm_class.map({"ACTIVE": "ACTIVE", "SM": "SM", "NM": "NM", "OBSOLETE": "OBSOLETE"})
    m["dim_class_mismatch"] = (dm != m.rule_class)
    mm = {"flag_vs_rule_class": int(m.class_mismatch.sum()), "flag_vs_rule_status": int(m.status_mismatch.sum()),
          "dim_class_vs_rule_class": int(m.dim_class_mismatch.sum())}
    print("mismatches", mm)
    # DOH recalc from last 365d net consumption
    c365 = c[c.posting_date > "2024-12-31"].groupby("material_id").net_qty.sum()
    m["t12m_net_qty_calc"] = m.material_id.map(c365).fillna(0)
    m["doh_calc"] = (m.available_qty / (m.t12m_net_qty_calc / 365)).where(m.t12m_net_qty_calc > 0)
    # snapshot reconcile
    sn = F["snapshot"]; s31 = sn[sn.snapshot_date == ASOF].set_index("material_id")
    d = (m.set_index("material_id").available_qty.dropna() - s31.closing_qty.reindex(m[m.has_stock].material_id)).abs()
    check("available_qty vs snapshot closing 2025-12-31 (max abs diff)", True, "max=%s, n_diff=%d" % (d.max(), int((d > 0.5).sum())))
    mm["available_vs_snapshot_closing_diff_lines"] = int((d > 0.5).sum())

    # ---- materials ----
    cols = ["material_id","material_description","material_type","material_group","material_subgroup","uom","unit_cost_inr","criticality",
      "abc_class","xyz_class","insurance_spare_flag","shutdown_material_flag","shutdown_material_flag_plant","repairable_flag","shelf_life_days",
      "min_order_qty","order_multiple","planned_delivery_days","first_use_date","material_created_date","has_stock","in_totals","warehouse",
      "available_qty","blocked_qty","quality_inspection_qty","reserved_qty","in_transit_qty","on_order_qty","inventory_value_inr",
      "safety_stock_qty","reorder_point_qty","max_stock_qty","trailing_12m_demand_qty","t12m_net_qty_calc","days_on_hand","doh_calc",
      "last_issue_261_date","idle_days","rule_class","flag_movement_class","dim_nm_sm_class","class_mismatch","dim_class_mismatch",
      "status_rule","flag_inventory_status","status_mismatch","overstock_rule","excess_qty","excess_value_inr","status_reason","classification_reason",
      "forecast_method","plant_demand_class","dim_demand_class","obsolete_since_date"]
    mt = m[cols].rename(columns={"uom": "uom", "dim_nm_sm_class": "dim_class", "flag_movement_class": "flag_class",
        "flag_inventory_status": "flag_status", "obsolete_since_date": "obsolete_since_date_source", "days_on_hand": "doh_source"})
    mt.insert(0, "plant_id", PLANT)
    for k in ["has_stock","in_totals","class_mismatch","dim_class_mismatch","status_mismatch","overstock_rule"]: mt[k] = mt[k].astype(bool)
    write_table("materials", mt, "Material master and as-of stock position with rule-based idle-day class and stock status (flags kept beside the rules; mismatches marked).",
        "one row per material (ZSPR/ZSPN), plant HZL_DEMO_01", "Neon public.dim_material, inventory_classification, material_plant_classification, ref_material_group, fact_inventory_snapshot parts, fact_material_movement parts",
        "5 codes have no stock row (has_stock=false, in_totals=false) and are excluded from every total. Idle days are computed from the last 261 issue to 2025-12-31. dim_* class and *_all_plants fields describe all plants and are not used for HZL_DEMO_01 totals. Max/SS/ROP are plant values.")
    live = m[m.in_totals]
    # ---- inventory_summary ----
    rows = []
    def agg(dim, keycol):
        for (k, u), g in live.groupby([keycol, "uom"]):
            rows.append([dim, str(k), u, len(g), round(g.available_qty.sum(), 3), round(g.inventory_value_inr.sum(), 2),
                         int(g.overstock_rule.sum()), round(g.excess_qty.sum(), 3), round(g.excess_value_inr.sum(), 2)])
    live = live.assign(all="ALL", insurance=live.insurance_spare_flag)
    for dim, col in [("total","all"),("rule_class","rule_class"),("status_rule","status_rule"),("material_type","material_type"),
                     ("material_group","material_group"),("criticality","criticality"),("warehouse","warehouse"),("insurance_spare","insurance"),("xyz_class","xyz_class")]:
        agg(dim, col)
    sm = pd.DataFrame(rows, columns=["dimension","key","uom","materials","available_qty","inventory_value_inr","overstock_items","excess_qty","excess_value_inr"])
    write_table("inventory_summary", sm, "As-of 2025-12-31 stock summary: quantity per uom (never added across uoms), INR value and overstock excess (above max, overstock items only).",
        "dimension x key x uom", "derived from materials.json (Neon via Context Flow)", "Only the 92 materials with stock are summed. Value is INR and may be added across uoms; quantity may not.",
        {"asOf": ASOF})
    tv = float(live.inventory_value_inr.sum())
    check("summary total value = materials value", abs(sm[sm.dimension == "total"].inventory_value_inr.sum() - tv) < 1, "%.2f INR" % tv)
    check("summary value by class = total", abs(sm[sm.dimension == "rule_class"].inventory_value_inr.sum() - tv) < 1)
    # ---- stock WH ----
    sw = m[m.has_stock][["material_id","material_type","warehouse","uom","available_qty","blocked_qty","quality_inspection_qty","reserved_qty","in_transit_qty","on_order_qty","inventory_value_inr"]].copy()
    write_table("stock_wh", sw, "Stock by warehouse (storage location) at 2025-12-31 per material, with uom.", "one row per material in its warehouse", "Neon public.inventory_classification, fact_inventory_snapshot parts",
        "Each material sits in one storage location in the source.")
    st = sn.merge(m[["material_id","uom","warehouse","unit_cost_inr"]], on="material_id")
    st["closing_value_inr"] = (st.closing_qty * st.unit_cost_inr).round(2)
    sh = st[["snapshot_date","material_id","warehouse","uom","closing_qty","blocked_qty","quality_inspection_qty","reserved_qty","in_transit_qty","on_order_qty","demand_qty","closing_value_inr"]]
    write_table("stock_history", sh, "Month-end stock history 2022-01 to 2025-12.", "month-end x material", "Neon public.fact_inventory_snapshot_part_001..004",
        "closing_value_inr = closing_qty x current unit_cost_inr (assumed constant*). demand_qty is the source monthly demand.")
    check("stock_history rows 92x48", len(sh) == 4416, str(len(sh)))
    # ---- kpis ----
    k = F["kpi"]
    check("kpi plant only HZL_DEMO_01", set(k.plant_id) == {PLANT})
    kk = k[["snapshot_date","posting_month","fiscal_year","fiscal_month","kpi_code","kpi_value","kpi_uom","scenario_label"]].sort_values(["kpi_code","snapshot_date"])
    write_table("kpis", kk, "Monthly KPI series for HZL_DEMO_01 as provided by Neon (simulated POC figures).", "kpi_code x month-end", "Neon public.inventory_kpi_monthly",
        "Simulated demo figures. Source KPI rows are not split by material type; reconcile with inventory_summary before use. 11 codes run 48 months, 14 codes 37 months.")
    g = k[(k.kpi_code == "GROSS_INVENTORY_VALUE_INR") & (k.snapshot_date == ASOF)].kpi_value
    print("kpi gross inv 2025-12", g.tolist(), "materials total", tv)
    check("kpi gross inventory vs materials value (info)", True, "kpi=%s materials=%.0f" % (g.tolist(), tv))
    # ---- reorder ----
    ro = F["reorder"].merge(m[["material_id","uom","rule_class","status_rule","criticality"]], on="material_id", how="left")
    ro = ro.drop(columns=[c for c in ["plant_id","note"] if c in ro.columns])
    write_table("reorder", ro, "Source reorder recommendations at 2025-12-31 (qty to max, MOQ and multiple applied by source) with the rule class and status beside them.",
        "one row per recommended material", "Neon public.reorder_recommendation", "Source recommendations; T3 recomputes timing from stock plus pipeline. Rows for non-active or overstock items are kept and visible through rule_class/status_rule.")
    # ---- plan vs actual ----
    p = F["plan"].copy(); p = p.drop(columns=["plant_id"])
    p["variance_plan_minus_po_inr"] = (p.plan_value_inr - p.actual_po_value_inr).round(2)
    p["uom"] = "INR"
    write_table("plan_vs_actual", p, "Business plan vs actual PO and GR value by month, group and type (Variance = Plan - PO; positive = under plan).",
        "calendar_month x material_group x material_type x shutdown_driven", "Neon public.business_plan_vs_actual",
        "Values in INR. variance_inr/variance_pct are the source columns; variance_plan_minus_po_inr is recomputed.")
    # ---- consumption daily dense ----
    days = pd.date_range("2022-01-01", ASOF).strftime("%Y-%m-%d")
    mats = sorted(c.material_id.unique())
    idx = pd.MultiIndex.from_product([days, mats], names=["posting_date", "material_id"])
    d = c.set_index(["posting_date", "material_id"]).reindex(idx).fillna(0).reset_index()
    d = d.merge(m[["material_id","uom"]], on="material_id")
    for col in ["net_qty","issue_261_qty","return_262_qty"]: d[col] = d[col].astype(int) if (d[col] % 1 == 0).all() else d[col]
    d = d.sort_values(["material_id","posting_date"])[["posting_date","material_id","uom","net_qty","issue_261_qty","return_262_qty"]]
    write_table("consumption_daily", d, "Daily net consumption (movement 261 issues minus 262 returns) per material, dense calendar, 0 when none.",
        "day x material (92 materials with movements, 2022-01-01..2025-12-31)", "Neon public.fact_material_movement_part_001..003",
        "5 materials without any movement are not listed (see materials.json). Net can be negative on days with only returns.")
    check("consumption_daily dense rows", len(d) == 92 * 1461, str(len(d)))
    check("consumption_daily net total reconciles to source", int(d.net_qty.sum()) == int(c.net_qty.sum()), str(int(d.net_qty.sum())))
    return m, F, mm
