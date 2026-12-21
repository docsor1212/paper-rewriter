# -*- coding: utf-8 -*-
"""test_v55700 — v5.57.0 收官对账+性能纵深（线性复杂度护栏/faq 三条/v6 候选清单）。"""
import os, sys, time, subprocess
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
    # 线性复杂度护栏：1MB 中文 <15s（实测 ~1.7s，护栏留 8x 余量防回归）
    hxt_core.clear_pattern_cache()
    para = ("综上所述，本研究通过多措并举提质增效，值得注意的是该方法具有重要意义。\n\n")
    text = (para * (1024 * 1024 // len(para) + 1))[:1024 * 1024]
    t0 = time.time()
    r = hxt_core.scan(text)
    dt = time.time() - t0
    check("p.1MB 中文护栏", dt < 15 and r["score"] >= 0, "%.2fs" % dt)

def test_faq_entries():
    faq = open(os.path.join(ROOT, "references", "faq.md"), encoding="utf-8").read()
    check("f.Q20 均一信号", "Q20" in faq and "structural_uniformity" in faq)
    check("f.Q21 MCP", "Q21" in faq and "mcp_server.py" in faq)
    check("f.Q22 性能基线", "Q22" in faq and "线性复杂度" in faq)

def test_v6_candidates():
    p = os.path.join(ROOT, "tests", "dev_notes", "v6_candidates.md")
    check("v.v6 清单在位", os.path.exists(p))
    body = open(p, encoding="utf-8").read() if os.path.exists(p) else ""
    check("v.三项候选", all(k in body for k in ("拆分二期", "缓存升级", "MCP 工具面扩展")))
    check("v.实验结论留档", "非重叠消费" in body)

def test_doc_versions_locked():
    en = open(os.path.join(ROOT, "SKILL.md"), encoding="utf-8").read()
    zh = open(os.path.join(ROOT, "SKILL_ZH.md"), encoding="utf-8").read()
    import re
    m_en = re.search(r"## Feature status \((v[\d.]+)\)", en)
    m_zh = re.search(r"\*\*功能状态（(v[\d.]+)）\*\*", zh)
    check("d.双文档同版", m_en and m_zh and m_en.group(1) == m_zh.group(1))
    check("d.与引擎同版", m_en.group(1) == "v" + hxt_core.__version__)

if __name__ == "__main__":
    test_perf_guard()
    test_faq_entries()
    test_v6_candidates()
    test_doc_versions_locked()
    print("\n== test_v55700: PASS=%d FAIL=%d" % (len(PASS), len(FAIL)))
    sys.exit(1 if FAIL else 0)
