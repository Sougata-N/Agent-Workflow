.PHONY: build validate test
build:
	python scripts/build_all.py && python scripts/finalize.py
test:
	python -m pytest -q tests
