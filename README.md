# Agent-Workflow - HZL AI inventory control (data layer)

Plant **HZL_DEMO_01**, material types **ZSPR / ZSPN**. Source: Neon `neondb.public` through Context Flow (simulated POC data).

## Layout
- `public/data/` published JSON files, `SCHEMA.md` (v5) and `manifest.json` (served)
- `scripts/` build: `_common.py`, `build_core.py`, `build_extra.py`, `build_all.py`, `finalize.py`
- `docs/` `DATA_SQL.md` (sync ids, not served), `REPORT.md`
- `.cache/` downloads from Context Flow (git-ignored, never committed)

## Commands
```
pip install -r requirements-dev.txt                         # runtime + ruff, mypy, pyyaml
python scripts/build_all.py && python scripts/finalize.py   # needs .cache/facts.csv, materials.csv, cons.csv
python -m compileall -q scripts tests                       # build gate
mypy scripts tests                                          # type-check
ruff check .                                                # lint
python -m pytest -q tests                                   # test
python scripts/t3_validate.py                               # validate public/data
docker compose up --build --wait                            # run the whole stack
```
`make ci` runs the five gates in that order. Ruff and mypy are configured in `pyproject.toml`.

## Container
`Dockerfile` is multi-stage and builds from a clean checkout with no host state:
`.dockerignore` keeps `.env`, `.cache/`, `scoring/` and any local virtualenv out of the
build context, and the stages copy explicit paths rather than the whole tree.

- **deps** - base image pinned by tag *and* digest (`ARG PYTHON_IMAGE`); installs
  `requirements-dev.txt` into `/opt/venv` from the requirements files alone, so editing a
  script does not reinstall pandas.
- **build** - compiles every script and runs `scripts/t3_validate.py`; a tree whose
  published data does not reconcile cannot produce an image. The full data refresh is not
  run, for the same reason CI does not run it: it needs `.cache/*.csv`.
- **runtime** - only `public/` is copied across, owned by root and served by an
  unprivileged `app` user (uid 10001). `EXPOSE 8080`; the `HEALTHCHECK` fetches
  `/data/manifest.json` and fails if it is not served, not merely if the port is open.

To move the base image, resolve the new digest and change `PYTHON_IMAGE`.
`tests/test_dockerfile.py` pins these properties.

## Running the stack
One command builds it, validates the data and leaves it serving:

```
docker compose up --build --wait                  # returns when the data service is healthy
open http://localhost:8080/data/manifest.json
docker compose down
```

`--wait` returns only once the health check has passed, so the prompt coming back *is* the
proof it is serving. To watch it read its own data back over the network:

```
docker compose --profile check up --build --abort-on-container-exit
# smoke-1  | manifest v7, as of 2025-12-31, 50 files served, refreshed ...
```

Three services, with the ordering enforced by compose rather than by a sleep:

| Service | What it is | Starts when |
|---|---|---|
| `validate` | runs `scripts/t3_validate.py` in the build stage; a tree whose figures do not reconcile never gets served | first |
| `data` | the app — serves `public/` on 8080 | `validate` exits 0 |
| `smoke` | reads the manifest and every file it lists back over the network; profile `check`, so a plain `up` skips it | `data` is healthy |

Port 8080 already taken? `echo DATA_HTTP_PORT=8081 >> .env` — compose reads it, the
container still binds 8080.

**No database, cache or queue is in this file, deliberately.** The published artifacts are
static JSON and the server is stdlib `http.server`, so there is nothing to connect to and
nothing to seed. The one upstream, Neon `neondb.public` through the Context Flow integration,
is not a container and this repository holds no credential for it, so compose cannot bring it
up. The data refresh is not a service either: it needs the git-ignored `.cache/*.csv` and
writes back into the repository — run it on the host with `make build`.

`tests/test_compose.py` pins the ordering, the health check, the overridable port and the
absence of host mounts.

## Configuration
`cp .env.example .env`, then edit. `.env.example` names every variable the code reads, with a
placeholder and a comment saying what it is and where to get it; `tests/test_env_example.py`
fails the build if a variable is read but undocumented. This repository stores no credential:
the Neon connection is the Context Flow integration in the cohort workspace, and the build
reads CSVs already in git-ignored `.cache/`. `.env` is git-ignored and must never be committed.

## CI
The pipeline definition is staged at `docs/ci/ci.yml` and belongs at
`.github/workflows/ci.yml`; the GitHub app connected to this workspace has no
`workflow` scope, so it cannot write that path. `docs/ci/README.md` has the one
command that installs it. Until then Actions runs nothing on a pull request.

It runs on every pull request and on pushes to `main`: install,
build (compile), type-check, lint, test, validate `public/data`, and a check that no
credential or raw extract is committed under `public/`. Any failing step fails the build.
The full data build is not run in CI — it needs `.cache/*.csv` from Context Flow, which CI
cannot reach — so CI compiles every script and validates the committed artifacts instead.
Refresh: daily 06:00 IST (assumed*, simulated - scheduler not connected). PR, mail, push and the HZL environment: Simulated - not connected.
