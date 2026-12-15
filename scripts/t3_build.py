"""T3 orchestrator: run areas 1-17, then update SCHEMA.md and manifest.json."""
import os, sys, json, datetime as dt
sys.path.insert(0, os.path.dirname(__file__))
from t3_lib import *
import t3_insights_a as A, t3_insights_b as B, t3_insights_c as C, t3_insights_d as D
import t3_insights_e as E, t3_insights_f as Fm, t3_insights_g as G, t3_insights_h as H
import t3_insights_i as I


def run():
    m = L("materials"); f = L("forecast"); sh = L("stock_history")
    bt = Lobj("forecast_backtest")
    A.area1(m, f, sh)
    A.area2(m)
    A.area3(m)
    pred = B.area4(m, f)
    pr_advice = C.area5(m, f)
    C.area6(m)
    qa_a, qa_b = I.area_qa(m)
    D.area7(m, pr_advice, pred, qa_a)
    D.area8(m)
    rop_review = D.area9(m)
    dupes = E.area10(m)
    _savings_df, savings = E.area11(m, pr_advice)
    E.area12(m)
    Fm.area13()
    kpis = G.area14(m, bt, rop_review, dupes, pr_advice, savings)
    H.area15(m, kpis)
    H.area16(kpis)
    H.area17(m, pr_advice, pred, dupes)
    update_docs()
    print(len(REG), "insight files;", sum(1 for c in CHECKS if not c["ok"]), "failed checks")


T1T2_ORDER = ["materials", "inventory_summary", "stock_wh", "stock_history", "kpis", "reorder", "plan_vs_actual",
    "consumption_daily", "dims", "categories", "prs", "pos", "grs", "lead_times", "pipeline_open_pos", "shutdowns",
    "shutdown_schedule", "seasonality", "maintenance_orders", "maintenance_requirements", "projects", "rop_history",
    "budgets", "initiatives", "insurance", "obsolete_since", "forecast", "forecast_holdout", "forecast_adjustment",
    "requirement_forecast", "forecast_backtest", "forecast_series"]
INSIGHT_ORDER = ["insight_inventory_forecast", "insight_stock_status", "insight_sm_nm_obsolete", "insight_predicted_sm_nm",
    "insight_pr_advice", "insight_criticality_score", "insight_alerts", "insight_mrp_eligibility", "insight_rop_review",
    "insight_duplicates", "insight_savings", "insight_opportunity", "insight_budget_vs_actual", "insight_kpis",
    "insight_now_vs_baseline", "insight_variable_pay", "insight_poc", "insight_forecast_caveats"]
# insight_forecast_caveats is an addendum, not one of the 17 checklist areas
AREA_LABEL = {n: "Area %d." % i for i, n in enumerate(INSIGHT_ORDER[:17], 1)}
AREA_LABEL["insight_forecast_caveats"] = "Forecast caveats (T2 QA findings)."


def _rowcount(name):
    if name == "dims":
        d = json.load(open(os.path.join(OUT, "dims.json")))
        return sum(len(v) for v in d.values() if isinstance(v, list))
    d = json.load(open(os.path.join(OUT, name + ".json")))
    if "columns" in d:
        return len(d["rows"])
    if "rows" in d and isinstance(d["rows"], list):
        return len(d["rows"])
    return 1


