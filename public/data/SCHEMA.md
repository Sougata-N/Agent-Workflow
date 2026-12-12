# public/data SCHEMA (v5)

Source: Neon `neondb.public` through Context Flow (fresh syncs on 2026-12-12). Plant HZL_DEMO_01 only, material types ZSPR and ZSPN, no all-plants rows. Data as of **2025-12-31** (latest month-end in Neon).  
Every file is `{file, asOf, columns[], rows[][]}` (compact JSON, dates YYYY-MM-DD, missing = null) except `dims.json` (object of lists) and `manifest.json`.
Quantity rows carry `uom` (EA, L, SET); quantities are never added across uoms. Value is INR. `*` = assumed, HZL to confirm. PR, mail, push and the HZL environment: **Simulated - not connected**.

## Rules applied
- Idle-day bands from the last 261 issue to the as-of date: Active 0-90, SM 91-180, NM 181-365, Obsolete >365*. Rules beat source flags; mismatches are in `materials.json` (`class_mismatch`, `status_mismatch`, `dim_class_mismatch`).
- Overstock: available > 1.5 x max stock. Excess = available - max, overstock items only. Understock/critical shortage split follows the source flag* (no documented split rule).
- FY April-March; halves Apr-Sep (H1) and Oct-Mar (H2). Net consumption = 261 issues - 262 returns, daily, 0 when none.
- 5 material codes (HZL1900001-5) have no stock row: kept in `materials.json` (has_stock=false, in_totals=false), excluded from all totals.
- Neon `test_case_labels` (71 rows) is for scoring only and is not published.

## Files

| file | rows | purpose |
|---|---|---|
| materials.json | 97 | Material master and as-of stock position with rule-based idle-day class and stock status (flags kept beside the rules; mismatches marked). |
| inventory_summary.json | 64 | As-of 2025-12-31 stock summary: quantity per uom (never added across uoms), INR value and overstock excess (above max, overstock items only). |
| stock_wh.json | 92 | Stock by warehouse (storage location) at 2025-12-31 per material, with uom. |
| stock_history.json | 4416 | Month-end stock history 2022-01 to 2025-12. |
| kpis.json | 1046 | Monthly KPI series for HZL_DEMO_01 as provided by Neon (simulated POC figures). |
| reorder.json | 63 | Source reorder recommendations at 2025-12-31 (qty to max, MOQ and multiple applied by source) with the rule class and status beside them. |
| plan_vs_actual.json | 687 | Business plan vs actual PO and GR value by month, group and type (Variance = Plan - PO; positive = under plan). |
| consumption_daily.json | 134412 | Daily net consumption (movement 261 issues minus 262 returns) per material, dense calendar, 0 when none. |
| dims.json | 128 | Reference dimensions: plant, warehouses, PR types (with shutdown flag), suppliers, criticality, groups, fiscal calendar, equipment, idle bands and stock rules. |
| categories.json | 12 | Proposed business categories per material group (category > group > type hierarchy). |
| prs.json | 1978 | Purchase requisitions 2022-01..2025-12 for ZSPR/ZSPN at HZL_DEMO_01: type, status, dates and shutdown link. |
| pos.json | 1938 | Purchase orders with ordered qty (from PR), receipts, PO-to-GR days and open quantity. |
| grs.json | 1986 | Goods receipts. |
| lead_times.json | 770 | Lead time PO-to-first-GR per material and supplier (mean, spread) beside the master planned delivery days. |
| pipeline_open_pos.json | 52 | Open purchase orders (pipeline) with promised delivery dates at 2025-12-31. |
| shutdowns.json | 10 | Shutdown events 2022-2026 (completed and planned). |
| shutdown_schedule.json | 172 | Planned material requirement per shutdown and equipment. |
| seasonality.json | 720 | Monthly seasonality, trend and expected level factor by material group, 2022-2026 (forecast period flagged). |
| maintenance_orders.json | 983 | Maintenance orders with equipment type and criticality. |
| maintenance_requirements.json | 1498 | Planned maintenance material requirement per order (planned_maintenance_qty source). |
| projects.json | 12 | Project requirements on due dates (kept separate from the run-rate forecast). |
| rop_history.json | 151 | Reorder point change history. |
| budgets.json | 572 | Budget vs actual consumption and PR value (INR) by month, group and type. |
| initiatives.json | 9 | HZL-directed initiatives affecting inventory value (used to net variable pay). |
| insurance.json | 3 | Insurance spares (insurance_spare_flag = Y) with stock vs safety stock. |
| obsolete_since.json | 12 | Materials obsolete by rule (idle > 365 days) or flagged with an obsolete-since date, with the date from source and by rule. |

