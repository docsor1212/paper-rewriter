# -*- coding: utf-8 -*-
"""test_v54100 — v5.41.0 报告纵深三件版（verify --md / check_stats batch html / section html）。"""
import os, sys, subprocess, tempfile, shutil
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..")
SCRIPTS = os.path.join(ROOT, "scripts")
sys.path.insert(0, SCRIPTS)
import hxt_core
PASS, FAIL = [], []
def check(name, cond, detail=""):
    (PASS if cond else FAIL).append(name)
    print(("PASS  " if cond else "FAIL  ") + name + (("  " + detail) if detail and not cond else ""))
def run(args):
    env = dict(os.environ, PYTHONIOENCODING="utf-8")
    return subprocess.run([sys.executable] + args, capture_output=True,
                          text=True, encoding="utf-8", cwd=ROOT, env=env, timeout=300)

def test_verify_md():
    td = tempfile.mkdtemp()
    a = os.path.join(td, "a.txt"); b = os.path.join(td, "b.txt"); md = os.path.join(td, "v.md")
    open(a, "w", encoding="utf-8").write("本研究分析 120 例患者，随访 24 个月。\n")
    open(b, "w", encoding="utf-8").write("本研究纳入 118 例患者，随访 25 个月。\n")
    try:
        r = run([SCRIPTS + "/verify.py", a, b, "--md", md])
        check("v.rc∈{0,1}", r.returncode in (0, 1), str(r.returncode))
        body = open(md, encoding="utf-8").read()
        check("v.标题", "# 守卫判定报告" in body)
        check("v.违规计数", "违规" in body and "告警" in body)
        check("v.无假分数行", "分数变化" not in body)
    finally:
        shutil.rmtree(td, ignore_errors=True)

def test_batch_html():
    td = tempfile.mkdtemp()
    bd = os.path.join(td, "docs"); os.makedirs(bd)
    open(os.path.join(bd, "a.md"), "w", encoding="utf-8").write("纳入 120 例，其中 60 例男性。\n")
    h = os.path.join(td, "s.html")
    try:
        r = run([SCRIPTS + "/check_stats.py", "--batch", bd, "--html", h])
        check("s.rc∈{0,1}", r.returncode in (0, 1), str(r.returncode))
        html = open(h, encoding="utf-8").read()
        check("s.页壳", "统计一致性批量报告" in html)
        check("s.跨文件段", "跨文件聚合" in html)
    finally:
        shutil.rmtree(td, ignore_errors=True)

def test_section_html():
    td = tempfile.mkdtemp()
    bd = os.path.join(td, "docs"); os.makedirs(bd)
    open(os.path.join(bd, "p.md"), "w", encoding="utf-8").write(
        "# 摘要\n众所周知，该方法具有重要意义。本研究分析 120 例。\n\n# 方法\n采用回顾性设计。\n")
    h = os.path.join(td, "sec.html")
    try:
        r = run([SCRIPTS + "/detect.py", os.path.join(bd, "p.md"), "--section", "abstract", "--html", h])
        check("d.rc0", r.returncode == 0, r.stderr[-100:])
        check("d.页壳", "风格自查报告" in open(h, encoding="utf-8").read())
    finally:
        shutil.rmtree(td, ignore_errors=True)

def test_wiring():
    fs = open(os.path.join(ROOT, "references/feature_status.md"), encoding="utf-8").read()
    check("w.fs双语", fs.count("| v5.41 |") >= 1 and fs.count("| Stable | v5.41 |") >= 1)
    idx = open(os.path.join(ROOT, "references/INDEX.md"), encoding="utf-8").read()
    check("w.INDEX路由", "--md 报告.md" in idx and "--html 汇总.html" in idx)

def test_version():
    check("ver.5.41.0", hxt_core.__version__ == "5.59.0", hxt_core.__version__)
    rm = open(os.path.join(ROOT, "README.md"), encoding="utf-8").read()
    check("ver.README对账", "Current: v%s" % hxt_core.__version__ in rm)

def main():
    for fn in (test_verify_md, test_batch_html, test_section_html, test_wiring, test_version):
        print("── %s" % fn.__name__)
        fn()
    print("\n通过 %d / 失败 %d" % (len(PASS), len(FAIL)))
    if FAIL:
        print("FAILED:", *FAIL, sep="\n  - ")
        sys.exit(1)

if __name__ == "__main__":
    main()
