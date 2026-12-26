# -*- coding: utf-8 -*-
"""test_v67000 — v6.7.0 收官对账（性能护栏复测/v7 清单/faq Q22 复测+Q24）。"""
import os, sys, time
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..")
SCRIPTS = os.path.join(ROOT, "scripts")
sys.path.insert(0, SCRIPTS)
import hxt_core
PASS, FAIL = [], []
def check(name, cond, detail=""):
    (PASS if cond else FAIL).append(name)
    print(("PASS  " if cond else "FAIL  ") + name + (("  " + detail) if detail and not cond else ""))

def test_perf_guard():
    hxt_core.clear_pattern_cache()
    para = "综上所述，本研究通过多措并举提质增效，值得注意的是该方法具有重要意义。\n\n"
    text = (para * (1024 * 1024 // len(para) + 1))[:1024 * 1024]
    t0 = time.time()
    r = hxt_core.scan(text)
    dt = time.time() - t0
    check("p.1MB 护栏（<25s）", dt < 25 and r["score"] >= 0, "%.2fs" % dt)

def test_docs():
    faq = open(os.path.join(ROOT, "references", "faq.md"), encoding="utf-8").read()
    check("d.Q22 复测数字", "v6.7.0 复测" in faq)
    check("d.Q24 收官条目", "Q24" in faq and "74 行薄壳" in faq)
    v7 = open(os.path.join(ROOT, "tests", "dev_notes", "v7_candidates.md"), encoding="utf-8").read()
    check("d.v7 清单三项", all(k in v7 for k in ("跨模型家族分层", "行为/心理测量", "MCP 纵深")))

def test_second_sprint_markers():
    # 第二程九个守卫测试文件在位
    for t in ("test_v55800", "test_v55900", "test_v60000", "test_v61000",
              "test_v62000", "test_v63000", "test_v64000", "test_v65000",
              "test_v66000", "test_v67000"):
        check("m.%s 在位" % t, os.path.exists(os.path.join(ROOT, "tests", t + ".py")))

if __name__ == "__main__":
    test_perf_guard()
    test_docs()
    test_second_sprint_markers()
    print("\n== test_v67000: PASS=%d FAIL=%d" % (len(PASS), len(FAIL)))
    sys.exit(1 if FAIL else 0)