### materials.json
- Purpose: Material master and as-of stock position with rule-based idle-day class and stock status (flags kept beside the rules; mismatches marked).
- Grain: one row per material (ZSPR/ZSPN), plant HZL_DEMO_01
- Rows: 97
- Source tables: Neon public.dim_material, inventory_classification, material_plant_classification, ref_material_group, fact_inventory_snapshot parts, fact_material_movement parts
- Caveats: 5 codes have no stock row (has_stock=false, in_totals=false) and are excluded from every total. Idle days are computed from the last 261 issue to 2025-12-31. dim_* class and *_all_plants fields describe all plants and are not used for HZL_DEMO_01 totals. Max/SS/ROP are plant values.
- Fields: `plant_id` (string), `material_id` (string), `material_description` (string), `material_type` (string), `material_group` (string), `material_subgroup` (string), `uom` (string), `unit_cost_inr` (number), `criticality` (string), `abc_class` (string), `xyz_class` (string), `insurance_spare_flag` (string), `shutdown_material_flag` (string), `shutdown_material_flag_plant` (string), `repairable_flag` (string), `shelf_life_days` (number), `min_order_qty` (number), `order_multiple` (number), `planned_delivery_days` (number), `first_use_date` (string), `material_created_date` (string), `has_stock` (string), `in_totals` (string), `warehouse` (string), `available_qty` (number), `blocked_qty` (number), `quality_inspection_qty` (number), `reserved_qty` (number), `in_transit_qty` (number), `on_order_qty` (number), `inventory_value_inr` (number), `safety_stock_qty` (number), `reorder_point_qty` (number), `max_stock_qty` (number), `trailing_12m_demand_qty` (number), `t12m_net_qty_calc` (number), `doh_source` (number), `doh_calc` (number), `last_issue_261_date` (string), `idle_days` (number), `rule_class` (string), `flag_class` (string), `dim_class` (string), `class_mismatch` (string), `dim_class_mismatch` (string), `status_rule` (string), `flag_status` (string), `status_mismatch` (string), `overstock_rule` (string), `excess_qty` (number), `excess_value_inr` (number), `status_reason` (string), `classification_reason` (string), `forecast_method` (string), `plant_demand_class` (string), `dim_demand_class` (string), `obsolete_since_date_source` (string)

### inventory_summary.json
- Purpose: As-of 2025-12-31 stock summary: quantity per uom (never added across uoms), INR value and overstock excess (above max, overstock items only).
- Grain: dimension x key x uom
- Rows: 64
- Source tables: derived from materials.json (Neon via Context Flow)
- Caveats: Only the 92 materials with stock are summed. Value is INR and may be added across uoms; quantity may not.
- Fields: `dimension` (string), `key` (string), `uom` (string), `materials` (number), `available_qty` (number), `inventory_value_inr` (number), `overstock_items` (number), `excess_qty` (number), `excess_value_inr` (number)

### stock_wh.json
- Purpose: Stock by warehouse (storage location) at 2025-12-31 per material, with uom.
- Grain: one row per material in its warehouse
- Rows: 92
- Source tables: Neon public.inventory_classification, fact_inventory_snapshot parts
- Caveats: Each material sits in one storage location in the source.
- Fields: `material_id` (string), `material_type` (string), `warehouse` (string), `uom` (string), `available_qty` (number), `blocked_qty` (number), `quality_inspection_qty` (number), `reserved_qty` (number), `in_transit_qty` (number), `on_order_qty` (number), `inventory_value_inr` (number)

### stock_history.json
- Purpose: Month-end stock history 2022-01 to 2025-12.
- Grain: month-end x material
- Rows: 4416
- Source tables: Neon public.fact_inventory_snapshot_part_001..004
- Caveats: closing_value_inr = closing_qty x current unit_cost_inr (assumed constant*). demand_qty is the source monthly demand.
- Fields: `snapshot_date` (string), `material_id` (string), `warehouse` (string), `uom` (string), `closing_qty` (number), `blocked_qty` (number), `quality_inspection_qty` (number), `reserved_qty` (number), `in_transit_qty` (number), `on_order_qty` (number), `demand_qty` (number), `closing_value_inr` (number)

