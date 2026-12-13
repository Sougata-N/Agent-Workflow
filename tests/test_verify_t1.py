"""QA verification of T1 (S-3): public/data files, rules, SCHEMA v5 and reconciliation to Neon.
Reads only public/data and tests/fixtures (fresh Neon counts). Run: python -m pytest -q tests"""
import collections, datetime as dt, json, os, re
import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
D = os.path.join(ROOT, "public", "data")
FX = json.load(open(os.path.join(ROOT, "tests", "fixtures", "neon_counts_2026-12-12.json")))
ASOF = dt.date(2025, 12, 31)
PLANT = "HZL_DEMO_01"

def raw(n): return json.load(open(os.path.join(D, n)))
def rows(n):
    d = raw(n); return [dict(zip(d["columns"], r)) for r in d["rows"]]
TABLES = [f for f in sorted(os.listdir(D)) if f.endswith(".json") and "columns" in raw(f)]
MAT = rows("materials.json")
STOCK = [m for m in MAT if m["has_stock"]]

# ---------- scope and forbidden content ----------
@pytest.mark.parametrize("fn", sorted(os.listdir(D)))
def test_no_forbidden_content(fn):
    t = open(os.path.join(D, fn)).read()
    assert "ALL_PLANTS" not in t
    assert not re.search(r"postgres(ql)?://|password|secret|api[_-]?key|BEGIN [A-Z ]*PRIVATE", t, re.I)
    assert not re.search(r"\b(select|insert|update|delete)\b[^\n]{0,200}\b(from|into|set)\b\s+public\.", t, re.I)
    assert not re.search(r"[\w.+-]+@[\w-]+\.[\w.]+", t), "e-mail address"
    if fn != "SCHEMA.md":  # SCHEMA.md may state that the labels table is not published
        assert "test_case" not in t and "expected_class" not in t, "scoring labels"

@pytest.mark.parametrize("fn", sorted(os.listdir(D)))
def test_no_other_source_system_named(fn):
    t = open(os.path.join(D, fn)).read()
    bad = re.findall(r"\b(SAP|ERP|Oracle|S/4HANA|HANA|MM60|MB51|Ariba|Maximo|Infor|Dynamics)\b", t)
    assert not bad, bad[:5]

def test_no_label_file_published():
    assert not any("label" in f.lower() for f in os.listdir(D))

def test_only_plant_rows():
    assert MAT and all(m["plant_id"] == PLANT for m in MAT)
    for fn in TABLES:
        d = raw(fn)
        for k in ("plant_id", "plant"):
            if k in d["columns"]:
                i = d["columns"].index(k)
                assert {r[i] for r in d["rows"]} <= {PLANT}, fn
    for fn in ("stock_wh.json", "stock_history.json", "insurance.json"):
        for r in rows(fn):
            w = r.get("warehouse")
            assert w is None or w.startswith(PLANT) or w == "NONE", (fn, w)
    dims = raw("dims.json")
    assert [p["plant_id"] for p in dims["plant"]] == [PLANT]
    assert not re.search(r"HZL_DEMO_0[2-9]", "".join(open(os.path.join(D, f)).read() for f in os.listdir(D)))

def test_material_types():
    assert {m["material_type"] for m in MAT} == {"ZSPR", "ZSPN"}
    assert len(MAT) == 97 and len(STOCK) == 92

# ---------- uom ----------
@pytest.mark.parametrize("fn", TABLES)
def test_uom_on_every_quantity_row(fn):
    d = raw(fn); cols = d["columns"]
    qty = [c for c in cols if re.search(r"(_qty|qty_)", c)]
    if not qty: pytest.skip("no quantity columns")
    ucol = "uom" if "uom" in cols else None
    assert ucol, f"{fn} has quantity columns {qty[:3]} but no uom"
    ui = cols.index(ucol); qi = [cols.index(c) for c in qty]
    bad = [r for r in d["rows"] if any(r[i] is not None for i in qi) and not r[ui]]
    assert not bad, f"{len(bad)} rows without uom"
    assert {r[ui] for r in d["rows"] if r[ui]} <= {"EA", "L", "SET"}

def test_totals_never_add_across_uom():
    s = rows("inventory_summary.json")
    assert all(r["uom"] for r in s)
    tot = [r for r in s if r["dimension"] == "total"]
    assert {r["uom"] for r in tot} == {"EA", "L", "SET"}

