import json, os, re
D = os.path.join(os.path.dirname(__file__), "..", "public", "data")
def load(n): return json.load(open(os.path.join(D, n)))
def test_manifest_rowcounts():
    m = load("manifest.json")
    assert m["plant"] == "HZL_DEMO_01" and m["version"] in (5, 6, 7)
    for f in m["files"]:
        d = load(f["file"])
        n = len(d["rows"]) if "columns" in d else f["rows"]
        assert n == f["rows"], f["file"]
def test_all_checks_pass():
    assert all(c["ok"] for c in load("manifest.json")["checks"])
def test_no_forbidden_content():
    for fn in os.listdir(D):
        t = open(os.path.join(D, fn)).read()
        assert "ALL_PLANTS" not in t and not re.search(r"postgres(ql)?://|password", t, re.I), fn
def test_no_stock_codes_marked():
    d = load("materials.json"); c = d["columns"]
    r = [dict(zip(c, x)) for x in d["rows"]]
    ns = [x for x in r if not x["has_stock"]]
    assert len(ns) == 5 and all(not x["in_totals"] for x in ns)
def test_consumption_dense():
    d = load("consumption_daily.json")
    assert len(d["rows"]) == 92 * 1461
