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

---
# T2 Data-FORECAST report (HZL_DEMO_01, ZSPR/ZSPN)

## Experiment (Context Flow)
- Experiment `6b1d8c65f624f0875def47cb` (hzl-demand-daily-20261212): time_series, predictionLength 365, preset fast, primary metric RMSE, engine onprem, 76 series, 111,036 rows (2022-01-01..2025-12-31), status succeeded. Best model **WeightedEnsemble** validation RMSE 66.10 (Theta 67.54, ETS 68.15, SeasonalNaive 76.96, DirectTabular 96.82, Naive 100.48, Croston 579.38, RecursiveTabular 1209.64).
- **Covariates used: yes** - material_type, shutdown_day, planned_maintenance_qty, season_index, all four as knownCovariateColumns; trained on past shutdowns (2022-2025), future values passed for 2026 (planned shutdowns SD0049 20 Mar-3 Apr, SD0050 16-23 Sep). Feature importance: planned_maintenance_qty 649, shutdown_day 61, season_index 1.8, material_type 0.
- Forecast asset `6b1d8d91f624f0875def47d7`: 27,740 rows = 76 series x 365 days, 2026-01-01..2026-12-31, directly after history. No retraining in this run.

## Classification (training period only; spikes kept)
- Backtest (2022-2024): {'steady': 51, 'intermittent': 10, 'declining': 9, 'variable': 6}; forecast (2022-2025): {'steady': 47, 'declining': 10, 'intermittent': 10, 'variable': 9}.
- Obsolete (12), NM (4) and no-movement (5) materials: baseline 0 plus planned maintenance requirements, reason on every row, all 21 still listed in forecast.json.

## Backtest 2025 (BACKTEST: model trained to 2024-12-31)
| Demand type | n series | Model WAPE | Naive | Seasonal naive (365) | Best baseline | Chosen method |
|---|---|---|---|---|---|---|
| declining | 9 | 0.460 (mo 0.423) | 0.461 | 0.661 | croston_sba 0.401 (mo 0.358) | **croston_sba** (daily_wape) |
| intermittent | 10 | 0.174 (mo 0.120) | 0.961 | 0.771 | base_plus_pm 0.005 (mo 0.002) | **base_plus_pm** (monthly_wape) |
| steady | 51 | 0.128 (mo 0.069) | 0.206 | 0.188 | base_plus_pm 0.132 (mo 0.085) | **model** (daily_wape) |
| variable | 6 | 0.102 (mo 0.066) | 0.409 | 0.284 | snaive7 0.152 (mo 0.115) | **model** (daily_wape) |

- Overall (indicative only, mixed uoms*): model WAPE 0.1456, MAE 47.54, bias -0.0386; naive 0.3192; seasonal naive 0.2827; chosen-per-type 0.1237 (MAE 40.41, bias -0.0236). No single RMSE is headlined; per-type above.
- WAPE by horizon (model / naive / seasonal naive 365): 90d 0.129/0.370/0.355; 180d 0.126/0.316/0.293; 365d 0.146/0.319/0.283. By-type horizons, material, group, XYZ and class are in forecast_backtest.json.
- XYZ model WAPE: X 0.115, Y 0.217, Z 0.251 (naive 0.195/0.408/0.945).
- Shutdown days: model WAPE 1.051 vs naive 5.966 (non-shutdown 0.137); base+planned-maintenance 0.120 - shutdown-day quantities are small, so WAPE on them is large and noisy.
- Intermittent: the model's monthly WAPE 0.120 loses to base daily rate + planned_maintenance_qty (0.002), which is used; Croston/SBA is far worse (0.496) because issues fall on planned maintenance days. Declining: model loses to Croston/SBA (daily WAPE 0.401 vs 0.460) - used, noting bias +0.25 (over-forecast, conservative for stock).

## P10-P90 band
- Native coverage by type {'declining': 0.8426, 'intermittent': 0.9795, 'steady': 0.9364, 'variable': 0.9995} (overall 0.936) - outside 75-85% for steady, variable and intermittent. Rebuilt from backtest errors per demand type (scaled by series level): after {'declining': 0.8085, 'intermittent': 0.8107, 'steady': 0.7999, 'variable': 0.8} (overall 0.8024). In-sample on 2025; honest Jan-Jun-calibrated / Jul-Dec-tested coverage: declining 0.4438, intermittent 0.8114, steady 0.7672, variable 0.8007 (declining remains uncertain).

