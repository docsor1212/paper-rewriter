# -*- coding: utf-8 -*-
"""test_v54900 — v5.49.0 HTML 报告现代化（原生暗色模式/WCAG 对比度/表格响应式）。

2026 前端基线吸纳：CSS 自定义属性双主题（prefers-color-scheme: dark 媒体块）、
等级色类化（内联 style 无法被主题覆盖——score/badge/档位/foot 全部改类）、
打印媒体块强制浅色（color-scheme: light + 变量复位）、表格窄屏横向滚动。
"""
import os, sys, subprocess
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..")
SCRIPTS = os.path.join(ROOT, "scripts")
sys.path.insert(0, SCRIPTS)
import reporter, hxt_core
PASS, FAIL = [], []
def check(name, cond, detail=""):
    (PASS if cond else FAIL).append(name)
    print(("PASS  " if cond else "FAIL  ") + name + (("  " + detail) if detail and not cond else ""))

def _sample():
    hxt_core.clear_pattern_cache()
    text = "综上所述，本研究多措并举，从设计到实施，从验证到落地，均按方案推进。" * 10
    return text, hxt_core.scan(text, source_ext=".txt")

def test_css_theming():
    css = reporter._CSS
    check("c.双主题变量", ":root{color-scheme:light dark" in css, "")
    check("c.暗色媒体块", "@media (prefers-color-scheme: dark)" in css)
    check("c.暗色底色", "--card:#161b22" in css, "")
    check("c.等级色类", ".lv-low{color:var(--low)}" in css and ".bg-high{background:var(--high)}" in css)
    check("c.打印块保持", "@media print" in css and "color-scheme:light" in css)
    check("c.窄屏表格滚动", "overflow-x:auto" in css)

def test_no_inline_level_colors():
    src = open(os.path.join(SCRIPTS, "reporter.py"), encoding="utf-8").read()
    # 等级/判定色不再以内联 style 进入 HTML（暗色无法覆盖内联）
    for legacy in ("style='color:%s'", "style='background:%s'", "color:#9aa0a6"):
        check("n.无内联等级色 %s" % legacy[:22], legacy not in src)

def test_render_dark_tokens():
    text, r = _sample()
    html = reporter.render_detect(text, r, source="demo.txt")
    for token in ("prefers-color-scheme: dark", "class='score lv-", "class='badge bg-",
                  "pagefoot", "@media print"):
        check("d.render_detect %s" % token[:20], token in html)
    vr = {"ok": True, "violations": [], "warnings": [],
          "stats": {"orig_chars": 100, "new_chars": 90, "length_delta_pct": -10.0}}
    html2 = reporter.render_compare("原句甲。原句乙。", "改句甲。改句乙。", r, r, vr,
                                    voice={"grade": "保持", "drift_len": 0.1,
                                           "ttr_ratio": 1.0, "opener_sim": 0.9, "note": ""})
    check("d.render_compare badge 类", "class='badge bg-" in html2)
    html3 = reporter.render_batch_summary([["a.txt", 80, 20, "PASS", "-75%"]])
    check("d.render_batch 表格", "<table>" in html3)
    prof = {"n_paras": 3, "n_sents": 12,
            "global": {k: {"value": 1.0, "band": "自然"} for k in
                       ("jargon_1k", "sent_cv", "opener_top", "opener_streak")},
            "worst_paras": [], "paras": [], "advice": ["按 style_guide 深改"],
            "stats": {}}
    html4 = reporter.render_style_profile(prof, source="demo.txt")
    check("d.render_style_profile bg 类", "class='badge bg-low'" in html4)

def test_cli_html_smoke():
    # CLI 端到端：detect --html 产物含暗色块（9 消费脚本同源 reporter）
    import tempfile
    td = tempfile.mkdtemp()
    fp = os.path.join(td, "t.txt")
    text, _ = _sample()
    open(fp, "w", encoding="utf-8").write(text)
    out = os.path.join(td, "r.html")
    env = dict(os.environ, PYTHONIOENCODING="utf-8")
    subprocess.run([sys.executable, SCRIPTS + "/detect.py", fp, "--html", out],
                   capture_output=True, text=True, env=env, timeout=120)
    body = open(out, encoding="utf-8").read()
    check("e.detect--html 暗色块", "prefers-color-scheme: dark" in body)
    check("e.detect--html 打印保持", "@media print" in body)

if __name__ == "__main__":
    test_css_theming()
    test_no_inline_level_colors()
    test_render_dark_tokens()
    test_cli_html_smoke()
    print("\n== test_v54900: PASS=%d FAIL=%d" % (len(PASS), len(FAIL)))
    sys.exit(1 if FAIL else 0)
