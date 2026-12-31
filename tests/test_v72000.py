# -*- coding: utf-8 -*-
"""test_v72000 — v7.2.0 报告前端 2026 吸收（零 JS popover/scroll-driven/响应式）。"""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..")
SCRIPTS = os.path.join(ROOT, "scripts")
sys.path.insert(0, SCRIPTS)
import reporter, hxt_core
PASS, FAIL = [], []
def check(name, cond, detail=""):
    (PASS if cond else FAIL).append(name)
    print(("PASS  " if cond else "FAIL  ") + name + (("  " + detail) if detail and not cond else ""))

def _long():
    hxt_core.clear_pattern_cache()
    text = "综上所述，本研究多措并举提质增效，值得注意的是该方向具有重要意义，此外还深入探讨了其作用机制。" * 8
    r = hxt_core.scan(text, source_ext=".txt")
    r["sentence_attrib"] = [{"i": i, "score": 35 + i % 40, "level": "中",
                             "top": "zh_eightleg", "text": "句%d" % i} for i in range(12)]
    return reporter.render_detect(text, r, source="demo.txt")

def test_css_2026():
    h = _long()
    for tok in ("[popover]", "button[popovertarget]", "@supports (animation-timeline: view())",
                "@media (max-width:640px)", "[popover], button[popovertarget] { display: none; }"):
        check("c.%s" % tok[:28], tok in h)
    check("c.零 JS", "<script" not in h)
    check("c.暗色变量共存", "prefers-color-scheme: dark" in h)

def test_popover_markup():
    h = _long()
    check("m.触发器", "popovertarget='report-help'" in h and "id='report-help' popover" in h)
    check("m.口径说明", "报告口径" in h and "非任何官方检测分数" in h)
    short = reporter.render_batch_summary([["a.txt", 80, 20, "PASS", "-75%"]])
    check("m.短报告无浮层 markup", "popovertarget='report-help'" not in short)

if __name__ == "__main__":
    test_css_2026()
    test_popover_markup()
    print("\n== test_v72000: PASS=%d FAIL=%d" % (len(PASS), len(FAIL)))
    sys.exit(1 if FAIL else 0)
