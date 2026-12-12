# Data SQL and sync ids (not served)

Source: Neon `neondb.public` via Context Flow, integration `happy-path` (id 6b1d7dcef624f0875def4754). Read-only SELECT/WITH statements, tested with query_preview before sync. Run 2026-12-12. The full statement text is stored on each sync record in Context Flow (sync id below).

| dataset | sync id | asset id | rows |
|---|---|---|---|
| consumption-daily-20261212-1741 | 817c97dd-2bd5-4335-b778-6316e06b6570 | 6b1d870718d083fc09824bdc | 118,951 |
| materials-20261212-1743 | 4302cd07-8d00-4f43-9ae6-18fe438840c4 | 6b1d875918d083fc09824bdd | 97 |
| facts-bundle-20261212-1745 | e1e55fb7-1382-4869-8547-c5e93bf8487c | 6b1d87cd18d083fc09824bde | 16,519 |

## consumption-daily (grain: posting_date x material, net 261-262)
```sql
select m.posting_date::text as posting_date, m.material_id, sum(case when m.movement_type=261 then m.quantity else -m.quantity end) as net_qty, sum(case when m.movement_type=261 then m.quantity else 0 end) as issue_261_qty, sum(case when m.movement_type=262 then m.quantity else 0 end) as return_262_qty from (select posting_date, material_id, plant_id, movement_type, quantity from public.fact_material_movement_part_001 union all select posting_date, material_id, plant_id, movement_type, quantity from public.fact_material_movement_part_002 union all select posting_date, material_id, plant_id, movement_type, quantity from public.fact_material_movement_part_003) m join public.dim_material d on d.material_id=m.material_id where m.plant_id='HZL_DEMO_01' and d.material_type in ('ZSPR','ZSPN') and m.movement_type in (261,262) group by m.posting_date, m.material_id order by 1,2
```

## materials (grain: material; plant HZL_DEMO_01 position at 2025-12-31)
dim_material (ZSPR/ZSPN) left-joined to ref_material_group (uom), inventory_classification and material_plant_classification (plant HZL_DEMO_01) and the 2025-12-31 row of the four fact_inventory_snapshot parts (UNION ALL).

## facts-bundle (grain: one row per source record, tagged by `ds`)
UNION ALL of `to_jsonb(row)::text` payloads filtered to plant HZL_DEMO_01 and ZSPR/ZSPN materials, no all-plants rows: dim_plant, dim_storage_location, dim_pr_type, dim_supplier, ref_criticality, ref_material_group, category_map, ref_fiscal_month, dim_equipment, dim_maintenance_order, fact_maintenance_requirement, dim_shutdown_event, fact_shutdown_schedule, seasonality_input, seasonality_monthly, fact_rop_change_history, fact_project_requirement, fact_hzl_initiative, budget_consumption_pr, business_plan_vs_actual, reorder_recommendation, inventory_kpi_monthly (audit columns removed), fact_purchase_requisition (+ _v2 inferred shutdown), fact_purchase_order and fact_goods_receipt joined to those PRs, fact_inventory_snapshot parts 001-004.

## Source existence checks (query_preview, 2026-12-12)
data_dictionary 411 rows; test_case_labels 71 (scoring only, never downloaded or published); fact_project_requirement 24; fact_rop_change_history 290; budget_consumption_pr 1,144; fact_hzl_initiative 18; dim_material has obsolete_since_date and insurance_spare_flag; classes ACTIVE, NM, SM, OBSOLETE all present.
