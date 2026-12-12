# Agent-Workflow - HZL AI inventory control (data layer)

Plant **HZL_DEMO_01**, material types **ZSPR / ZSPN**. Source: Neon `neondb.public` through Context Flow (simulated POC data).

## Layout
- `public/data/` published JSON files, `SCHEMA.md` (v5) and `manifest.json` (served)
- `scripts/` build: `_common.py`, `build_core.py`, `build_extra.py`, `build_all.py`, `finalize.py`
- `docs/` `DATA_SQL.md` (sync ids, not served), `REPORT.md`
- `.cache/` downloads from Context Flow (git-ignored, never committed)

## Commands
```
pip install -r requirements.txt
python scripts/build_all.py && python scripts/finalize.py   # needs .cache/facts.csv, materials.csv, cons.csv
python -m pytest -q tests
docker compose up --build   # serves public/ on :8080
```
Refresh: daily 06:00 IST (assumed*, simulated - scheduler not connected). PR, mail, push and the HZL environment: Simulated - not connected.
