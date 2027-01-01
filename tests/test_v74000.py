# -*- coding: utf-8 -*-
"""test_v74000 — v7.4.0 批量报告生成期排序（--sort）+ 纯 CSS 状态筛选（零 JS）。"""
import os, subprocess, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..")
SCRIPTS = os.path.join(ROOT, "scripts")
env = dict(os.environ, PYTHONIOENCODING="utf-8")
PASS, FAIL = [], []
def check(name, cond, detail=""):
    (PASS if cond else FAIL).append(name)
    print(("PASS  " if cond else "FAIL  ") + name + (("  " + detail) if detail and not cond else ""))

def _corpus(td):
    for fn, text in (("z_off.txt", "综上所述，本研究多措并举提质增效，值得注意的是具有重要意义。" * 5),
                     ("a_plain.txt", "它起效很快。三分钟后疼痛评分从 7 降到 3。护士站当时缺人。")):
        with open(os.path.join(td, fn), "w", encoding="utf-8") as f:
            f.write(text)

def test_css_filter():
    sys.path.insert(0, SCRIPTS)
    import reporter
    h = reporter.render_batch_summary([["a.txt", 80, 20, "PASS", "-75%"],
                                       ["b.txt", 90, 88, "FAIL", "-2%"]])
    check("c.状态属性", "data-status='FAIL'" in h and "data-status='PASS'" in h)
    check("c.筛选条", "bf-fail" in h and ":has(#bf-fail:checked)" in h)
    check("c.打印复位", "@media print" in h and "display:none" in h)
    check("c.零 JS", "<script" not in h)

def test_sort():
    td = tempfile.mkdtemp(); _corpus(td)
    for sk in ("score-desc", "name", "fail-first"):
        h = os.path.join(td, sk + ".html")
        r = subprocess.run([sys.executable, SCRIPTS + "/pipeline.py",
                            "--batch", td, "--html", h, "--sort", sk],
                           capture_output=True, text=True, env=env, timeout=180)
        check("s.%s rc0" % sk, r.returncode == 0, r.stderr[-120:])
        body = open(h, encoding="utf-8").read()
        check("s.%s 筛选在位" % sk, "data-status=" in body)

if __name__ == "__main__":
    test_css_filter()
    test_sort()
    print("\n== test_v74000: PASS=%d FAIL=%d" % (len(PASS), len(FAIL)))
    sys.exit(1 if FAIL else 0)