def update_docs():
    import re as _re
    reg = {r["file"][:-5]: r for r in REG}
    area_no = AREA_LABEL
    # Start from the committed T1/T2 SCHEMA, strip any previously-appended T3 content (idempotent).
    old = _committed_schema()
    old = _re.split(r"\n## Insight files \(T3\)", old)[0].rstrip() + "\n"
    # drop any insight rows already present in the files table, so a rebuild on top of a T3 commit does not duplicate them
    old = "\n".join(l for l in old.splitlines() if not _re.match(r"\|\s*insight_\w+\.json\s*\|", l)) + "\n"
    old = _re.sub(r"SCHEMA \(v\d+\)", "SCHEMA (v7)", old, count=1)
    if "T3 insights added" not in old:
        old = old.replace("fresh syncs on 2026-12-12", "fresh syncs on 2026-12-12; T3 insights added 2026-12-13", 1)
    # 1) add insight rows to the first '## Files' pipe-table (before the first '### ' section)
    first_sec = old.find("\n### ")
    table_part, rest = old[:first_sec], old[first_sec:]
    add_rows = []
    for n in INSIGHT_ORDER:
        d = json.load(open(os.path.join(OUT, n + ".json")))
        purpose = reg.get(n, {}).get("purpose", "").split(" - ")[0].replace("|", "/")
        add_rows.append("| %s.json | %d | %s |" % (n, _rowcount(n), purpose))
    table_part = table_part.rstrip() + "\n" + "\n".join(add_rows) + "\n"
    # 2) append a per-file section for every insight TABLE file (object files get a short note)
    secs = ["\n## Insight files (T3)\n",
            "Computed by script from the published data and the forecast; rules beat source flags. Each insight row carries its reason. `*` = assumed, HZL to confirm. Labels (`scoring/test_case_labels.json`) are used only to score areas 3/4/10 and are never published.\n"]
    for n in INSIGHT_ORDER:
        d = json.load(open(os.path.join(OUT, n + ".json")))
        r = reg.get(n, {})
        secs.append("### %s.json" % n)
        secs.append("- Purpose: %s %s" % (area_no[n], r.get("purpose", "")))
        secs.append("- Grain: %s" % r.get("grain", "one object"))
        if "columns" in d:
            secs.append("- Rows: %d" % len(d["rows"]))
            secs.append("- Source tables: %s" % r.get("sources", "Derived from Neon data via Context Flow"))
            secs.append("- Caveats: %s" % (r.get("caveats", "") or "none"))
            secs.append("- Fields: " + ", ".join("`%s` (%s)" % (c, t) for c, t in r.get("fields", {}).items()))
        else:
            secs.append("- Rows: 1 (object, not a row table)")
            secs.append("- Source tables: %s" % r.get("sources", "Derived from Neon data via Context Flow"))
            secs.append("- Caveats: %s" % (r.get("caveats", "") or "none"))
        secs.append("")
    open(os.path.join(OUT, "SCHEMA.md"), "w").write(table_part + rest.rstrip() + "\n" + "\n".join(secs) + "\n")

    # manifest.json -> v7
    man = json.load(open(os.path.join(OUT, "manifest.json")))
    man["version"] = 7
    man["generatedAt"] = dt.datetime.utcnow().replace(microsecond=0).isoformat() + "Z"
    man["refresh"]["lastRefresh"] = man["generatedAt"]
    _ist = dt.timezone(dt.timedelta(hours=5, minutes=30))
    _gen = dt.datetime.fromisoformat(man["generatedAt"].replace("Z", "+00:00")).astimezone(_ist)
    _next = _gen.replace(hour=6, minute=0, second=0, microsecond=0)
    man["refresh"]["nextRefresh"] = (_next if _next > _gen else _next + dt.timedelta(days=1)).isoformat()   # next 06:00 IST after this build
    # keep existing T1/T2 files; (re)write the insight entries with fresh row counts
    man["files"] = [ff for ff in man["files"] if ff["file"][:-5] not in INSIGHT_ORDER]
    for n in INSIGHT_ORDER:
        p = os.path.join(OUT, n + ".json")
        man["files"].append({"file": n + ".json", "rows": _rowcount(n), "bytes": os.path.getsize(p),
                             "source": "Derived from Neon data via Context Flow (T3 insights)"})
    # checks: append this run's
    man["checks"] = [c for c in man["checks"] if not c["name"].startswith("T3:")]
    for c in CHECKS:
        man["checks"].append({"name": "T3: " + c["name"], "ok": c["ok"], "detail": c["detail"]})
    man["insights"] = {"areas": 17, "note": "Insights computed from published data and the forecast. Rule-based results and predictions are separated. Labels are scoring only.",
                       "labelScoring": "found/missed/false-alarms for areas 3,4,10 in insight_poc.json"}
    json.dump(man, open(os.path.join(OUT, "manifest.json"), "w"), ensure_ascii=False, allow_nan=False, indent=1)


def _committed_schema():
    """The pristine T1/T2 SCHEMA.md from the last commit, so the T3 append is always idempotent."""
    import subprocess
    try:
        return subprocess.check_output(["git", "-C", ROOT, "show", "HEAD:public/data/SCHEMA.md"], text=True)
    except Exception:
        # fall back to the working copy with any prior T3 content stripped
        import re as _re
        s = open(os.path.join(OUT, "SCHEMA.md")).read()
        return _re.split(r"\n## Insight files \(T3\)", s)[0]


if __name__ == "__main__":
    run()
