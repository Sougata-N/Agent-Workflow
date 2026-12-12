"""Writes SCHEMA.md, manifest.json, validates public/, rotates last 3 good versions."""
import json, os, sys, glob, shutil, datetime as dt, re
sys.path.insert(0, os.path.dirname(__file__))
from _common import ROOT, OUT, ASOF, PLANT
st = json.load(open(os.path.join(ROOT, ".cache", "build_state.json")))
REG, CHECKS, MM = st["registry"], st["checks"], st["mismatches"]
GEN = "2026-12-12T17:50:00Z"
SYNCS = {"consumption_daily": ("817c97dd-2bd5-4335-b778-6316e06b6570", "6b1d870718d083fc09824bdc"),
         "materials": ("4302cd07-8d00-4f43-9ae6-18fe438840c4", "6b1d875918d083fc09824bdd"),
         "facts_bundle": ("e1e55fb7-1382-4869-8547-c5e93bf8487c", "6b1d87cd18d083fc09824bde")}
S = ["# public/data SCHEMA (v5)", "",
 "Source: Neon `neondb.public` through Context Flow (fresh syncs on 2026-12-12). Plant HZL_DEMO_01 only, material types ZSPR and ZSPN, no all-plants rows. Data as of **%s** (latest month-end in Neon).  " % ASOF,
 "Every file is `{file, asOf, columns[], rows[][]}` (compact JSON, dates YYYY-MM-DD, missing = null) except `dims.json` (object of lists) and `manifest.json`.",
 "Quantity rows carry `uom` (EA, L, SET); quantities are never added across uoms. Value is INR. `*` = assumed, HZL to confirm. PR, mail, push and the HZL environment: **Simulated - not connected**.", "",
 "## Rules applied", "- Idle-day bands from the last 261 issue to the as-of date: Active 0-90, SM 91-180, NM 181-365, Obsolete >365*. Rules beat source flags; mismatches are in `materials.json` (`class_mismatch`, `status_mismatch`, `dim_class_mismatch`).",
 "- Overstock: available > 1.5 x max stock. Excess = available - max, overstock items only. Understock/critical shortage split follows the source flag* (no documented split rule).",
 "- FY April-March; halves Apr-Sep (H1) and Oct-Mar (H2). Net consumption = 261 issues - 262 returns, daily, 0 when none.",
 "- 5 material codes (HZL1900001-5) have no stock row: kept in `materials.json` (has_stock=false, in_totals=false), excluded from all totals.",
 "- Neon `test_case_labels` (71 rows) is for scoring only and is not published.", "",
 "## Files", "", "| file | rows | purpose |", "|---|---|---|"]
for r in REG: S.append("| %s | %d | %s |" % (r["file"], r["rows"], r["purpose"].replace("|", "/")))
for r in REG:
    S += ["", "### %s" % r["file"], "- Purpose: %s" % r["purpose"], "- Grain: %s" % r["grain"], "- Rows: %d" % r["rows"], "- Source tables: %s" % r["sources"]]
    if r["caveats"]: S.append("- Caveats: %s" % r["caveats"])
    if r["fields"]:
        S.append("- Fields: " + ", ".join("`%s` (%s)" % (k, v) for k, v in r["fields"].items()))
S += ["", "## Known mismatches (rules vs flags)", "```", json.dumps(MM), "```",
      "`dim_class_vs_rule_class` = 5 are the no-stock codes (no movement, so no rule class). `available_vs_snapshot_closing_diff_lines` = 0."]
open(os.path.join(OUT, "SCHEMA.md"), "w").write("\n".join(S) + "\n")

# ---- validation ----
bad = []
FORBID = re.compile(r"(password|secret|token|postgres(ql)?://|select\s.+\sfrom\s|sap|vedanta|test_case_label|scoring_label)", re.I)
files = []
for r in REG:
    p = os.path.join(OUT, r["file"]); d = json.load(open(p))
    n = len(d["rows"]) if "rows" in d and isinstance(d["rows"], list) and "columns" in d else r["rows"]
    if n != r["rows"]: bad.append("rowcount " + r["file"])
    if os.path.getsize(p) > 15 * 1024 * 1024: bad.append("too big " + r["file"])
    txt = open(p).read()
    if FORBID.search(txt.replace("data_origin", "")): bad.append("forbidden content " + r["file"] + ": " + FORBID.search(txt).group(0))
    if "plant_id" in d.get("columns", []) and any(x != PLANT for x in {row[d["columns"].index("plant_id")] for row in d["rows"]}): bad.append("plant " + r["file"])
    if "ALL_PLANTS" in txt: bad.append("ALL_PLANTS " + r["file"])
    files.append({"file": r["file"], "rows": r["rows"], "bytes": os.path.getsize(p), "source": "Neon neondb.public via Context Flow"})
CHECKS.append({"name": "validate: parse, rowcounts, size<15MB, no forbidden content, no all-plants rows", "ok": not bad, "detail": "; ".join(bad) or "ok"})
for f in glob.glob(os.path.join(OUT, "**", "*"), recursive=True):
    if os.path.isfile(f) and f.endswith((".csv", ".sql", ".env")): bad.append("raw/sql file in public " + f)
manifest = {"version": 5, "generatedAt": GEN, "asOfDate": ASOF, "plant": PLANT, "materialTypes": ["ZSPR", "ZSPN"],
 "dataLabel": "HZL_DEMO_01 spares (ZSPR/ZSPN) - Neon demo data via Context Flow; simulated POC figures, not actual HZL performance",
 "disclaimer": "Simulated POC data from a Neon demo database. PR, mail, push notifications and the HZL environment: Simulated - not connected. Assumptions marked * are for HZL to confirm.",
 "refresh": {"schedule": "daily 06:00 IST (assumed*, HZL to confirm)", "lastRefresh": GEN, "nextRefresh": "2026-12-13T06:00:00+05:30", "mode": "Simulated - scheduler not connected"},
 "source": {"database": "Neon neondb.public", "via": "Context Flow", "syncs": {k: {"syncId": v[0], "assetId": v[1]} for k, v in SYNCS.items()}},
 "ruleMismatches": MM, "checks": CHECKS, "files": files}
json.dump(manifest, open(os.path.join(OUT, "manifest.json"), "w"), indent=1)
failed = [c for c in CHECKS if not c["ok"]] + [{"bad": b} for b in bad]
print("FAILED:" if failed else "ALL OK", failed)
if failed: sys.exit(1)
# keep last 3 good versions (git-ignored)
vd = os.path.join(ROOT, ".cache", "versions"); os.makedirs(vd, exist_ok=True)
dst = os.path.join(vd, GEN.replace(":", "")); shutil.copytree(OUT, dst, dirs_exist_ok=True)
for old in sorted(os.listdir(vd))[:-3]: shutil.rmtree(os.path.join(vd, old))
