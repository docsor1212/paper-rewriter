# -*- coding: utf-8 -*-
"""test_v54000 — v5.40.0 批量管线单页汇总版。"""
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

def test_batch_html():
    td = tempfile.mkdtemp()
    bd = os.path.join(td, "docs")
    os.makedirs(bd)
    open(os.path.join(bd, "a.txt"), "w", encoding="utf-8").write("众所周知，该方法具有重要意义。本研究分析 120 例。\n")
    open(os.path.join(bd, "b.txt"), "w", encoding="utf-8").write("本研究分析 120 例患者。\n")
    h = os.path.join(td, "sum.html")
    try:
        r = run([SCRIPTS + "/pipeline.py", "--batch", bd, "--html", h])
        check("b.rc0", r.returncode == 0, r.stderr[-120:])
        check("b.写入提示", "批量汇总 HTML 已写入" in r.stderr)
        html = open(h, encoding="utf-8").read()
        check("b.页壳", "批量管线汇总" in html)
        check("b.表格行", "a.txt" in html and "b.txt" in html)
        check("b.表头", "完整性" in html and "长度差" in html)
        check("b.旧提示移除", "暂不生成 --html" not in r.stderr)
    finally:
        shutil.rmtree(td, ignore_errors=True)

def test_wiring():
    fs = open(os.path.join(ROOT, "references/feature_status.md"), encoding="utf-8").read()
    check("w.fs双语", fs.count("| v5.40 |") >= 1 and fs.count("| Stable | v5.40 |") >= 1)
    zh = open(os.path.join(ROOT, "SKILL_ZH.md"), encoding="utf-8").read()
    check("w.ZH批量行", "单页汇总 --html" in zh)

def test_version():
    check("ver.5.40.0", hxt_core.__version__ == "5.40.0", hxt_core.__version__)
    rm = open(os.path.join(ROOT, "README.md"), encoding="utf-8").read()
    check("ver.README对账", "Current: v%s" % hxt_core.__version__ in rm)

def main():
    for fn in (test_batch_html, test_wiring, test_version):
        print("── %s" % fn.__name__)
        fn()
    print("\n通过 %d / 失败 %d" % (len(PASS), len(FAIL)))
    if FAIL:
        print("FAILED:", *FAIL, sep="\n  - ")
        sys.exit(1)

if __name__ == "__main__":
    main()
