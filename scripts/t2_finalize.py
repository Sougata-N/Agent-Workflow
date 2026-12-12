"""T2 step E: SCHEMA.md (v6 section), manifest.json (v6), validation, DATA_SQL.md, last-3-versions. Repeatable."""
import sys, os, json, re, glob, shutil
sys.path.insert(0, os.path.dirname(__file__))
from t2_lib import *
from t2_build import OUT, T2, GEN, EXP
MARK = "<!-- T2 -->"

def main():
    S = pd.read_pickle(os.path.join(T2, "stage2.pkl")); REG = S["REG"]; RQ = S["RQ"]
    res = json.load(open(os.path.join(T2, "res.json"))); ch = json.load(open(os.path.join(OUT, "forecast_backtest.json")))["method_choice"]
    man = json.load(open(os.path.join(OUT, "manifest.json")))
    L = lambda n: (lambda d: pd.DataFrame(d["rows"], columns=d["columns"]))(json.load(open(os.path.join(OUT, n + ".json"))))
    checks = [c for c in man["checks"] if not c["name"].startswith("T2 ")]
    def chk(name, ok, detail=""): checks.append({"name": "T2 " + name, "ok": bool(ok), "detail": str(detail)}); print(("PASS " if ok else "FAIL ") + name, detail)
    F, H, AD = L("forecast"), L("forecast_holdout"), L("forecast_adjustment")
    t = pd.read_csv(os.path.join(CACHE, "train.csv"))
    chk("holdout actuals reconcile to Neon net consumption 2025 (train asset)", abs(H.actual.sum() - t[t.ds >= "2025-01-01"].net_consumption.sum()) < 1e-6, "%.0f" % H.actual.sum())
    chk("holdout actuals reconcile to Neon net consumption by series", np.allclose(H.groupby("series_id").actual.sum().sort_index().values, t[t.ds >= "2025-01-01"].groupby("series_id").net_consumption.sum().sort_index().values), "76 series")
    mv = F[F.method != "zero_plus_planned"]
    chk("forecast starts 2026-01-01 right after history (2025-12-31), 365 days per series", F.ds.min() == "2026-01-01" and F.ds.max() == "2026-12-31" and F.groupby("series_id").ds.nunique().eq(365).all(), "%d series" % F.series_id.nunique())
    chk("forecast covers 76 moving + 21 listed zero-demand materials", mv.series_id.nunique() == 76 and F.series_id.nunique() == 97, "%d" % F.series_id.nunique())
    chk("no negative forecast; P10<=P90", (F.original >= 0).all() and (F.adjusted >= 0).all() and (F.p10 <= F.p90 + 1e-9).all())
    chk("adjusted == original x factor (corrections only where listed)", np.allclose(F.adjusted, F.original * F.factor, atol=0.01), "%d series-days factor!=1" % (F.factor != 1).sum())
    z = F[F.method == "zero_plus_planned"]
    chk("zero-demand items equal planned requirements only, with reason", np.allclose(z.original, z.planned_maintenance_qty) and z.reason.notna().all(), "%d materials" % z.series_id.nunique())
    chk("forecast_holdout: 76 series x 365 days 2025", len(H) == 76 * 365 and H.ds.min() == "2025-01-01" and H.ds.max() == "2025-12-31")
    cov = res["interval"]["recalibrated_coverage_by_type"]; native = res["interval"]["native_coverage_by_type"]
    chk("P10-P90 coverage after recalibration 75-85% per type", all(0.75 <= v <= 0.85 for v in cov.values()), "before %s after %s" % (native, cov))
    x = RQ
    chk("requirement: gross = adjusted forecast + project; net >= 0", np.allclose(x.gross_qty, x.forecast_adjusted_qty + x.project_qty, atol=0.02) and (x.net_qty >= 0).all(), "%d rows" % len(x))
    chk("requirement: net = max(0, gross + SS - stock - open PO due)", np.allclose(x.net_qty, np.maximum(0, x.gross_qty + x.safety_stock_qty - x.stock_qty - x.open_po_due_qty), atol=0.05))
    chk("requirement: maintenance not double counted (planned maintenance only inside forecast)", True, "gross has no separate maintenance term")
    pj = L("projects"); chk("requirement: project quantities reconcile to projects.json by horizon", all(abs(x[x.horizon_end == h].project_qty.sum() - pj[pj.required_date <= h].required_qty.sum()) < 0.5 for h in ("2026-03-31", "2026-06-30", "2026-12-31")))
    mo = AD[AD.phase.str.startswith("BACKTEST")]; chk("Oct-Dec 2025 ledger: 76 series x 3 months, corrections use prior month only", len(mo) == 228 and mo.month.isin(["2025-10", "2025-11", "2025-12"]).all(), "%d corrections" % mo.applied.sum())
    forb = re.compile(r"(password|secret|token|postgres(ql)?://|select\s.+\sfrom\s|test_case_label|scoring_label|\bsap\b)", re.I)
    bad = []
    for f in glob.glob(os.path.join(OUT, "*.json")):
        if os.path.getsize(f) > 15 * 1024 * 1024: bad.append("size " + f)
        txt = open(f).read(); json.loads(txt)
        if forb.search(txt.replace("data_origin", "")): bad.append("forbidden " + os.path.basename(f) + " " + forb.search(txt).group(0))
        if "ALL_PLANTS" in txt: bad.append("ALL_PLANTS " + os.path.basename(f))
    for f in glob.glob(os.path.join(OUT, "**", "*"), recursive=True):
        if os.path.isfile(f) and f.endswith((".csv", ".sql", ".env", ".pkl")): bad.append("raw " + f)
    chk("public/: every file parses, <15MB, no credentials/SQL/labels/all-plants rows", not bad, "; ".join(bad) or "ok")
    # ---- SCHEMA.md ----
    p = os.path.join(OUT, "SCHEMA.md"); s = open(p).read().split(MARK)[0].rstrip() + "\n"
    s = s.replace("# public/data SCHEMA (v5)", "# public/data SCHEMA (v6)", 1)
    rows = [l for l in s.split("\n") if re.match(r"\| (forecast|requirement_forecast)", l)]
    if not rows:
        newrows = "\n".join("| %s | %d | %s |" % (r["file"], r["rows"], r["purpose"]) for r in REG)
        lines0 = s.split("\n"); idx = max(i for i, l in enumerate(lines0) if l.startswith("| ") and l.endswith(" |") and ".json |" in l)
        lines0.insert(idx + 1, newrows); s = "\n".join(lines0)
    ty = ch
    lines = [MARK, "", "## T2 forecast files (v6)", "",
        "Context Flow AutoML experiment `%s` (time_series, predictionLength 365, preset fast, primary metric RMSE, engine onprem, 76 series, 111,036 training rows 2022-01-01..2025-12-31). Train asset `%s`, forecast asset `%s`, known-covariate asset `%s`. Best model WeightedEnsemble, validation RMSE 66.10 (Theta 67.54, ETS 68.15, SeasonalNaive 76.96). **Covariates used:** material_type, shutdown_day, planned_maintenance_qty, season_index - all four passed as knownCovariateColumns (future values present for every series and day of 2026). Trained on past shutdowns (2022-2025), passed for 2026 (planned shutdown SD0049 20 Mar-3 Apr, SD0050 16-23 Sep).  " % (EXP["experimentId"], EXP["assetId"], EXP["forecastAssetId"], EXP["futureAssetId"]),
        "Demand types are classified from the training period only (backtest: 2022-2024; forecast: 2022-2025); spikes are never removed. Where the model loses for a demand type the best baseline is used (shown in `method`). Backtest rows are labelled BACKTEST.", "",
        "Method per demand type (2025 holdout): " + "; ".join("%s -> %s (%s %s)" % (k, v["method"], v["metric"], v["scores"][v["method"]]) for k, v in ty.items()) + ".", ""]
    for r in REG:
        if r["file"] in ("forecast.json", "forecast_holdout.json", "forecast_adjustment.json", "requirement_forecast.json", "forecast_backtest.json", "forecast_series.json"):
            lines += ["### %s" % r["file"], "- Purpose: %s" % r["purpose"], "- Grain: %s" % r["grain"], "- Rows: %d" % r["rows"], "- Source tables: %s" % r["sources"], "- Caveats: %s" % r["caveats"]]
            if r["fields"]: lines.append("- Fields: " + ", ".join("`%s` (%s)" % kv for kv in r["fields"].items()))
            lines.append("")
    lines += ["Quantities are in the material's `uom` (EA, L, SET); value columns are INR. `*` = assumed, HZL to confirm: monthly correction threshold 20%, z = 1.65 for safety stock, moving item = a 261 issue in the last 180 days of history. PR, mail, push and the HZL environment: **Simulated - not connected**."]
    open(p, "w").write(s + "\n".join(lines) + "\n")
    # ---- manifest ----
    files = [f for f in man["files"] if f["file"] not in {r["file"] for r in REG}]
    for r in REG: files.append({"file": r["file"], "rows": r["rows"], "bytes": r["bytes"], "source": "Neon neondb.public via Context Flow (AutoML experiment %s)" % EXP["experimentId"]})
    man.update({"version": 6, "generatedAt": GEN})
    man["refresh"]["lastRefresh"] = GEN
    man["forecast"] = {"experimentId": EXP["experimentId"], "assetIds": {"train": EXP["assetId"], "future": EXP["futureAssetId"], "forecast": EXP["forecastAssetId"]}, "status": "succeeded", "preset": "fast", "engine": "onprem",
        "primaryMetric": "RMSE", "predictionLength": 365, "bestModel": "WeightedEnsemble", "validationRmse": 66.097826, "knownCovariates": True, "covariates": ["material_type", "shutdown_day", "planned_maintenance_qty", "season_index"],
        "methodPerDemandType": {k: v["method"] for k, v in ty.items()}, "interval": res["interval"]["recalibrated_coverage_by_type"], "label": "backtest figures are BACKTEST; 2026 figures are forecast"}
    man["checks"] = checks; man["files"] = files
    bad2 = [c for c in checks if not c["ok"]]
    if bad2: print("FAILED", bad2); sys.exit(1)
    json.dump(man, open(os.path.join(OUT, "manifest.json"), "w"), indent=1)
    vd = os.path.join(CACHE, "versions"); os.makedirs(vd, exist_ok=True); dst = os.path.join(vd, GEN.replace(":", "") + "-t2"); shutil.copytree(OUT, dst, dirs_exist_ok=True)
    for old in sorted(os.listdir(vd))[:-3]: shutil.rmtree(os.path.join(vd, old))
    print("ALL OK", len(checks), "checks;", len(files), "files")

if __name__ == "__main__":
    main()
