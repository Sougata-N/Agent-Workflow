# Pipeline definition

`ci.yml` in this directory is the pull-request pipeline. It belongs at
`.github/workflows/ci.yml`.

It is kept here because the GitHub app connected to this workspace has no
`workflow` scope: both `git push` and the contents API refuse any commit that
creates or changes a file under `.github/workflows/`. Install it from an account
or token that does have that scope:

```
mkdir -p .github/workflows && git mv docs/ci/ci.yml .github/workflows/ci.yml
```

then commit and push. `tests/test_ci_workflow.py` reads whichever of the two
locations exists, so the gate list stays pinned either way. Until the move
happens, Actions runs nothing on a pull request and the gates are run locally
with `make ci`.

## What it runs

On every pull request and on pushes to `main`, each step failing the build:

| Gate | Command |
|---|---|
| Install | `pip install -r requirements-dev.txt` |
| Build | `python -m compileall -q scripts tests` |
| Type-check | `mypy scripts tests` |
| Lint | `ruff check .` |
| Test | `python -m pytest -q tests` |
| Validate published data | `python scripts/t3_validate.py` |
| No credentials or raw data under `public/` | `git ls-files public \| grep -Ei '\.(csv\|env)$\|credential\|secret'` |

The full data build is not run: it needs `.cache/*.csv` from Context Flow, which
CI cannot reach. CI compiles every script and validates the committed artifacts
under `public/data` instead.
