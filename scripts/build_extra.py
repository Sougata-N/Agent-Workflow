import pandas as pd, numpy as np
from _common import *

def build(m, F):
    uom = m.set_index("material_id").uom
    # ---- dims (one object, several small tables) ----
    pt = F["pr_type"].drop(columns=["note"]).copy()
    pt["note"] = "Descriptions proposed*; HZL to confirm"
    dims = {
      "asOf": ASOF, "plant": F["plant"].to_dict("records"),
      "storage_location": F["storage_location"].drop(columns=["plant_id"]).to_dict("records"),
      "pr_type": pt.to_dict("records"),
      "supplier": F["supplier"].to_dict("records"),
      "criticality": F["ref_criticality"].to_dict("records"),
      "material_group": F["ref_material_group"].to_dict("records"),
      "fiscal_month": F["ref_fiscal_month"].to_dict("records"),
      "equipment": F["equipment"].drop(columns=["plant_id"]).to_dict("records"),
      "material_type": [{"material_type": "ZSPR", "label": "Spares (ZSPR)"}, {"material_type": "ZSPN", "label": "Spares non-stock/other (ZSPN)*"}],
      "idle_bands": [{"class": "ACTIVE", "min_days": 0, "max_days": 90}, {"class": "SM", "min_days": 91, "max_days": 180},
                     {"class": "NM", "min_days": 181, "max_days": 365}, {"class": "OBSOLETE", "min_days": 366, "max_days": None}],
      "stock_rules": {"overstock": "available > 1.5 x max_stock_qty", "excess": "available - max_stock_qty, overstock items only",
                      "fiscal_year": "Apr-Mar", "halves": ["Apr-Sep", "Oct-Mar"], "thresholds_note": "Thresholds from HZL brief; HZL to confirm*"},
    }
    n = sum(len(v) for v in dims.values() if isinstance(v, list))
    write_obj("dims", dims, "Reference dimensions: plant, warehouses, PR types (with shutdown flag), suppliers, criticality, groups, fiscal calendar, equipment, idle bands and stock rules.",
              "one object, several small lists", "Neon public.dim_plant, dim_storage_location, dim_pr_type, dim_supplier, ref_criticality, ref_material_group, ref_fiscal_month, dim_equipment",
              "Only HZL_DEMO_01 rows. Material type labels are proposed*.", rows=n)
    cm = F["category_map"].copy(); cm["status"] = "Proposed*; HZL to confirm"
    write_table("categories", cm.drop(columns=["mapping_status"]).assign(source_status=cm.mapping_status),
        "Proposed business categories per material group (category > group > type hierarchy).", "one row per material group", "Neon public.category_map", "Proposed mapping, not confirmed by HZL*.")
    # ---- PRs ----
    pr = F["pr"].merge(F["pr_type"][["pr_type", "shutdown_driven"]].rename(columns={"shutdown_driven": "type_shutdown_driven"}), on="pr_type", how="left")
    pr["shutdown_flag"] = (pr.shutdown_id.notna() | pr.shutdown_id_inferred.notna()).map({True: "Y", False: "N"})
    pr["shutdown_link"] = pr.shutdown_id.fillna(pr.shutdown_id_inferred)
    pr["shutdown_link_basis"] = np.where(pr.shutdown_id.notna(), "recorded", np.where(pr.shutdown_id_inferred.notna(), "inferred", None))
    pr["uom"] = pr.material_id.map(uom)
    pr = pr[["pr_number","pr_item","material_id","uom","pr_type","type_shutdown_driven","status","priority","request_date","approval_date","required_date",
             "requested_qty","approved_qty","shutdown_id","shutdown_id_inferred","shutdown_link","shutdown_link_basis","shutdown_flag","stock_plus_on_order_qty","reorder_point_at_request"]]
    write_table("prs", pr, "Purchase requisitions 2022-01..2025-12 for ZSPR/ZSPN at HZL_DEMO_01: type, status, dates and shutdown link.", "one row per PR item",
        "Neon public.fact_purchase_requisition, fact_purchase_requisition_v2, dim_pr_type", "Shutdown flag = recorded or inferred shutdown link. Type ZSPR is only partly shutdown driven; inferred links are marked. 40 PRs are CANCELLED. PR system is Simulated - not connected.")
    # ---- POs, GRs ----
    prq = F["pr"][["pr_number","pr_item","material_id","approved_qty","request_date","required_date"]]
    po = F["po"].merge(prq, on=["pr_number", "pr_item"], how="left")
    gr = F["gr"]
    g1 = gr.groupby(["po_number","po_item"]).agg(first_gr_date=("posting_date","min"), last_gr_date=("posting_date","max"),
            received_qty=("received_qty","sum"), rejected_qty=("rejected_qty","sum"), gr_lines=("gr_number","count")).reset_index()
    po = po.merge(g1, on=["po_number","po_item"], how="left")
    po["uom"] = po.material_id.map(uom)
    po["ordered_qty"] = po.approved_qty
    po["open_qty"] = np.where(po.status.isin(["OPEN","OPEN_DELAYED"]), (po.ordered_qty - po.received_qty.fillna(0)).clip(lower=0), 0.0)
    po["po_to_gr_days"] = (pd.to_datetime(po.first_gr_date) - pd.to_datetime(po.po_date)).dt.days
    po["po_value_inr"] = (po.ordered_qty * po.unit_price_inr).round(2)
    po_out = po[["po_number","po_item","pr_number","pr_item","material_id","uom","supplier_id","status","po_date","promised_delivery_date","first_gr_date","last_gr_date",
                 "po_to_gr_days","ordered_qty","received_qty","rejected_qty","open_qty","unit_price_inr","po_value_inr","expedited_flag"]]
    write_table("pos", po_out, "Purchase orders with ordered qty (from PR), receipts, PO-to-GR days and open quantity.", "one row per PO item",
        "Neon public.fact_purchase_order joined to fact_purchase_requisition and fact_goods_receipt", "Ordered qty is the approved PR qty (PO table carries no quantity*). Open qty = ordered - received for OPEN/OPEN_DELAYED.")
    gr2 = gr.merge(po[["po_number","po_item","material_id","supplier_id"]], on=["po_number","po_item"], how="left")
    gr2["uom"] = gr2.material_id.map(uom)
    gr2 = gr2[["gr_number","gr_item","po_number","po_item","material_id","uom","supplier_id","status","posting_date","received_qty","rejected_qty"]]
    write_table("grs", gr2, "Goods receipts.", "one row per GR line", "Neon public.fact_goods_receipt", "PARTIAL receipts have several lines per PO item.")
    check("GR lines in grs = source", len(gr2) == len(gr), str(len(gr2)))
    check("PO items = source", len(po_out) == len(F["po"]), str(len(po_out)))
    # ---- lead times ----
    rec = po[po.po_to_gr_days.notna()]
    lt = rec.groupby(["material_id","supplier_id"]).po_to_gr_days.agg(["count","mean","std","min","max"]).reset_index()
    lt.columns = ["material_id","supplier_id","po_count","mean_days","std_days","min_days","max_days"]
    lt["uom"] = lt.material_id.map(uom)
    lt = lt.merge(m[["material_id","planned_delivery_days"]], on="material_id").rename(columns={"planned_delivery_days": "master_planned_days"})
    lt["mean_days"] = lt.mean_days.round(2); lt["std_days"] = lt.std_days.round(2)
    write_table("lead_times", lt, "Lead time PO-to-first-GR per material and supplier (mean, spread) beside the master planned delivery days.", "material x supplier", "derived from pos.json / grs.json (Neon)",
        "std_days is empty with one PO. Lead time from PO date to first GR; PR-to-PO delay is not included.")
    lm = rec.groupby("material_id").po_to_gr_days.agg(["count","mean","std"]).reset_index()
    check("lead time observations", len(rec) == int(lt.po_count.sum()), "%d POs, %d pairs" % (len(rec), len(lt)))
    # ---- pipeline ----
    op = po[po.status.isin(["OPEN","OPEN_DELAYED"])]
    asof = pd.Timestamp(ASOF)
    pl = op[["po_number","material_id","uom","supplier_id","status","po_date","promised_delivery_date","ordered_qty","received_qty","open_qty"]].copy()
    pl["days_to_promised"] = (pd.to_datetime(pl.promised_delivery_date) - asof).dt.days
    pl["overdue_vs_asof"] = pl.days_to_promised < 0
    write_table("pipeline_open_pos", pl, "Open purchase orders (pipeline) with promised delivery dates at 2025-12-31.", "one row per open PO item", "Neon public.fact_purchase_order, fact_goods_receipt, fact_purchase_requisition",
        "Promised dates come from the PO. Open qty by material is reconciled to snapshot on_order_qty in manifest checks.")
    pm = pl.groupby("material_id").agg(open_po_qty=("open_qty","sum"), open_po_lines=("po_number","count"), next_promised=("promised_delivery_date","min")).reset_index()
    cmp = m[m.has_stock][["material_id","on_order_qty"]].merge(pm, on="material_id", how="left").fillna({"open_po_qty": 0})
    diff = cmp[(cmp.on_order_qty - cmp.open_po_qty).abs() > 0.5]
    check("open PO qty vs snapshot on_order_qty", True, "%d of %d materials differ (info; reported)" % (len(diff), len(cmp)))
    # ---- shutdowns ----
    ev = F["shutdown_event"].sort_values("planned_start_date")
    sc = F["shutdown_sched"].groupby("shutdown_id").agg(scheduled_materials=("material_id","nunique"), scheduled_lines=("material_id","count")).reset_index()
    ev = ev.merge(sc, on="shutdown_id", how="left").drop(columns=["plant_id"])
    ev["duration_days"] = (pd.to_datetime(ev.planned_end_date) - pd.to_datetime(ev.planned_start_date)).dt.days + 1
    ev["fiscal_year"] = ev.planned_start_date.map(fiscal_year)
    write_table("shutdowns", ev, "Shutdown events 2022-2026 (completed and planned).", "one row per shutdown event", "Neon public.dim_shutdown_event, fact_shutdown_schedule", "2026 events are PLANNED; plan dates, not actuals.")
    ss = F["shutdown_sched"].copy(); ss["uom"] = ss.material_id.map(uom)
    write_table("shutdown_schedule", ss, "Planned material requirement per shutdown and equipment.", "shutdown x equipment x material", "Neon public.fact_shutdown_schedule", "required_qty in the material's uom.")
    check("shutdown years 2022-2026", sorted(set(ev.planned_start_date.str[:4])) == ["2022","2023","2024","2025","2026"])
    # ---- seasonality ----
    sm = F["seasonality_monthly"].drop(columns=["plant_id"])
    write_table("seasonality", sm, "Monthly seasonality, trend and expected level factor by material group, 2022-2026 (forecast period flagged).", "month x material group", "Neon public.seasonality_monthly",
        "Index is derived from value consumption 2022-2025; manual overrides below.", {"input": F["seasonality_input"].drop(columns=["plant_id","basis"]).to_dict("records"), "basis": F["seasonality_input"].basis.iloc[0]})
    # ---- maintenance ----
    mo = F["maint_order"].merge(F["equipment"][["equipment_id","equipment_type","criticality"]].rename(columns={"criticality":"equipment_criticality"}), on="equipment_id", how="left")
    write_table("maintenance_orders", mo, "Maintenance orders with equipment type and criticality.", "one row per maintenance order", "Neon public.dim_maintenance_order, dim_equipment", "Backcast periods flagged.")
    mr = F["maint_req"].copy(); mr["uom"] = mr.material_id.map(uom)
    mr = mr.merge(F["maint_order"][["maintenance_order_id","equipment_id","maintenance_type","requirement_date"]], on="maintenance_order_id", how="left")
    write_table("maintenance_requirements", mr, "Planned maintenance material requirement per order (planned_maintenance_qty source).", "one row per order x material", "Neon public.fact_maintenance_requirement", "")
    # ---- projects, rop, budgets, initiatives ----
    pj = F["project"].drop(columns=["plant_id"]).copy(); pj["uom"] = pj.material_id.map(uom)
    write_table("projects", pj, "Project requirements on due dates (kept separate from the run-rate forecast).", "one row per project x material", "Neon public.fact_project_requirement", "Synthetic demo data (data_origin).")
    rp = F["rop"].drop(columns=["plant_id"]).copy(); rp["uom"] = rp.material_id.map(uom)
    write_table("rop_history", rp, "Reorder point change history.", "one row per change", "Neon public.fact_rop_change_history", "Synthetic demo data (data_origin).")
    bd = F["budget"].drop(columns=["plant_id"]).copy(); bd["uom"] = "INR"
    write_table("budgets", bd, "Budget vs actual consumption and PR value (INR) by month, group and type.", "calendar_month x material_group x material_type", "Neon public.budget_consumption_pr", "Months 2024-01..2025-12. Synthetic demo data.")
    ini = F["initiative"].drop(columns=["plant_id"]).copy(); ini["uom"] = "INR"
    write_table("initiatives", ini, "HZL-directed initiatives affecting inventory value (used to net variable pay).", "one row per initiative x material x event", "Neon public.fact_hzl_initiative", "Synthetic demo data; impact in INR.")
    # ---- insurance, obsolete-since ----
    ins = m[m.insurance_spare_flag == "Y"][["material_id","material_description","material_type","uom","criticality","has_stock","available_qty","safety_stock_qty","reorder_point_qty","max_stock_qty","inventory_value_inr","status_rule","rule_class"]].copy()
    ins["stock_at_or_above_ss"] = np.where(ins.has_stock, ins.available_qty >= ins.safety_stock_qty, None)
    write_table("insurance", ins, "Insurance spares (insurance_spare_flag = Y) with stock vs safety stock.", "one row per insurance spare", "Neon public.dim_material, inventory_classification", "3 materials; see stock_at_or_above_ss.")
    ob = m[(m.rule_class == "OBSOLETE") | m.obsolete_since_date.notna()].copy()
    ob["rule_obsolete_since"] = ob.last_issue_261_date.map(lambda x: None if pd.isna(x) else (pd.Timestamp(x) + pd.Timedelta(days=366)).strftime("%Y-%m-%d"))
    ob["source_obsolete_since"] = ob.obsolete_since_date
    ob["since_basis"] = np.where(ob.last_issue_261_date.isna(), "no movement: source date only", "last 261 issue + 366 days (rule*)")
    ob["fiscal_year_rule"] = ob.rule_obsolete_since.map(lambda x: fiscal_year(x) if x else None)
    ob["fiscal_year_source"] = ob.source_obsolete_since.map(lambda x: fiscal_year(x) if pd.notna(x) else None)
    obx = ob[["material_id","material_type","uom","has_stock","rule_class","dim_nm_sm_class","last_issue_261_date","idle_days","source_obsolete_since","rule_obsolete_since","fiscal_year_source","fiscal_year_rule","since_basis","available_qty","inventory_value_inr"]]
    write_table("obsolete_since", obx, "Materials obsolete by rule (idle > 365 days) or flagged with an obsolete-since date, with the date from source and by rule.", "one row per material", "Neon public.dim_material, inventory_classification, fact_material_movement",
        "Rule date = last 261 issue + 366 days*. Where source and rule dates differ both are shown. No-stock codes are kept, valued 0.")
    return
