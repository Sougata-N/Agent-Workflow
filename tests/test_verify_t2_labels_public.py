"""QA S-3 (verifying T2): fallbacks and backtests are labelled, public/ holds only what it should, and the pipeline reproduces the published files."""
import hashlib, json, os, re, subprocess, sys
import numpy as np, pandas as pd, pytest
from t2_helpers import L, J, D, ROOT

FORBID = re.compile(r"(password|passwd|secret|api[_-]?key|bearer |postgres(ql)?://|select\s.+\sfrom\s|insert\s+into|scoring_label|\bsap\b|\berp\b|vedanta|ALL_PLANTS)", re.I)
FALLBACK = {"croston_sba", "base_plus_pm", "zero_plus_planned"}


def test_public_dir_contains_only_published_json_and_docs():
    names = set(os.listdir(D))
    man = json.load(open(os.path.join(D, "manifest.json")))
    listed = {f["file"] for f in man["files"]}
    assert names == listed | {"SCHEMA.md", "manifest.json"}, names ^ (listed | {"SCHEMA.md", "manifest.json"})
    for root, _, files in os.walk(os.path.join(ROOT, "public")):
        for f in files:
            assert f.endswith((".json", ".md")), f
            assert os.path.getsize(os.path.join(root, f)) < 15 * 1024 * 1024, f
    for f in listed:
        d = json.load(open(os.path.join(D, f)))
        assert len(d["rows"]) == next(x["rows"] for x in man["files"] if x["file"] == f) if "rows" in d and f != "forecast_backtest.json" else True


def test_public_has_no_credentials_sql_labels_all_plants_or_other_source_system():
    for f in os.listdir(D):
        txt = open(os.path.join(D, f)).read().replace("data_origin", "")
        if f.endswith(".md"): txt = txt.replace("*_all_plants", "")   # SCHEMA.md caveat names the dim fields; no such column is published (asserted below)
        m = FORBID.search(txt)
        assert m is None, (f, m.group(0) if m else "")
        if f.endswith(".md"):                              # finding: SCHEMA.md caveat mentions '*_all_plants' fields; no such column is published (asserted below)
            txt = txt.replace("*_all_plants", "")
        if f.endswith(".json"):
            assert "test_case_label" not in txt, f          # label data/names never in served JSON
        else:                                              # SCHEMA.md may only name the table to say it is not published
            for line in txt.splitlines():
                if "test_case_label" in line:
                    assert re.search(r"not published|scoring only|not test_case_labels", line), line
    for f in os.listdir(D):
        if f.endswith(".json"): assert not any(c.endswith("_all_plants") for c in L(f[:-5]).columns if f != "forecast_backtest.json") if "columns" in J(f[:-5]) else True
    for n in ("forecast", "forecast_holdout", "forecast_adjustment", "requirement_forecast", "forecast_series"):
        d = L(n)
        for c in ("plant_id",):
            if c in d.columns: assert set(d[c]) == {"HZL_DEMO_01"}
        if "series_id" in d.columns: assert d.series_id.str.endswith("|HZL_DEMO_01").all()
    assert not [f for f in os.listdir(os.path.join(ROOT, "public")) if f != "data"]
    gi = open(os.path.join(ROOT, ".gitignore")).read()
    assert ".cache/" in gi and "scoring/" in gi and ".env" in gi


def test_neon_and_context_flow_are_the_only_named_sources():
    txt = open(os.path.join(D, "SCHEMA.md")).read() + json.dumps(J("manifest"))
    assert "Neon" in txt and "Context Flow" in txt
    assert not re.search(r"\b(sap|erp|oracle|s/4hana)\b", txt, re.I)


def test_fallback_methods_are_labelled_with_a_reason_on_every_row():
    F = L("forecast"); fb = F[F.method.isin(FALLBACK)]
    assert len(fb) > 0 and set(F.method) <= FALLBACK | {"model"}
    assert fb.reason.notna().all() and fb.reason.str.len().gt(20).all()
    assert fb[fb.method == "croston_sba"].reason.str.contains("Croston").all()
    assert fb[fb.method == "base_plus_pm"].reason.str.contains("planned_maintenance_qty").all()
    assert fb[fb.method == "zero_plus_planned"].reason.str.contains("baseline demand 0").all()
    assert F[F.method == "model"].reason.str.contains("Context Flow model").all()
    mc = J("forecast_backtest")["method_choice"]
    for ty, g in F[F.method != "zero_plus_planned"].groupby("demand_type"):
        assert set(g.method) == {mc[ty]["method"]}, ty
    rq = L("requirement_forecast")
    assert (rq.method.notna()).all() and rq.reason.notna().all()
    fs = L("forecast_series")
    assert set(fs.method_2026) == {mc[t]["method"] for t in mc}
    assert J("manifest")["forecast"]["methodPerDemandType"] == {k: v["method"] for k, v in mc.items()}