# ---------- idle-day bands, classes, status, overstock ----------
def band(d):
    return "ACTIVE" if d <= 90 else "SM" if d <= 180 else "NM" if d <= 365 else "OBSOLETE"

def test_idle_bands_dims():
    b = {x["class"]: (x["min_days"], x["max_days"]) for x in raw("dims.json")["idle_bands"]}
    assert b == {"ACTIVE": (0, 90), "SM": (91, 180), "NM": (181, 365), "OBSOLETE": (366, None)}

def test_idle_days_recomputed_from_consumption():
    last = {}
    for r in raw("consumption_daily.json")["rows"]:
        if r[4] and r[4] > 0: last[r[1]] = max(last.get(r[1], ""), r[0])
    for m in MAT:
        l = last.get(m["material_id"])
        if l is None:
            assert m["rule_class"] == "NO_MOVEMENT" and m["idle_days"] is None, m["material_id"]; continue
        idle = (ASOF - dt.date.fromisoformat(l)).days
        assert m["last_issue_261_date"] == l and m["idle_days"] == idle, m["material_id"]
        assert m["rule_class"] == band(idle), (m["material_id"], idle, m["rule_class"])

def test_rule_class_counts():
    c = collections.Counter(m["rule_class"] for m in MAT)
    assert c == {"ACTIVE": 71, "OBSOLETE": 12, "SM": 5, "NO_MOVEMENT": 5, "NM": 4}

def test_rules_beat_flags_and_mismatches_reported():
    for m in MAT:
        fc = {"SLOW_MOVING": "SM", "NON_MOVING": "NM"}.get(m["flag_class"], m["flag_class"])
        assert m["class_mismatch"] == (fc is not None and fc != m["rule_class"]), m["material_id"]
        assert m["dim_class_mismatch"] == (m["dim_class"] != m["rule_class"])
    man = raw("manifest.json")["ruleMismatches"]
    assert man["flag_vs_rule_class"] == sum(m["class_mismatch"] for m in MAT)
    assert man["dim_class_vs_rule_class"] == sum(m["dim_class_mismatch"] for m in MAT)
    assert man["flag_vs_rule_status"] == sum(m["status_mismatch"] for m in MAT)

def test_overstock_and_excess_rules():
    for m in STOCK:
        a, mx = m["available_qty"], m["max_stock_qty"]
        over = a > 1.5 * mx
        assert m["overstock_rule"] == over, m["material_id"]
        if over:
            assert m["excess_qty"] == pytest.approx(a - mx, rel=1e-6, abs=1e-3), m["material_id"]
            assert m["excess_value_inr"] == pytest.approx((a - mx) * m["unit_cost_inr"], rel=1e-3, abs=1)
            assert m["status_rule"] == "OVERSTOCK"
        else:
            assert m["excess_qty"] == 0 and m["excess_value_inr"] == 0, m["material_id"]
    assert sum(m["overstock_rule"] for m in STOCK) == 6

def test_understock_rule():
    for m in STOCK:
        if m["status_rule"] in ("UNDERSTOCK", "CRITICAL_SHORTAGE"):
            assert m["available_qty"] < m["safety_stock_qty"], m["material_id"]
        if m["available_qty"] < m["safety_stock_qty"]:
            assert m["status_rule"] in ("UNDERSTOCK", "CRITICAL_SHORTAGE"), m["material_id"]

def test_no_stock_codes_marked_and_excluded():
    ns = [m for m in MAT if not m["has_stock"]]
    assert sorted(m["material_id"] for m in ns) == [f"HZL190000{i}" for i in range(1, 6)]
    assert all(not m["in_totals"] and m["inventory_value_inr"] is None for m in ns)
    assert all(m["in_totals"] for m in STOCK)

def test_doh_calc():
    for m in STOCK:
        t = m["t12m_net_qty_calc"]
        if t and m["doh_calc"] is not None:
            assert m["doh_calc"] == pytest.approx(m["available_qty"] / (t / 365), rel=1e-3), m["material_id"]

