# -*- coding: utf-8 -*-
"""test_v54200 — v5.42.0 迭代工作流四件版。"""
import os, sys, subprocess, tempfile, shutil, json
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

def test_track_csv():
    td = tempfile.mkdtemp()
    fp = os.path.join(td, "t.txt")
    open(fp, "w", encoding="utf-8").write("总体来看，该方法被广泛使用。本研究分析 120 例。\n")
    out = os.path.join(td, "o.txt"); tk = os.path.join(td, "tr"); cv = os.path.join(td, "tr.csv")
    try:
        r = run([SCRIPTS + "/transform.py", fp, "-o", out, "--deep", "--track", tk, "--csv", cv])
        check("t.rc0", r.returncode == 0, r.stderr[-120:])
        check("t.修订汇总提示", "修订汇总 CSV 已写入" in r.stderr)
        body = open(cv, encoding="utf-8-sig").read()
        check("t.表头", "op,count" in body)
        check("t.被字弱化行", "被字滥用弱化" in body)
    finally:
        shutil.rmtree(td, ignore_errors=True)

def test_batch_summary_json():
    bd = tempfile.mkdtemp()
    open(os.path.join(bd, "a.txt"), "w", encoding="utf-8").write("本研究分析 120 例。\n")
    try:
        r = run([SCRIPTS + "/pipeline.py", "--batch", bd, "--summary-json"])
        d = json.loads(r.stdout)
        check("p.batch键", d.get("n") == 1 and set(d["batch"][0]) == {"file", "before", "after", "integrity", "len_delta"})
        r2 = run([SCRIPTS + "/pipeline.py", "--batch", bd, "--summary"])
        check("p.summary行形态保留", "SUMMARY |" in r2.stdout)
    finally:
        shutil.rmtree(bd, ignore_errors=True)

def test_batch_html_order():
    bd = tempfile.mkdtemp()
    open(os.path.join(bd, "high.txt"), "w", encoding="utf-8").write("众所周知，该方法具有重要意义。首先，综上所述，值得注意。此外，不言而喻，意义重大。\n")
    open(os.path.join(bd, "low.txt"), "w", encoding="utf-8").write("本研究分析 120 例患者。\n")
    h = os.path.join(bd, "h.html")
    try:
        r = run([SCRIPTS + "/detect.py", "--batch", bd, "--html", h])
        html = open(h, encoding="utf-8").read()
        i_high = html.find("high.txt"); i_low = html.find("low.txt")
        check("d.高分置顶", 0 < i_high < i_low, "high@%d low@%d" % (i_high, i_low))
        check("d.排序说明更新", "残留置顶" in html)
    finally:
        shutil.rmtree(bd, ignore_errors=True)

def test_wiring():
    fs = open(os.path.join(ROOT, "references/feature_status.md"), encoding="utf-8").read()
    check("w.fs双语", fs.count("| v5.42 |") >= 1 and fs.count("| Stable | v5.42 |") >= 1)
    errs = open(os.path.join(ROOT, "references/errors.md"), encoding="utf-8").read()
    check("w.errors矩阵", "v5.41/5.42" in errs)

def test_version():
    check("ver.5.42.0", hxt_core.__version__ == "5.55.0", hxt_core.__version__)
    rm = open(os.path.join(ROOT, "README.md"), encoding="utf-8").read()
    check("ver.README对账", "Current: v%s" % hxt_core.__version__ in rm)

def main():
    for fn in (test_track_csv, test_batch_summary_json, test_batch_html_order, test_wiring, test_version):
        print("── %s" % fn.__name__)
        fn()
    print("\n通过 %d / 失败 %d" % (len(PASS), len(FAIL)))
    if FAIL:
        print("FAILED:", *FAIL, sep="\n  - ")
        sys.exit(1)

if __name__ == "__main__":
    main()
