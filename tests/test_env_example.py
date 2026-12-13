"""`.env.example` must name every variable the code reads, and carry no secret.

The failure this pins is the usual one: someone adds `os.environ["SOMETHING"]`
to a script, it works on their machine, and the next person clones the repo and
cannot start it because nothing says the variable exists. The second check is
the opposite danger - a real credential pasted into the example file, which is
committed and therefore compromised.
"""
import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
EXAMPLE = os.path.join(ROOT, ".env.example")

# os.environ["X"], os.environ.get("X"), os.getenv("X")
READS = re.compile(r"os\.(?:environ\.get|getenv)\(\s*[\"']([A-Z_][A-Z0-9_]*)[\"']|os\.environ\[\s*[\"']([A-Z_][A-Z0-9_]*)[\"']")


def example_text() -> str:
    with open(EXAMPLE) as f:
        return f.read()


def declared_keys() -> set[str]:
    keys = set()
    for line in example_text().splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        keys.add(line.split("=", 1)[0].strip())
    return keys


def keys_read_by_code() -> set[str]:
    found = set()
    for sub in ("scripts", "tests"):
        d = os.path.join(ROOT, sub)
        for name in sorted(os.listdir(d)):
            # This file quotes the patterns it searches for, so scanning it
            # would report its own examples as undocumented variables.
            if not name.endswith(".py") or name == os.path.basename(__file__):
                continue
            with open(os.path.join(d, name)) as f:
                for a, b in READS.findall(f.read()):
                    found.add(a or b)
    return found


def test_example_file_exists():
    assert os.path.exists(EXAMPLE), ".env.example is how the next person starts the project"


def test_every_variable_the_code_reads_is_documented():
    missing = sorted(keys_read_by_code() - declared_keys())
    assert not missing, f"read by the code but absent from .env.example: {missing}"


def test_every_documented_variable_has_a_comment():
    lines = example_text().splitlines()
    for i, line in enumerate(lines):
        if not line.strip() or line.lstrip().startswith("#") or "=" not in line:
            continue
        above = [ln for ln in lines[:i] if ln.strip()]
        assert above and above[-1].lstrip().startswith("#"), (
            f"{line.split('=')[0]} has no comment saying what it is"
        )


def test_no_secret_is_committed_in_the_example():
    text = example_text()
    # A connection string, a token or a key would reach the history the moment
    # this file is committed; placeholders only.
    for pattern in (r"postgres(?:ql)?://", r"\bghp_\w", r"-----BEGIN [A-Z ]*PRIVATE KEY"):
        assert not re.search(pattern, text), pattern
    for line in text.splitlines():
        if "=" not in line or line.lstrip().startswith("#"):
            continue
        key, value = (p.strip() for p in line.split("=", 1))
        if re.search(r"PASSWORD|SECRET|TOKEN|API_KEY|CREDENTIAL|DSN|DATABASE_URL", key):
            assert value in ("", "changeme") or value.startswith("<"), (
                f"{key} looks like it carries a real value"
            )


def test_real_env_file_is_ignored():
    with open(os.path.join(ROOT, ".gitignore")) as f:
        assert ".env\n" in f.read(), ".env must never be committed"
