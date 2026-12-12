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