# ---------- net consumption 261-262 ----------
def test_consumption_net_and_dense():
    d = raw("consumption_daily.json")
    assert d["columns"] == ["posting_date", "material_id", "uom", "net_qty", "issue_261_qty", "return_262_qty"]
    R = d["rows"]
    assert all(r[3] == r[4] - r[5] for r in R)
    assert len(R) == 92 * 1461 and len({r[1] for r in R}) == 92
    days = {r[0] for r in R}
    assert min(days) == "2022-01-01" and max(days) == "2025-12-31" and len(days) == 1461
    assert len({(r[0], r[1]) for r in R}) == len(R)
    assert sum(r[3] for r in R) == FX["net_261_minus_262_qty"]
    assert sum(r[4] for r in R) == FX["issue_261_qty"]
    assert sum(1 for r in R if r[4] or r[5]) == FX["consumption_daily_groups_date_material"]
    uom = {m["material_id"]: m["uom"] for m in MAT}
    assert all(r[2] == uom[r[1]] for r in R)

# ---------- reconciliation: Neon fresh counts and sums ----------
def test_reconcile_counts_to_neon():
    pairs = {"materials.json": "materials_zspr_zspn", "stock_history.json": "snapshot_rows_all_months",
             "prs.json": "pr_rows", "pos.json": "po_items", "grs.json": "gr_lines",
             "pipeline_open_pos.json": "open_po", "rop_history.json": "rop_history", "projects.json": "projects",
             "budgets.json": "budget_rows", "plan_vs_actual.json": "plan_vs_actual_rows",
             "initiatives.json": "initiatives", "reorder.json": "reorder_rows", "kpis.json": "kpi_rows",
             "insurance.json": "insurance_Y", "stock_wh.json": "snapshot_rows_asof_2025_12_31",
             "maintenance_requirements.json": "maintenance_requirement_rows_plant",
             "maintenance_orders.json": "maintenance_orders_plant", "shutdowns.json": "shutdown_events_plant"}
    for f, k in pairs.items():
        assert len(raw(f)["rows"]) == FX[k], (f, k)
    assert sum(1 for m in MAT if m["obsolete_since_date_source"]) == FX["obsolete_since_not_null"]
    assert len(raw("obsolete_since.json")["rows"]) >= FX["obsolete_since_not_null"]

def test_reconcile_stock_sums_to_neon():
    assert sum(m["available_qty"] for m in STOCK) == FX["snapshot_closing_qty_asof"]
    v = sum(m["inventory_value_inr"] for m in STOCK)
    assert v == pytest.approx(FX["snapshot_value_inr_asof"], abs=1.0)
    assert sum(r["available_qty"] for r in rows("stock_wh.json")) == FX["snapshot_closing_qty_asof"]
    hist = [r for r in rows("stock_history.json") if r["snapshot_date"] == "2025-12-31"]
    assert len(hist) == 92 and sum(r["closing_qty"] for r in hist) == FX["snapshot_closing_qty_asof"]
    s = [r for r in rows("inventory_summary.json") if r["dimension"] == "total"]
    assert sum(r["inventory_value_inr"] for r in s) == pytest.approx(FX["snapshot_value_inr_asof"], abs=1.0)
    assert sum(r["materials"] for r in s) == 92

def test_summary_dimensions_reconcile_to_total():
    s = rows("inventory_summary.json")
    tot = {r["uom"]: r for r in s if r["dimension"] == "total"}
    by = collections.defaultdict(lambda: collections.defaultdict(lambda: [0, 0, 0, 0]))
    for r in s:
        if r["dimension"] == "total": continue
        a = by[r["dimension"]][r["uom"]]
        a[0] += r["available_qty"]; a[1] += r["inventory_value_inr"]; a[2] += r["materials"]; a[3] += r["excess_value_inr"]
    for dim, g in by.items():
        for u, a in g.items():
            assert a[0] == pytest.approx(tot[u]["available_qty"], abs=1e-3), (dim, u)
            assert a[1] == pytest.approx(tot[u]["inventory_value_inr"], abs=1), (dim, u)
            assert a[2] == tot[u]["materials"], (dim, u)
            assert a[3] == pytest.approx(tot[u]["excess_value_inr"], abs=1), (dim, u)