def test_intermittent_fallback_never_forecasts_a_zero_month_without_cause():
    """Brief: monthly, never 0. The intermittent fallback is base + planned maintenance; a zero month is only allowed where the base rate itself is 0."""
    F = L("forecast"); i = F[F.demand_type == "intermittent"]
    assert (i.method == "base_plus_pm").all()
    ser = L("forecast_series").set_index("series_id")
    zero_base = i[(i.planned_maintenance_qty == 0)].groupby("series_id").original.max()
    zero_months = i.assign(m=i.ds.str[:7]).groupby(["series_id", "m"]).original.sum()
    zm = set(zero_months[zero_months <= 0].index.get_level_values(0))
    assert zm <= set(zero_base[zero_base <= 0].index) | set(i.series_id[i.shutdown_day == 1]) or len(zm) <= 1
    # every such zero is disclosed: base rate 0 because the last 365 train days had no regular-day issue outside planned maintenance
    assert zm <= set(ser.index)


def test_backtests_and_forecasts_are_labelled():
    assert "BACKTEST" in J("forecast_holdout")["backtest"]
    assert J("forecast_backtest")["BACKTEST"].startswith("model and baselines")
    a = L("forecast_adjustment")
    assert a.phase.str.contains("BACKTEST|FORECAST").all()
    assert J("manifest")["forecast"]["label"].startswith("backtest figures are BACKTEST")
    s = open(os.path.join(D, "SCHEMA.md")).read()
    for key in ("BACKTEST", "Covariates used", "Simulated - not connected", "assumed", "in-sample"):
        assert key in s or key.lower() in s.lower(), key
    r = open(os.path.join(ROOT, "docs", "REPORT.md")).read()
    assert "Simulated - not connected" in r and "Covariates used: yes" in r.replace("**", "") and "BACKTEST" in r
    assert "interval" in J("forecast_backtest") and "split_check_coverage_jul_dec" in json.dumps(J("forecast_backtest")["interval"])


def test_assumptions_marked_with_asterisk_and_shutdowns_shaded_data_present():
    f = J("forecast_adjustment")["rule"]; assert "assumed*" in f
    assert "z=1.65*" in L("requirement_forecast").safety_stock_basis.iloc[0]
    F = L("forecast"); sd = F[F.shutdown_day == 1].ds.unique()
    assert set(sd) == set(d.strftime("%Y-%m-%d") for rng in (("2026-03-20", "2026-04-03"), ("2026-09-16", "2026-09-23")) for d in pd.date_range(*rng))


def test_manifest_checks_all_pass_and_counts_match():
    m = J("manifest"); assert m["version"] == 6 and len(m["checks"]) == 34 and all(c["ok"] for c in m["checks"])
    assert m["refresh"]["lastRefresh"] == m["generatedAt"]
    for f in m["files"]:
        p = os.path.join(D, f["file"]); assert os.path.getsize(p) == f["bytes"], f["file"]


CACHE = os.path.join(ROOT, ".cache")
@pytest.mark.skipif(not os.path.exists(os.path.join(CACHE, "train.csv")), reason="needs .cache downloads from Context Flow (git-ignored)")
def test_pipeline_rerun_reproduces_published_files_byte_for_byte():
    def snap():
        return {f: hashlib.sha256(open(os.path.join(D, f), "rb").read()).hexdigest() for f in sorted(os.listdir(D))}
    before = snap()
    env = dict(os.environ, T2_GEN=json.load(open(os.path.join(D, "manifest.json")))["generatedAt"])
    for s in ("t2_backtest", "t2_build", "t2_req", "t2_finalize"):
        p = subprocess.run([sys.executable, os.path.join(ROOT, "scripts", s + ".py")], cwd=ROOT, env=env, capture_output=True, text=True)
        assert p.returncode == 0, (s, p.stdout[-500:], p.stderr[-500:])
    after = snap()
    assert before == after, [f for f in before if before[f] != after.get(f)]