### kpis.json
- Purpose: Monthly KPI series for HZL_DEMO_01 as provided by Neon (simulated POC figures).
- Grain: kpi_code x month-end
- Rows: 1046
- Source tables: Neon public.inventory_kpi_monthly
- Caveats: Simulated demo figures. Source KPI rows are not split by material type; reconcile with inventory_summary before use. 11 codes run 48 months, 14 codes 37 months.
- Fields: `snapshot_date` (string), `posting_month` (string), `fiscal_year` (string), `fiscal_month` (number), `kpi_code` (string), `kpi_value` (number), `kpi_uom` (string), `scenario_label` (string)

### reorder.json
- Purpose: Source reorder recommendations at 2025-12-31 (qty to max, MOQ and multiple applied by source) with the rule class and status beside them.
- Grain: one row per recommended material
- Rows: 63
- Source tables: Neon public.reorder_recommendation
- Caveats: Source recommendations; T3 recomputes timing from stock plus pipeline. Rows for non-active or overstock items are kept and visible through rule_class/status_rule.
- Fields: `priority` (string), `as_of_date` (string), `data_origin` (string), `material_id` (string), `open_po_qty` (number), `open_pr_qty` (number), `shutdown_id` (string), `available_qty` (number), `max_stock_qty` (number), `min_order_qty` (number), `order_multiple` (number), `recommended_qty` (number), `safety_stock_qty` (number), `recommendation_id` (string), `reorder_point_qty` (number), `estimated_value_inr` (number), `recommended_pr_date` (string), `source_posting_date` (null), `recommendation_reason` (string), `shutdown_material_flag` (string), `uom` (string), `rule_class` (string), `status_rule` (string), `criticality` (string)

### plan_vs_actual.json
- Purpose: Business plan vs actual PO and GR value by month, group and type (Variance = Plan - PO; positive = under plan).
- Grain: calendar_month x material_group x material_type x shutdown_driven
- Rows: 687
- Source tables: Neon public.business_plan_vs_actual
- Caveats: Values in INR. variance_inr/variance_pct are the source columns; variance_plan_minus_po_inr is recomputed.
- Fields: `variance_inr` (number), `variance_pct` (number), `material_type` (string), `calendar_month` (string), `material_group` (string), `plan_value_inr` (number), `shutdown_driven` (string), `actual_gr_value_inr` (number), `actual_po_value_inr` (number), `manual_override_inr` (null), `plan_basis_value_inr` (number), `variance_plan_minus_po_inr` (number), `uom` (string)

### consumption_daily.json
- Purpose: Daily net consumption (movement 261 issues minus 262 returns) per material, dense calendar, 0 when none.
- Grain: day x material (92 materials with movements, 2022-01-01..2025-12-31)
- Rows: 134412
- Source tables: Neon public.fact_material_movement_part_001..003
- Caveats: 5 materials without any movement are not listed (see materials.json). Net can be negative on days with only returns.
- Fields: `posting_date` (string), `material_id` (string), `uom` (string), `net_qty` (number), `issue_261_qty` (number), `return_262_qty` (number)

### dims.json
- Purpose: Reference dimensions: plant, warehouses, PR types (with shutdown flag), suppliers, criticality, groups, fiscal calendar, equipment, idle bands and stock rules.
- Grain: one object, several small lists
- Rows: 128
- Source tables: Neon public.dim_plant, dim_storage_location, dim_pr_type, dim_supplier, ref_criticality, ref_material_group, ref_fiscal_month, dim_equipment
- Caveats: Only HZL_DEMO_01 rows. Material type labels are proposed*.

### categories.json
- Purpose: Proposed business categories per material group (category > group > type hierarchy).
- Grain: one row per material group
- Rows: 12
- Source tables: Neon public.category_map
- Caveats: Proposed mapping, not confirmed by HZL*.
- Fields: `material_group` (string), `business_category` (string), `status` (string), `source_status` (string)

### prs.json
- Purpose: Purchase requisitions 2022-01..2025-12 for ZSPR/ZSPN at HZL_DEMO_01: type, status, dates and shutdown link.
- Grain: one row per PR item
- Rows: 1978
- Source tables: Neon public.fact_purchase_requisition, fact_purchase_requisition_v2, dim_pr_type
- Caveats: Shutdown flag = recorded or inferred shutdown link. Type ZSPR is only partly shutdown driven; inferred links are marked. 40 PRs are CANCELLED. PR system is Simulated - not connected.
- Fields: `pr_number` (string), `pr_item` (string), `material_id` (string), `uom` (string), `pr_type` (string), `type_shutdown_driven` (string), `status` (string), `priority` (string), `request_date` (string), `approval_date` (string), `required_date` (string), `requested_qty` (number), `approved_qty` (number), `shutdown_id` (string), `shutdown_id_inferred` (string), `shutdown_link` (string), `shutdown_link_basis` (string), `shutdown_flag` (string), `stock_plus_on_order_qty` (number), `reorder_point_at_request` (number)

