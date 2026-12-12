# QA verification of T2 (forecast, backtest, requirements)

Subject: PR #2, branch `feature/s-4-t2-data-forecast-daily-demand-forecast-b`, commit `3a5a20f`. Verified 2026-12-12.
Checks are automated in `tests/test_verify_t2_*.py` (+ `tests/t2_helpers.py`). They read only `public/data/` (and, for the rerun test, the git-ignored `.cache/`), recompute from `consumption_daily.json`, and never reuse the pipeline's own aggregates.

## Result: PASS with 2 findings (see below)
`sandbox_run_tests` (pytest, whole `tests/`): **163 passed, 12 skipped, 0 failed** (skipped = 10 pre-existing Neon-fixture skips + 2 xfail findings).

| Check | Tests | Result |
|---|---|---|
| Pipeline rerun (`t2_backtest > t2_build > t2_req > t2_finalize`, `T2_GEN` fixed) | `test_pipeline_rerun_reproduces_published_files_byte_for_byte` | All 32 public files byte-identical (SHA-256); 34/34 manifest checks pass. Skipped automatically when `.cache/` is absent. |
| WAPE / MAE / bias recomputed from `forecast_holdout` | `test_verify_t2_backtest.py` | Match published `forecast_backtest.json` to 4 dp for 4 demand types x 7 methods, overall, XYZ, material group, shutdown/non-shutdown, 90/180/365d horizons, monthly WAPE, final per-type, and 16 sampled series (every 5th) in `forecast_series.json`. Actuals equal `consumption_daily` net 261-262 for all 27,740 rows. |
| Method choice | same | Chosen method is the argmin per type (daily WAPE; monthly WAPE for intermittent); `model_loses` flags correct; `final_forecast` equals the chosen column. |
| No leakage | `test_verify_t2_leakage.py` | Holdout is 2025 only, forecast 2026 only. naive, snaive7, snaive365, avg_rate, Croston/SBA and base+planned-maintenance rebuilt from data cut at 2024-12-31 match for sampled series. Demand type recomputed on 2022-2024 (backtest) and 2022-2025 (forecast) matches. Holdout rows carry the 2022-2024 class. Model is not a copy of actuals (WAPE 0.146, not ~0). |
| Oct-Dec 2025 correction | `test_verify_t2_correction.py` | Independent rebuild using prior-month totals only reproduces all 228 series-months and 30 corrections, factors, adjusted qty, gain, WAPE 0.103 -> 0.061, 28 improved / 2 worse, per-month WAPE. 2026: 11 January corrections only, Feb-Dec factor 1, adjusted feeds requirements. |
| Requirement arithmetic | `test_verify_t2_requirements.py` | On all 291 rows: gross = adjusted + project; net = max(0, gross + SS - stock - open PO due) (the min-0 branch is exercised); no third maintenance term; cumulative across horizons; inputs (forecast, projects, open POs by promised date, stock, unit cost) and SS from lead-time mean/spread recomputed; INR = qty x unit cost; totals 1,148.1 / 2,408.3 / 5,006.4 Cr gross and 386.7 / 1,356.4 / 3,609.4 Cr net; 21 zero-demand items listed with reasons. |
| Labels | `test_verify_t2_labels_public.py` | Every non-model row has `method` + `reason`; croston_sba, base_plus_pm and zero_plus_planned are named; manifest, SCHEMA.md and REPORT.md carry BACKTEST, covariates, "Simulated - not connected", `*` assumptions and the in-sample band note. P10-P90 coverage before/after recomputed (steady 0.936 -> 0.800, variable 1.000 -> 0.800, intermittent 0.980 -> 0.811, declining 0.843 -> 0.809), all in 75-85%. |
| `public/` hygiene | same | Only 32 manifest JSON files + SCHEMA.md + manifest.json; each < 15 MB; no credentials, SQL, raw CSV/pkl, ALL_PLANTS rows or other source-system names; `test_case_labels` is only named in SCHEMA.md as "not published"; `.cache/`, `scoring/`, `.env` are git-ignored. |

## Findings (not arithmetic errors; they limit how far the numbers can be trusted)
1. **Intermittent backtest does not transfer to 2026 (medium-high).** `base_plus_pm` scores WAPE 0.005 for 10 intermittent items because 2025 `planned_maintenance_qty` comes from *COMPLETED* orders (~1.02M units, about 96% of those items' demand) and is known only after the fact. For 2026 only *PLANNED* rows exist (~1.4k units for the same items), so 8 of 10 forecast ~5.4k units for the year against ~130k actual in 2025. Rough effect: ~607 Cr INR of 2026 gross demand is not forecast for those 8 items; 2026 net requirement would be about 571 Cr higher for them at the 2025 run rate (published net for them: 10.8 Cr). Recommend labelling the intermittent fallback "backtest uses completed maintenance as a known covariate; 2026 uses planned only", and adding a demand floor or review flag. Pinned by xfail `test_intermittent_2026_forecast_is_consistent_with_2025_actuals`.
2. **Method choice is scored on the data it was chosen on (low).** Per-type best method and the "chosen-per-type" WAPE 0.1237 are in-sample on 2025 (the band's in-sample status is disclosed, the method choice's is not). The raw model mean is also negative for 2 intermittent series (clipped to 0 in `original`; xfail `test_model_mean_never_negative`).

Also noted (informational): per-type RMSE on the holdout (model / naive / seasonal naive / chosen): steady 66.6 / 120.5 / 105.2 / 66.6; variable 44.2 / 165.4 / 161.2 / 44.2; declining 83.6 / 85.0 / 109.2 / 78.0; intermittent 176.8 / 1,703 / 1,458 / 6.2. The experiment's validation RMSE of 66.10 is a different window (last 365 days of 2022-2025 training, which includes 2025) and is not comparable. Quantities mix EA/L/SET, so only per-type or per-material figures are meaningful.

## How to run
```
python -m pytest -q tests                      # full suite
python -m pytest -q tests/test_verify_t2_*.py  # T2 verification only
```
The rerun test needs `.cache/{train,holdout,forecast,future}.csv` (Context Flow downloads) and `.cache/versions`; without them it is skipped.
