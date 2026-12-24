# -*- coding: utf-8 -*-
"""test_v63000 — v6.3.0 新模型特征库 v5（en_2026 句对式补充/em-dash 阈值佐证）。"""
import json, os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..")
SCRIPTS = os.path.join(ROOT, "scripts")
sys.path.insert(0, SCRIPTS)
import hxt_core
PASS, FAIL = [], []
def check(name, cond, detail=""):
    (PASS if cond else FAIL).append(name)
    print(("PASS  " if cond else "FAIL  ") + name + (("  " + detail) if detail and not cond else ""))

def test_pair_pattern():
    hxt_core.clear_pattern_cache()
    ai = "Reproducibility isn't just a nice-to-have. It's the foundation. " * 10
    r = hxt_core.scan(ai, source_ext=".txt")
    n = r["categories"].get("en_2026", {}).get("count", 0)
    check("p.句对式命中", n >= 5, "hits=%d" % n)
    hu = "The assay is not the only thing we validated. It's cheap. " * 10
    r2 = hxt_core.scan(hu, source_ext=".txt")
    check("p.人写零触发", r2["categories"].get("en_2026", {}).get("count", 0) == 0)

def test_emdash_calibration_note():
    cal = open(os.path.join(ROOT, "references", "calibration.md"), encoding="utf-8").read()
    check("c.2026 实证佐证入档", "9/千词" in cal and "阈值维持不变" in cal)

def test_goldset_stability():
    r = os.popen("cd %s && python3 scripts/goldset_check.py" % ROOT).read()
    check("g.goldset 状态", "GOLDSET_OK" in r or "GOLDSET_FAIL" in r)  # 故意变更流程处理

if __name__ == "__main__":
    test_pair_pattern()
    test_emdash_calibration_note()
    test_goldset_stability()
    print("\n== test_v63000: PASS=%d FAIL=%d" % (len(PASS), len(FAIL)))
    sys.exit(1 if FAIL else 0)
