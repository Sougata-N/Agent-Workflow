"""The pull-request pipeline must keep running every gate a reviewer would run by hand.

A workflow that silently loses a step, stops firing on pull requests, or lets a step
fail without failing the build is the failure this pins.
"""
import os
import pytest

yaml = pytest.importorskip("yaml")

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
INSTALLED = os.path.join(ROOT, ".github", "workflows", "ci.yml")
# The connected GitHub app has no `workflow` scope, so the definition is staged
# here until someone with that scope moves it; see docs/ci/README.md.
STAGED = os.path.join(ROOT, "docs", "ci", "ci.yml")
WF = INSTALLED if os.path.exists(INSTALLED) else STAGED


@pytest.fixture(scope="module")
def wf():
    with open(WF) as f:
        return yaml.safe_load(f)


@pytest.fixture(scope="module")
def steps(wf):
    jobs = wf["jobs"]
    assert len(jobs) == 1, "one gate job keeps the required check stable"
    return list(jobs.values())[0]["steps"]


def test_workflow_exists():
    assert os.path.exists(WF), "the pipeline definition is missing from both locations"


def test_runs_on_every_pull_request(wf):
    # PyYAML reads a bare `on:` key as the boolean True.
    trig = wf.get("on", wf.get(True))
    assert "pull_request" in trig
    assert trig["pull_request"] in (None, {}), "no path/branch filter may skip a PR"


def test_every_gate_is_present(steps):
    runs = " ; ".join(s.get("run", "") for s in steps)
    assert "pip install -r requirements-dev.txt" in runs      # install
    assert "compileall" in runs                               # build
    assert "mypy scripts tests" in runs                       # type-check
    assert "ruff check" in runs                               # lint
    assert "pytest -q tests" in runs                          # test
    assert "scripts/t3_validate.py" in runs                   # published-data validation


def test_no_step_swallows_its_failure(steps):
    for s in steps:
        assert not s.get("continue-on-error"), s.get("name")
        run = s.get("run", "")
        assert "|| true" not in run and "set +e" not in run, s.get("name")


def test_gate_tools_are_pinned_for_ci():
    with open(os.path.join(ROOT, "requirements-dev.txt")) as f:
        dev = f.read()
    assert "-r requirements.txt" in dev
    for tool in ("ruff==", "mypy=="):
        assert tool in dev, tool


def test_makefile_offers_the_same_gates():
    with open(os.path.join(ROOT, "Makefile")) as f:
        mk = f.read()
    for target in ("compile:", "lint:", "typecheck:", "test:", "validate:", "ci:"):
        assert target in mk, target
