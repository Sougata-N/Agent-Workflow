"""`docker compose up` must bring the whole stack up, in order, and prove it is serving.

The failures this pins are the ones that turn a one-command demo back into a README:
a service that starts before the data it serves has been validated, a dependency
expressed as a sleep, a health check that only proves a port is open, a service
pulling an image this repository does not build, and a credential or a host
directory mounted into a container.
"""
import os

import pytest

yaml = pytest.importorskip("yaml")

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
COMPOSE = os.path.join(ROOT, "docker-compose.yml")


@pytest.fixture(scope="module")
def compose():
    with open(COMPOSE) as f:
        return yaml.safe_load(f)


@pytest.fixture(scope="module")
def services(compose):
    return compose["services"]


def test_compose_file_exists_and_parses(compose):
    assert compose["services"], "a stack with no services is not a stack"


def test_the_app_service_is_built_here_not_pulled(services):
    build = services["data"]["build"]
    assert build["context"] == ".", build
    assert build["target"] == "runtime", "the app must run the runtime stage, not the build stage"


def test_no_service_pulls_an_unpinned_image(services):
    for name, svc in services.items():
        image = svc.get("image")
        assert image is None or "@sha256:" in image, f"{name} pulls {image} without a digest"
        assert svc.get("build"), f"{name} has no build; every service here comes from this repository"


def test_the_app_waits_for_validation_to_pass(services):
    dep = services["data"]["depends_on"]["validate"]
    assert dep["condition"] == "service_completed_successfully", dep
    # Validation must be the real gate, not a stub.
    assert "scripts/t3_validate.py" in " ".join(services["validate"]["command"])


def test_dependencies_are_conditions_not_sleeps(services):
    for name, svc in services.items():
        for upstream, dep in (svc.get("depends_on") or {}).items():
            assert isinstance(dep, dict) and "condition" in dep, (
                f"{name} depends on {upstream} without a condition"
            )
        for field in ("command", "entrypoint"):
            value = svc.get(field)
            text = " ".join(value) if isinstance(value, list) else (value or "")
            assert "sleep" not in text, f"{name} waits on the clock, not on the thing"


def test_the_app_has_a_healthcheck_that_reads_the_data(services):
    hc = services["data"]["healthcheck"]
    assert "manifest.json" in " ".join(hc["test"]), hc["test"]
    for key in ("interval", "timeout", "retries", "start_period"):
        assert key in hc, key
    # `up --wait` should return in seconds; the image's own 30s interval is for
    # steady state, not for a reviewer waiting at a prompt.
    assert hc["interval"].endswith("s") and int(hc["interval"][:-1]) <= 10, hc["interval"]


def test_the_smoke_check_waits_for_health_and_is_opt_in(services):
    smoke = services["smoke"]
    assert smoke["depends_on"]["data"]["condition"] == "service_healthy"
    assert smoke.get("profiles"), "the smoke check must not run on a plain `up`"


def test_the_published_port_is_overridable_and_documented(services):
    published = services["data"]["ports"]
    assert published == ["${DATA_HTTP_PORT:-8080}:8080"], published
    with open(os.path.join(ROOT, ".env.example")) as f:
        assert "DATA_HTTP_PORT" in f.read(), "an overridable port nobody is told about is not overridable"


def test_no_host_path_or_credential_is_mounted_in(services):
    for name, svc in services.items():
        assert not svc.get("volumes"), f"{name} mounts host state into a container"
        assert not svc.get("env_file"), f"{name} loads an env file into a container that reads none"
        for key in (svc.get("environment") or {}):
            assert not any(w in key.upper() for w in ("PASSWORD", "SECRET", "TOKEN", "KEY", "DSN", "URL")), key


def test_containers_cannot_escalate_or_write_to_their_own_image(services):
    for name, svc in services.items():
        assert svc.get("read_only") is True, f"{name} can rewrite the files it serves"
        assert "no-new-privileges:true" in svc.get("security_opt", []), name
