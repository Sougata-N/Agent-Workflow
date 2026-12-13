.PHONY: install build compile validate lint typecheck test ci
install:
	pip install -r requirements-dev.txt
# Full data build; needs .cache/*.csv downloaded from Context Flow (not available in CI).
build:
	python scripts/build_all.py && python scripts/finalize.py
# Build gate that runs anywhere: every script and test compiles.
compile:
	python -m compileall -q scripts tests
# Checks the published public/data artifacts: parse, row counts, totals, nothing forbidden.
validate:
	python scripts/t3_validate.py
lint:
	ruff check .
typecheck:
	mypy scripts tests
test:
	python -m pytest -q tests
ci: compile lint typecheck test validate