def test_summary_total_equals_material_rows():
    for u in ("EA", "L", "SET"):
        mm = [m for m in STOCK if m["uom"] == u]
        t = next(r for r in rows("inventory_summary.json") if r["dimension"] == "total" and r["uom"] == u)
        assert t["materials"] == len(mm)
        assert t["available_qty"] == sum(m["available_qty"] for m in mm)
        assert t["overstock_items"] == sum(m["overstock_rule"] for m in mm)
        assert t["excess_value_inr"] == pytest.approx(sum(m["excess_value_inr"] for m in mm), abs=1)

def test_kpi_scope_and_gross_value():
    k = rows("kpis.json")
    g = [r for r in k if r["kpi_code"] == "GROSS_INVENTORY_VALUE_INR" and r["posting_month"] == "2025-12"]
    assert len(g) == 1 and g[0]["kpi_value"] == pytest.approx(FX["snapshot_value_inr_asof"], abs=1.0)
    assert all(r["scenario_label"] for r in k)

def test_pipeline_and_pos():
    po = rows("pos.json"); op = rows("pipeline_open_pos.json")
    assert collections.Counter(p["status"] for p in po) == collections.Counter(FX["po_status"])
    assert {p["po_number"] for p in op} == {p["po_number"] for p in po if p["status"].startswith("OPEN")}
    assert all(p["promised_delivery_date"] for p in op)
    on_order = collections.defaultdict(float)
    for p in op: on_order[p["material_id"]] += p["open_qty"]
    diff = [m["material_id"] for m in STOCK if abs(on_order[m["material_id"]] - (m["on_order_qty"] or 0)) > 0.5]
    assert len(diff) <= 1, diff  # documented in manifest: 1 of 92 differs

def test_shutdowns_2022_2026_and_pr_flag():
    sd = rows("shutdowns.json")
    assert {s["planned_start_date"][:4] for s in sd} >= {"2022", "2023", "2024", "2025", "2026"}
    assert all("type_shutdown_driven" in p for p in rows("prs.json")[:1])
    assert any(p["shutdown_flag"] for p in rows("prs.json"))

# ---------- manifest and SCHEMA v5 ----------
def test_manifest_contract():
    m = raw("manifest.json")
    assert m["version"] in (5, 6, 7) and m["plant"] == PLANT and m["asOfDate"] == "2025-12-31"
    assert m["source"]["database"].startswith("Neon") and m["source"]["via"] == "Context Flow"
    r = m["refresh"]
    assert r["lastRefresh"] and r["nextRefresh"].endswith("06:00:00+05:30") and "*" in r["schedule"]
    assert "Simulated - not connected" in m["disclaimer"]
    assert all(c["ok"] for c in m["checks"])
    listed = {f["file"] for f in m["files"]}
    assert listed == {f for f in os.listdir(D) if f.endswith(".json") and f != "manifest.json"}
    for f in m["files"]:
        d = raw(f["file"]); n = len(d["rows"]) if "columns" in d else f["rows"]
        assert n == f["rows"] and os.path.getsize(os.path.join(D, f["file"])) == f["bytes"], f["file"]
    assert max(f["bytes"] for f in m["files"]) < 15_000_000  # spec: each file under 15 MB

def test_schema_md_v5_matches_files():
    s = open(os.path.join(D, "SCHEMA.md")).read()
    assert s.startswith(("# public/data SCHEMA (v5)", "# public/data SCHEMA (v6)", "# public/data SCHEMA (v7)"))
    assert "manifest.json" in s and "Simulated - not connected" in s and "uom" in s
    man = raw("manifest.json")
    for f in man["files"]:
        assert f"| {f['file']} | {f['rows']} |" in s, f"table row for {f['file']}"
    for f in TABLES:
        sec = re.search(rf"### {re.escape(f)}\n(.*?)(?=\n### |\n## |\Z)", s, re.S)
        assert sec, f"no section for {f}"
        fields = re.findall(r"`(\w+)` \((?:string|number|null)\)", re.search(r"- Fields: (.*)", sec.group(1)).group(1))
        assert fields == raw(f)["columns"], f
        assert f"- Rows: {len(raw(f)['rows'])}" in sec.group(1), f
    assert "Idle-day bands" in s and "0-90" in s and "91-180" in s and "181-365" in s and ">365" in s
    assert "1.5 x max" in s and "261 issues - 262 returns" in s

def test_schema_has_no_stale_fields():
    s = open(os.path.join(D, "SCHEMA.md")).read()
    assert "ALL_PLANTS" not in s and "v4" not in s.lower().split("schema (v")[0]