### pos.json
- Purpose: Purchase orders with ordered qty (from PR), receipts, PO-to-GR days and open quantity.
- Grain: one row per PO item
- Rows: 1938
- Source tables: Neon public.fact_purchase_order joined to fact_purchase_requisition and fact_goods_receipt
- Caveats: Ordered qty is the approved PR qty (PO table carries no quantity*). Open qty = ordered - received for OPEN/OPEN_DELAYED.
- Fields: `po_number` (string), `po_item` (string), `pr_number` (string), `pr_item` (string), `material_id` (string), `uom` (string), `supplier_id` (string), `status` (string), `po_date` (string), `promised_delivery_date` (string), `first_gr_date` (string), `last_gr_date` (string), `po_to_gr_days` (number), `ordered_qty` (number), `received_qty` (number), `rejected_qty` (number), `open_qty` (number), `unit_price_inr` (number), `po_value_inr` (number), `expedited_flag` (string)

### grs.json
- Purpose: Goods receipts.
- Grain: one row per GR line
- Rows: 1986
- Source tables: Neon public.fact_goods_receipt
- Caveats: PARTIAL receipts have several lines per PO item.
- Fields: `gr_number` (string), `gr_item` (string), `po_number` (string), `po_item` (string), `material_id` (string), `uom` (string), `supplier_id` (string), `status` (string), `posting_date` (string), `received_qty` (number), `rejected_qty` (number)

### lead_times.json
- Purpose: Lead time PO-to-first-GR per material and supplier (mean, spread) beside the master planned delivery days.
- Grain: material x supplier
- Rows: 770
- Source tables: derived from pos.json / grs.json (Neon)
- Caveats: std_days is empty with one PO. Lead time from PO date to first GR; PR-to-PO delay is not included.
- Fields: `material_id` (string), `supplier_id` (string), `po_count` (number), `mean_days` (number), `std_days` (number), `min_days` (number), `max_days` (number), `uom` (string), `master_planned_days` (number)

### pipeline_open_pos.json
- Purpose: Open purchase orders (pipeline) with promised delivery dates at 2025-12-31.
- Grain: one row per open PO item
- Rows: 52
- Source tables: Neon public.fact_purchase_order, fact_goods_receipt, fact_purchase_requisition
- Caveats: Promised dates come from the PO. Open qty by material is reconciled to snapshot on_order_qty in manifest checks.
- Fields: `po_number` (string), `material_id` (string), `uom` (string), `supplier_id` (string), `status` (string), `po_date` (string), `promised_delivery_date` (string), `ordered_qty` (number), `received_qty` (null), `open_qty` (number), `days_to_promised` (number), `overdue_vs_asof` (string)

### shutdowns.json
- Purpose: Shutdown events 2022-2026 (completed and planned).
- Grain: one row per shutdown event
- Rows: 10
- Source tables: Neon public.dim_shutdown_event, fact_shutdown_schedule
- Caveats: 2026 events are PLANNED; plan dates, not actuals.
- Fields: `status` (string), `shutdown_id` (string), `planned_end_date` (string), `is_backcast_period` (string), `planned_start_date` (string), `scheduled_materials` (number), `scheduled_lines` (number), `duration_days` (number), `fiscal_year` (string)

### shutdown_schedule.json
- Purpose: Planned material requirement per shutdown and equipment.
- Grain: shutdown x equipment x material
- Rows: 172
- Source tables: Neon public.fact_shutdown_schedule
- Caveats: required_qty in the material's uom.
- Fields: `material_id` (string), `shutdown_id` (string), `equipment_id` (string), `required_qty` (number), `uom` (string)

### seasonality.json
- Purpose: Monthly seasonality, trend and expected level factor by material group, 2022-2026 (forecast period flagged).
- Grain: month x material group
- Rows: 720
- Source tables: Neon public.seasonality_monthly
- Caveats: Index is derived from value consumption 2022-2025; manual overrides below.
- Fields: `trend_factor` (number), `season_factor` (number), `calendar_month` (string), `material_group` (string), `calendar_month_no` (number), `is_forecast_period` (string), `expected_level_factor` (number)

### maintenance_orders.json
- Purpose: Maintenance orders with equipment type and criticality.
- Grain: one row per maintenance order
- Rows: 983
- Source tables: Neon public.dim_maintenance_order, dim_equipment
- Caveats: Backcast periods flagged.
- Fields: `priority` (string), `equipment_id` (string), `maintenance_type` (string), `planned_end_date` (string), `requirement_date` (string), `is_backcast_period` (string), `planned_start_date` (string), `maintenance_order_id` (string), `equipment_type` (string), `equipment_criticality` (string)

