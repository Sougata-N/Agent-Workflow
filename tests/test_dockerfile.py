"""The image definition must keep the properties that make it reproducible and safe to run.

What this pins is the set of things that are cheap to lose in an edit and expensive to
notice later: a floating base image, dependencies reinstalled on every code change, a
container running as root, no declared port, a health check that only proves a port is
open, and host state leaking into the build context.
"""
import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DOCKERFILE = os.path.join(ROOT, "Dockerfile")
DOCKERIGNORE = os.path.join(ROOT, ".dockerignore")


def read(path):
    with open(path) as f:
        return f.read()


def instructions(text):
    """Dockerfile lines with comments, blank lines and line continuations folded away."""
    out = []
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        if out and out[-1].endswith("\\"):
            out[-1] = out[-1][:-1].rstrip() + " " + line
        else:
            out.append(line)
    return [i.rstrip("\\").strip() for i in out]


def test_dockerfile_exists():
    assert os.path.exists(DOCKERFILE)


def test_base_image_is_pinned_by_digest():
    # A tag alone is rebuilt under the same name; the digest is what makes the
    # build reproducible.
    text = read(DOCKERFILE)
    pin = re.search(r"^ARG PYTHON_IMAGE=(\S+)$", text, re.M)
    assert pin, "the base image must come from a single pinned ARG"
    assert re.search(r"@sha256:[0-9a-f]{64}$", pin.group(1)), pin.group(1)
    assert ":" in pin.group(1).split("@")[0], "keep a readable tag alongside the digest"
    for frm in re.findall(r"^FROM (\S+)", text, re.M):
        assert frm == "${PYTHON_IMAGE}" or frm in {"deps", "build"}, frm


def test_build_is_multi_stage_and_runtime_is_not_the_build_stage():
    stages = re.findall(r"^FROM \S+(?: AS (\S+))?", read(DOCKERFILE), re.M)
    named = [s for s in stages if s]
    assert len(stages) >= 3, "deps, build and runtime are separate stages"
    assert named[-1] == "runtime"
    # The artifacts that ship are copied out of the build stage, not rebuilt.
    assert re.search(r"^COPY --from=build\b", read(DOCKERFILE), re.M)


def test_dependencies_install_before_any_source_is_copied():
    # If a source COPY precedes the install, every code change reinstalls pandas.
    ins = instructions(read(DOCKERFILE))
    install = next(i for i, s in enumerate(ins) if "pip install" in s)
    before = ins[:install]
    assert any(s.startswith("COPY requirements") for s in before)
    for s in before:
        if s.startswith("COPY"):
            assert "requirements" in s, f"only requirements may be copied before the install: {s}"


def test_runs_as_a_non_root_user():
    text = read(DOCKERFILE)
    assert re.search(r"^RUN useradd .*\bapp\b", text, re.M), "the runtime user must be created, not assumed"
    users = re.findall(r"^USER (\S+)", text, re.M)
    assert users and users[-1] != "root", users
    # USER must come before the process starts, or the container runs as root anyway.
    ins = instructions(text)
    assert next(i for i, s in enumerate(ins) if s.startswith("USER ")) < next(i for i, s in enumerate(ins) if s.startswith("CMD "))


def test_port_is_declared_and_matches_what_the_process_binds():
    text = read(DOCKERFILE)
    exposed = re.findall(r"^EXPOSE (\d+)", text, re.M)
    assert exposed == ["8080"], exposed
    cmd = re.search(r"^CMD \[(.+)\]", text, re.M).group(1)
    assert '"8080"' in cmd and '--bind' in cmd and '"0.0.0.0"' in cmd, cmd


def test_healthcheck_fetches_real_data_not_just_the_port():
    text = read(DOCKERFILE)
    hc = re.search(r"^HEALTHCHECK (.+?)\n(?!\s)", text, re.M | re.S)
    assert hc, "the image must declare a HEALTHCHECK"
    body = hc.group(1)
    assert "manifest.json" in body, "a healthy container is one that serves the data"
    for opt in ("--interval=", "--timeout=", "--retries=", "--start-period="):
        assert opt in body, opt


def test_build_context_excludes_host_state_and_secrets():
    ignored = {line.strip().rstrip("/") for line in read(DOCKERIGNORE).splitlines() if line.strip() and not line.startswith("#")}
    for entry in (".git", ".venv", ".env", ".cache", "scoring", "raw", "__pycache__"):
        assert entry in ignored, entry


def test_no_credential_or_build_cache_is_copied_in():
    for line in instructions(read(DOCKERFILE)):
        if line.startswith("COPY") or line.startswith("ADD"):
            assert not re.search(r"\.env\b|\.cache|scoring|\.venv", line), line
