"""Validate the T3 build: every public file parses, manifest row counts match, no forbidden content
under public/, and key totals reconcile. Exits non-zero on failure."""
import os, sys, json, re, glob
sys.path.insert(0, os.path.dirname(__file__))
from t3_lib import OUT, ROOT

FORBIDDEN = [re.compile(r"\bselect\b.+\bfrom\b", re.I), re.compile(r"postgres://", re.I),
             re.compile(r"password|secret|api[_-]?key", re.I),
             re.compile(r"\bSAP\b|\bERP\b")]
# allow the word "Neon" and "Context Flow" as named source; forbid connection strings / ERP names only.
ALLOW = re.compile(r"Neon neondb\.public|neondb\.public via", re.I)
OBJECT_FILES = {"dims.json"}

fail = 0

def err(msg):
    global fail
    fail += 1
    print("FAIL", msg)

# 1. parse all public/data json
files = [f for f in glob.glob(os.path.join(OUT, "*.json"))]
for f in files:
    try:
        json.load(open(f))
    except Exception as e:
        err("parse %s: %s" % (os.path.basename(f), e))

# 2. manifest row counts
man = json.load(open(os.path.join(OUT, "manifest.json")))
for ff in man["files"]:
    p = os.path.join(OUT, ff["file"])
    if not os.path.exists(p):
        err("manifest lists missing %s" % ff["file"]); continue
    if ff["file"] in OBJECT_FILES:
        continue  # object-of-lists files carry an item count, not a row array
    d = json.load(open(p))
    rc = len(d["rows"]) if "columns" in d else (len(d.get("rows", [])) if isinstance(d.get("rows"), list) else 1)
    if "rows" in ff and ff["rows"] != rc:
        err("rowcount %s manifest=%s actual=%s" % (ff["file"], ff["rows"], rc))

# 3. forbidden content in public/ (SQL, ERP names, labels, secrets)
for f in glob.glob(os.path.join(ROOT, "public", "**", "*"), recursive=True):
    if not os.path.isfile(f):
        continue
    txt = open(f, errors="ignore").read()
    for pat in FORBIDDEN:
        mobj = pat.search(txt)
        if not mobj:
            continue
        seg = txt[max(0, mobj.start() - 20):mobj.start() + 20]
        if pat.pattern.startswith(r"\bselect") and not ALLOW.search(txt):
            err("possible SQL in %s near: %s" % (os.path.basename(f), seg))
        elif "SAP" in pat.pattern or "ERP" in pat.pattern:
            err("ERP/source token in %s: %s" % (os.path.basename(f), seg))
        elif "password" in pat.pattern or "postgres" in pat.pattern:
            err("secret/connstring in %s: %s" % (os.path.basename(f), seg))

# 4. reconciliations
def L(n):
    d = json.load(open(os.path.join(OUT, n + ".json")))
    import pandas as pd
    return pd.DataFrame(d["rows"], columns=d["columns"]) if "columns" in d else d

import pandas as pd
m = L("materials")
live = m[m.in_totals == True]
inv_total = round(float(live.inventory_value_inr.sum()), 0)
# area3 SM+NM+OBS value subset
a3 = L("insight_sm_nm_obsolete")
idle_val = round(float(a3.value_inr.sum()), 0)
if idle_val > inv_total:
    err("area3 idle value %s exceeds inventory %s" % (idle_val, inv_total))
# area2 flagged all have reasons
a2 = L("insight_stock_status")
if a2.reason.isna().any() or (a2.reason == "").any():
    err("area2 rows missing reason")
# area14 has 13 kpis
a14 = L("insight_kpis")
if len(a14) != 13:
    err("area14 not 13 KPIs: %d" % len(a14))
# labels never under public/
if glob.glob(os.path.join(ROOT, "public", "**", "*label*"), recursive=True):
    err("label file under public/")

print("inventory total INR", inv_total, "| idle (SM+NM+OBS) value", idle_val)
print("VALIDATION", "OK" if fail == 0 else "FAILED (%d)" % fail)
sys.exit(1 if fail else 0)