## Oct-Dec 2025 correction (prior data only, repeatable: scripts/t2_backtest.py -> t2_build.py)
Rule*: if month m-1 deviation |actual/original-1| > 20%, month m is scaled by actual(m-1)/original(m-1). Evaluated per series and month.
- All: 30 corrections of 228 series-months; WAPE 0.103 -> 0.061; gain 99,037 units; improved 28, worse 2.
- By month (WAPE orig -> adjusted): 2025-10 0.101->0.064; 2025-11 0.106->0.063; 2025-12 0.102->0.058. By type: declining 1.074->0.099; intermittent 0.003->0.003; steady 0.087->0.067; variable 0.080->0.082 (variable: 1 correction, slight loss).
- 2026: original and adjusted published. Only January can be corrected now (Dec-2025 actuals): 11 series corrected, listed in forecast_adjustment.json; Feb-Dec factors are 1 until actuals arrive. Adjusted feeds requirement_forecast (and the T3 inventory forecast and PRs).

## Requirement forecast (97 materials, INR)
| To | Gross INR Cr | Net INR Cr |
|---|---|---|
| 2026-03-31 | 1,148.1 | 386.7 |
| 2026-06-30 | 2,408.3 | 1,356.4 |
| 2026-12-31 | 5,006.4 | 3,609.4 |

- Gross = adjusted forecast (planned maintenance inside it, not added again) + project requirements on due dates (12 lines, 51,739 units by 31 Dec); net = max(0, gross + SS - stock - open PO due). SS = z 1.65* x sqrt(LT x sd^2 + mean^2 x sd_LT^2) from PO-to-GR lead-time mean/spread.
- PR timing at 31 Dec horizon: Raise now 31, dated PR 30, none needed 36 materials. Stock is as of 2025-12-31 and open POs at promised date, so large net requirement reflects the 12-month horizon.

## Caveats / assumptions*
- 20% correction threshold, z=1.65, 'moving' = a 261 issue in last 180 days. Overall WAPE mixes uoms (EA/L/SET) - use per-type/material. Recalibrated band coverage is in-sample. Context Flow's own quantile band was wider than 80% for most types.
- PR, mail, push, HZL environment: Simulated - not connected. test_case_labels not used.

---
# T3 Data-INSIGHTS report (HZL_DEMO_01, ZSPR/ZSPN)

Source: published T1/T2 data + the 2026 adjusted forecast, Neon via Context Flow. As-of 2025-12-31. 17 insight files added to public/data (manifest v7, 49 files, 52 checks all ok). Labels (scoring/test_case_labels.json, 71 rows) used only to score areas 3/4/10 and never published. Rule-based results and predictions are kept separate (basis column on alerts). Built by scripts/t3_build.py; validated by scripts/t3_validate.py; 185 pytest tests pass, 21 skipped.

## Headline figures
- **Area 1 month-end inventory forecast (opening+receipts-forecast, min 0):** Jan 1,673 Cr, Feb 1,592 Cr, Mar 1,438 Cr. Backtest on Oct-Dec 2025 holdout abs value error 0.16%/0.60%/0.64% (< 1%) -> KPI 6 inventory-accuracy 99.5%.
- **Area 2 stock status:** flagged items with reasons - 10 understock, 1 critical shortage, 6 overstock, plus DOH>180.
- **Area 3 SM/NM/obsolete value:** SM 91.2 Cr (5), NM 71.7 Cr (4), Obsolete 280.8 Cr (12). Obsolescence conversion (newly-obsolete value) by FY in the conversion block (FY of rule obsolete-since date*).
- **Area 4 predicted SM/NM (3/6/12m):** 7 rows from the adjusted forecast (declining demand type + projected idle). Backtest to 31 Dec 2025 recall 1.0 at every horizon; precision 1.0 at 3m, falling at 6m/12m because the conservative run-rate backtest over-flags - the production predictor uses the forecast and is more selective.
- **Area 5 PR advice:** 59 active non-overstock items - ROP-hit date, qty to max (MOQ/multiple), Raise now + days overdue at/below ROP, shutdown and PR type.
- **Area 6 criticality:** H/M/L score from material criticality, stockout risk, cover vs lead time, shutdown (weights 0.4/0.25/0.2/0.15*).
- **Area 7 alerts:** over/understock, SM/NM, predicted SM/NM, PR timing, overdue PR/PO - severity, owner, action, Rule or Prediction.
- **Area 8 MRP:** Eligible if used >=9/12 months and active, else Manual; months and H2-vs-H1 2025 trend.
- **Area 9 ROP review:** suggested ROP/SS (avg daily demand x lead time + SS) vs current, flagged >10%, with change count.
- **Area 10 duplicates:** 21 candidate pairs within group by normalised text (threshold 0.80*), all Needs review; 5/5 labelled duplicates found.
- **Area 11 savings:** avoided order value 22.7 Cr vs a naive order-to-max baseline, 8%/yr holding 1.82 Cr, 6 fewer PRs.
- **Area 12 opportunity:** 712 Cr (40.5% of inventory) = excess + SM/NM/obsolete counted once; vs 10% target; WC release phased 30/60/100%*; editable target.
- **Area 13 budget vs actual:** CY2024/CY2025 by month, quarter, CYTD across category>group>type; consumption/PR from budgets, PO/GR from plan_vs_actual; top CYTD variances explained. Warehouse N/A in these sources.
- **Area 14 KPIs 1-13:** baseline/target/actual/status/period; 1-3 baseline = lowest prior-FY month-end, 4 = past-FY avg, 5-11 N/A. KPIs 1-4 by warehouse/type/group/criticality; month/quarter history.
- **Area 15 now vs baseline:** inventory, stock-outs, SM/NM/obsolete value vs lowest prior-FY month-end; accuracy and %PR-per-advice this run.
- **Area 16 variable pay (illustrative):** NOM did not fall (DOH 116.5 vs prior-FY avg 107.6, cut -8.84) and SMI rose (+98% QoQ); both must fall, so pay = 0. Slabs/bands and Cr x 8% x rate applied; net of listed initiatives.
- **Area 17 POC + label scores:** items 1 and 4 measurable (inventory accuracy 99.5%, predicted SM/NM backtest); items 2/5/8/understock list the HZL inputs needed for Oct-Dec 2025 actual comparison. Label scores (found/missed/false alarms): SM 5/0/0, NM 4/0/0, Obsolete 12/0/0, predicted-declining 4/0/1, duplicates 5/0/16 (16 are extra review candidates, not errors).

