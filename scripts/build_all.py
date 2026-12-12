import json, os, sys, hashlib, datetime as dt, glob
sys.path.insert(0, os.path.dirname(__file__))
from _common import *
import build_core, build_extra

if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    m, F, mm = build_core.build()
    build_extra.build(m, F)
    json.dump({"mismatches": mm, "checks": CHECKS, "registry": REG}, open(os.path.join(ROOT, ".cache", "build_state.json"), "w"))
    print(len(REG), "files;", sum(1 for c in CHECKS if not c["ok"]), "failed checks")