### maintenance_requirements.json
- Purpose: Planned maintenance material requirement per order (planned_maintenance_qty source).
- Grain: one row per order x material
- Rows: 1498
- Source tables: Neon public.fact_maintenance_requirement
- Fields: `status` (string), `pr_type` (string), `material_id` (string), `required_qty` (number), `planned_month` (string), `maintenance_order_id` (string), `uom` (string), `equipment_id` (string), `maintenance_type` (string), `requirement_date` (string)

### projects.json
- Purpose: Project requirements on due dates (kept separate from the run-rate forecast).
- Grain: one row per project x material
- Rows: 12
- Source tables: Neon public.fact_project_requirement
- Caveats: Synthetic demo data (data_origin).
- Fields: `project_id` (string), `data_origin` (string), `material_id` (string), `project_name` (string), `required_qty` (number), `required_date` (string), `uom` (string)

### rop_history.json
- Purpose: Reorder point change history.
- Grain: one row per change
- Rows: 151
- Source tables: Neon public.fact_rop_change_history
- Caveats: Synthetic demo data (data_origin).
- Fields: `mrp_type` (string), `change_date` (string), `data_origin` (string), `material_id` (string), `change_reason` (string), `lead_time_days` (number), `new_reorder_point_qty` (number), `old_reorder_point_qty` (number), `avg_daily_demand_at_change` (number), `uom` (string)

### budgets.json
- Purpose: Budget vs actual consumption and PR value (INR) by month, group and type.
- Grain: calendar_month x material_group x material_type
- Rows: 572
- Source tables: Neon public.budget_consumption_pr
- Caveats: Months 2024-01..2025-12. Synthetic demo data.
- Fields: `data_origin` (string), `actual_pr_inr` (number), `material_type` (string), `pr_budget_inr` (number), `calendar_month` (string), `material_group` (string), `actual_consumption_inr` (number), `consumption_budget_inr` (number), `uom` (string)

### initiatives.json
- Purpose: HZL-directed initiatives affecting inventory value (used to net variable pay).
- Grain: one row per initiative x material x event
- Rows: 9
- Source tables: Neon public.fact_hzl_initiative
- Caveats: Synthetic demo data; impact in INR.
- Fields: `effect` (string), `data_origin` (string), `material_id` (string), `initiative_id` (string), `effective_date` (string), `initiative_name` (string), `inventory_value_impact_inr` (number), `uom` (string)

### insurance.json
- Purpose: Insurance spares (insurance_spare_flag = Y) with stock vs safety stock.
- Grain: one row per insurance spare
- Rows: 3
- Source tables: Neon public.dim_material, inventory_classification
- Caveats: 3 materials; see stock_at_or_above_ss.
- Fields: `material_id` (string), `material_description` (string), `material_type` (string), `uom` (string), `criticality` (string), `has_stock` (string), `available_qty` (number), `safety_stock_qty` (number), `reorder_point_qty` (number), `max_stock_qty` (number), `inventory_value_inr` (number), `status_rule` (string), `rule_class` (string), `stock_at_or_above_ss` (string)

### obsolete_since.json
- Purpose: Materials obsolete by rule (idle > 365 days) or flagged with an obsolete-since date, with the date from source and by rule.
- Grain: one row per material
- Rows: 12
- Source tables: Neon public.dim_material, inventory_classification, fact_material_movement
- Caveats: Rule date = last 261 issue + 366 days*. Where source and rule dates differ both are shown. No-stock codes are kept, valued 0.
- Fields: `material_id` (string), `material_type` (string), `uom` (string), `has_stock` (string), `rule_class` (string), `dim_nm_sm_class` (string), `last_issue_261_date` (string), `idle_days` (number), `source_obsolete_since` (string), `rule_obsolete_since` (string), `fiscal_year_source` (string), `fiscal_year_rule` (string), `since_basis` (string), `available_qty` (number), `inventory_value_inr` (number)

## Known mismatches (rules vs flags)
```
{"flag_vs_rule_class": 0, "flag_vs_rule_status": 0, "dim_class_vs_rule_class": 5, "available_vs_snapshot_closing_diff_lines": 0}
```
`dim_class_vs_rule_class` = 5 are the no-stock codes (no movement, so no rule class). `available_vs_snapshot_closing_diff_lines` = 0.
