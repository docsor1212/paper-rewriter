# -*- coding: utf-8 -*-
"""test_v64000 — v6.4.0 报告交互纵深（长报告锚点目录：纯 HTML 零 JS/打印隐藏）。"""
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

def _long_detect():
    hxt_core.clear_pattern_cache()
    text = "综上所述，本研究多措并举提质增效，值得注意的是该方法具有重要意义。此外还深入探讨其机制。进而形成完整链条。" * 8
    r = hxt_core.scan(text, source_ext=".txt")
    r["sentence_attrib"] = [{"i": i, "score": 30 + i % 50, "level": "中",
                             "top": "zh_eightleg", "text": "句%d" % i} for i in range(12)]
    return reporter.render_detect(text, r, source="demo.txt")

def test_toc():
    html = _long_detect()
    check("t.目录注入", "本页目录" in html)
    check("t.锚点链接", "href='#sec0'" in html)
    check("t.id 对齐", "id='sec0'" in html)
    check("t.打印隐藏", ".toc { display: none; }" in html)
    check("t.暗色变量共存", "prefers-color-scheme: dark" in html)

def test_short_no_toc():
    short = reporter.render_batch_summary([["a.txt", 80, 20, "PASS", "-75%"]])
    check("s.短报告无目录", "本页目录" not in short)
    # 边界：恰好达到 toc_min_cards
    body = "".join("<div class='card'><h2>节%d</h2><p>x</p></div>" % i for i in range(6))
    page = reporter._page("测试", body)
    check("s.达阈值即注入", "本页目录" in page)
    body5 = "".join("<div class='card'><h2>节%d</h2><p>x</p></div>" % i for i in range(5))
    page5 = reporter._page("测试", body5)
    check("s.低于阈值不注入", "本页目录" not in page5)

if __name__ == "__main__":
    test_toc()
    test_short_no_toc()
    print("\n== test_v64000: PASS=%d FAIL=%d" % (len(PASS), len(FAIL)))
    sys.exit(1 if FAIL else 0)