## Forecast caveats carried from the T2 QA (insight_forecast_caveats.json)
Both findings from the T2 verification are measured here from the published data; neither is a re-forecast.

**A - intermittent 2026 planned-maintenance coverage (medium-high).** The 2025 holdout's `planned_maintenance_qty` comes from **COMPLETED** maintenance orders (294 rows, 1,015,955 units) and is therefore known only after the fact, which is why the base+planned-maintenance fallback scores monthly WAPE 0.0024 on 2025. For 2026 only **PLANNED** rows exist (222 rows, 20,751 units), so the same method forecasts about 4% of the 2025 run rate for **8 of the 10** intermittent series - **606.69 Cr** of 2026 demand unforecast against that run rate. Each series carries its coverage ratio, the maintenance share of 2025 demand, an advisory demand floor (the 2025 run rate), the gap in quantity and INR, and a review flag. The published 2026 forecast is **left as built**: the floor is advisory, not a silent re-forecast, and a test asserts the floor was not applied. Each flagged material raises a `MAINTENANCE_PLAN_INCOMPLETE` alert in area 7 (severity High, basis Prediction, owner Maintenance planner) so the item cannot quietly drive a PR. Ask of HZL: load the 2026 maintenance plan for these materials, or confirm the 2025 run rate as the floor*.

**B - the per-type method is scored on the data it was chosen on (low).** The published per-type method and its WAPE both come from the full 2025 holdout, so that score is in-sample. Re-choosing on Jan-Jun 2025 and scoring on Jul-Dec 2025 gives the out-of-sample figure, published beside the in-sample one:

| Demand type | Published choice (in-sample) | In-sample score | Out-of-sample pick | Out-of-sample score of the published choice | Same? |
|---|---|---|---|---|---|
| steady | model | 0.1284 | base_plus_pm | 0.1344 | no |
| variable | model | 0.1017 | model | 0.1041 | yes |
| declining | croston_sba | 0.4014 | croston_sba | 0.7724 | yes |
| intermittent | base_plus_pm | 0.0024 | base_plus_pm | 0.0025 | yes |

Three of four demand types keep their method out of sample. Steady would pick `base_plus_pm` on a Jan-Jun fit, and `declining` shows the largest in-sample optimism (0.40 -> 0.77), so that type's accuracy should be read as the out-of-sample figure.

## Caveats / assumptions*
- Holding rate 8%/yr; duplicate threshold 0.80; criticality weights; WC release phasing; opportunity 10% target; FY basis for obsolescence conversion; NOM=DOH and SMI prior-quarter basis for variable pay - all HZL to confirm.
- The advisory demand floor in finding A is not applied to the published forecast*. Finding B's out-of-sample split uses two halves of the same 2025 holdout, the only labelled period available.
- Equipment criticality folded into shutdown/material weights (no material-equipment link in HZL_DEMO_01)*. Warehouse is N/A in the budget/plan sources.
- PR, mail, push, HZL environment: Simulated - not connected. Labels never published.
