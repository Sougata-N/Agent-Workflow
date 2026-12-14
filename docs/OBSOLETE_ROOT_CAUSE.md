# Obsolete value on SM / NM / Obsolete - root cause

Scope: plant HZL_DEMO_01, material types ZSPR and ZSPN. Source: Neon via Context Flow (simulated POC data). As of 2025-12-31.

## Finding
The fault is **neither the classification rule nor the totals**. It is a class-key mismatch in the screen.

- `scripts/_common.py` `idle_class()` publishes the class as `OBSOLETE` (`materials.json` `rule_class`, `insight_sm_nm_obsolete.json`, `dims.json` idle_bands).
- `app/src/screens/Idle.tsx` reads `get('OBS')` in three places: the Obsolete tile, `idleValue = SM + NM + OBS`, and the detail filter `['SM','NM','OBS']`. `OBS` never occurs in the data, so the Obsolete tile is empty and the idle share is understated by the full Obsolete value.
- `Overview.tsx` (groups by `rule_class`) and `Kpis.tsx` read the data keys and are right.
- `app/src/data/selectors.test.ts` uses the fixture value `OBS`, which is why no test caught it.

Status: read from source on this branch. Not yet confirmed in a browser (see Limits).

## Evidence from Neon (query_preview, integration happy-path 6b1d7dcef624f0875def4754)
Idle days = 2025-12-31 minus the last 261 issue (fact_material_movement_part_001..003, plant HZL_DEMO_01).

| Rule class | Materials | With stock | Value INR | Idle days |
|---|---|---|---|---|
| ACTIVE (<=90) | 71 | 71 | 13,165,739,550.71 | 0-15 |
| SM (91-180) | 5 | 5 | 912,355,216.43 | 105-169 |
| NM (181-365) | 4 | 4 | 716,883,249.63 | 195-306 |
| OBSOLETE (>365) | 12 | 12 | 2,807,740,949.52 | 426-1402 |
| No 261 issue | 5 | 0 | 0 | n/a |

- Published files match Neon: `insight_sm_nm_obsolete.json` OBSOLETE = 12 / 2,807,740,949.52; `insight_kpis.json` OBSOLETE_VALUE_INR = 2,807,740,949.52.
- The source flag `movement_class` equals the rule class for every stocked material (manifest `flag_vs_rule_class` = 0).
- No leakage: every query filters `plant_id = 'HZL_DEMO_01'` and ZSPR/ZSPN; no all-plants rows; the 5 no-movement materials carry no stock and stay out of totals.
- All 12 obsolete materials have `obsolete_since_date` = last 261 issue + 366 days, consistent with the >365 rule.

## Business definition
The threshold (over 365 days since last issue) is in the data dictionary (`dim_material.nm_sm_class`, `inventory_classification.movement_class`, "Thresholds to be confirmed by HZL"). It is in the data, so no new question is needed. It stays marked * (assumed, HZL to confirm).

Open items, not blockers:
- The KPI dictionary says a never-issued material is NON_MOVING; the build publishes NO_MOVEMENT. The 5 such materials have no stock, so no value changes.
- `dim_nm_sm_class` differs from the rule for the same 5 no-movement, no-stock materials (these are the manifest's 5 dim-vs-rule mismatches).

## Fix (next ticket)
1. `Idle.tsx`: `'OBS'` -> `'OBSOLETE'` in the 3 places.
2. `selectors.test.ts`: change the `OBS` fixture to `OBSOLETE`.
3. Add a test that the Idle tile values equal `insight_sm_nm_obsolete.json` (12 / 2,807,740,949.52).
4. Do not change the data files or scripts: they reconcile with Neon.

## Reproduce
1. Data: run the Neon query above through Context Flow `query_preview` (it unions the three movement parts, filters plant and type, and groups by rule class).
2. Screen: `cd app && npm ci && npm run build && npx vite preview`, open `#/idle`. Expected from the bug: Obsolete tile 0 materials / INR 0, against 12 / 2,807,740,949.52 in `public/data/insight_sm_nm_obsolete.json`.

## Limits of this investigation
The sandbox had no free process slots (500 zombie processes under PID 1), so the app was not built or browsed and no single reproduction command was run end to end. `repo_note` also failed ("Retrieval is unavailable"), so this file holds the note.
