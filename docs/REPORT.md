# T1 Data report (HZL_DEMO_01, ZSPR/ZSPN)

- Source: Neon neondb.public via Context Flow, fresh syncs 2026-12-12 (ids in docs/DATA_SQL.md). As-of 2025-12-31.
- 26 JSON files + SCHEMA.md (v5) + manifest.json in public/data (7.6 MB). 0 failed checks.
- Materials 97 (ZSPR 58, ZSPN 39); 92 with stock; 5 no-stock codes (HZL1900001-5) kept, marked, excluded from totals.
- Inventory value 17,602,718,966 INR; equals KPI GROSS_INVENTORY_VALUE_INR for 2025-12; available qty equals snapshot closing for all 92.
- Consumption daily: 134,412 rows (92 x 1,461 days); net 261-262 total 38,138,528 = source.
- Rules vs flags: class mismatches 0; status mismatches 0 (source UNDERSTOCK/CRITICAL_SHORTAGE split kept*); dim class vs rule: 5 (the no-stock codes).
- Open PO qty vs snapshot on_order: 1 of 92 materials differs (see manifest checks).
- Assumed (*): refresh 06:00 IST daily; PO ordered qty = approved PR qty; obsolete-since by rule = last 261 issue + 366 days; stock value history uses current unit cost; category map and PR type descriptions are proposals.
- Not published: test_case_labels (scoring only), SQL, raw downloads, credentials. PR, mail, push, HZL environment: Simulated - not connected.
- Left for T2-T4: forecast, insights, KPI scoring, dashboard, OPERATIONS.md, DASHBOARD_PLAN.md.
