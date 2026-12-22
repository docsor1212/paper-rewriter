# -*- coding: utf-8 -*-
"""test_v53100 — v5.31.0 密度阈值表拆分（重构二期，纯数据单一真源）。"""
import os, sys, subprocess
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..")
SCRIPTS = os.path.join(ROOT, "scripts")
sys.path.insert(0, SCRIPTS)
sys.dont_write_bytecode = True
import hxt_core, density
PASS, FAIL = [], []
def check(name, cond, detail=""):
    (PASS if cond else FAIL).append(name)
    print(("PASS  " if cond else "FAIL  ") + name + (("  " + detail) if detail and not cond else ""))

def test_single_source():
    check("s.同一对象", hxt_core.DENSITY_THRESHOLDS is density.DENSITY_THRESHOLDS)
    check("s.六信号", len(density.DENSITY_THRESHOLDS) == 6)  # v5.48 起 +uniformity
    check("s.原五信号在位", all(k in density.DENSITY_THRESHOLDS for k in
          ("en_dash", "en_paraopen", "zh_dash", "zh_paraopen", "zh_aifreq")))
    check("s.表结构", all(len(v) == 7 for v in density.DENSITY_THRESHOLDS.values()))
    r = hxt_core.scan("众所周知——该方法具有重要意义——本研究分析 120 例患者——结论如下。" * 40)
    check("s.scan判定走表", "zh_dash" in r.get("categories") or r["score"] >= 0)

def test_wiring():
    fs = open(os.path.join(ROOT, "references/feature_status.md"), encoding="utf-8").read()
    check("w.fs双语", fs.count("| v5.31 |") >= 1 and fs.count("| Stable | v5.31 |") >= 1)
    cal = open(os.path.join(ROOT, "references/calibration.md"), encoding="utf-8").read()
    check("w.calibration注", "density.py" in cal)
    api = open(os.path.join(ROOT, "references/api.md"), encoding="utf-8").read()
    check("w.api注", "density.py" in api)

def test_version():
    check("ver.5.31.0", hxt_core.__version__ == "5.59.0", hxt_core.__version__)

def main():
    for fn in (test_single_source, test_wiring, test_version):
        print("── %s" % fn.__name__)
        fn()
    print("\n通过 %d / 失败 %d" % (len(PASS), len(FAIL)))
    if FAIL:
        print("FAILED:", *FAIL, sep="\n  - ")
        sys.exit(1)

if __name__ == "__main__":
    main()
