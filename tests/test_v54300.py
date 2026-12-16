# -*- coding: utf-8 -*-
"""test_v54300 — v5.43.0 词表资产三期版。"""
import json, os, sys, subprocess, tempfile, shutil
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

def test_meta_updated():
    for lang in ("zh", "en"):
        d = json.load(open(os.path.join(SCRIPTS, "patterns_%s.json" % lang), encoding="utf-8"))
        check("m.%s updated_at" % lang, bool(d["_meta"].get("updated_at")))

def test_diff_summary():
    td = tempfile.mkdtemp()
    A = os.path.join(td, "A.json"); B = os.path.join(td, "B.json")
    json.dump({"vocabulary": [{"w": "词甲", "alt": "乙"}]}, open(A, "w", encoding="utf-8"), ensure_ascii=False)
    json.dump({"vocabulary": [{"w": "词甲改", "alt": "乙"}]}, open(B, "w", encoding="utf-8"), ensure_ascii=False)
    try:
        r = run([SCRIPTS + "/learn_guards.py", "diff", A, B, "--summary"])
        check("d.summary行", "DIFF A.json→B.json: +1/-1/~0" in r.stdout, r.stdout[:100])
    finally:
        shutil.rmtree(td, ignore_errors=True)

def test_coverage_csv():
    td = tempfile.mkdtemp()
    bd = os.path.join(td, "corpus"); os.makedirs(bd)
    open(os.path.join(bd, "a.txt"), "w", encoding="utf-8").write("众所周知，该方法具有重要意义。\n")
    csvp = os.path.join(td, "cov.csv")
    try:
        r = run([SCRIPTS + "/calibrate.py", "--coverage", "--csv-out", csvp, bd])
        check("c.rc0", r.returncode == 0, r.stderr[-100:])
        check("c.CSV提示", "覆盖统计 CSV 已写入" in r.stderr)
        body = open(csvp, encoding="utf-8-sig").read()
        check("c.表头", "lang,total,hit" in body)
    finally:
        shutil.rmtree(td, ignore_errors=True)

def test_wiring():
    cus = open(os.path.join(ROOT, "references/customization.md"), encoding="utf-8").read()
    check("w.四步工作流", "词表演进工作流（v5.43.0 四步）" in cus)
    fs = open(os.path.join(ROOT, "references/feature_status.md"), encoding="utf-8").read()
    check("w.fs双语", fs.count("| v5.43 |") >= 1 and fs.count("| Stable | v5.43 |") >= 1)

def test_version():
    check("ver.5.43.0", hxt_core.__version__ == "5.50.0", hxt_core.__version__)
    rm = open(os.path.join(ROOT, "README.md"), encoding="utf-8").read()
    check("ver.README对账", "Current: v%s" % hxt_core.__version__ in rm)

def main():
    for fn in (test_meta_updated, test_diff_summary, test_coverage_csv, test_wiring, test_version):
        print("── %s" % fn.__name__)
        fn()
    print("\n通过 %d / 失败 %d" % (len(PASS), len(FAIL)))
    if FAIL:
        print("FAILED:", *FAIL, sep="\n  - ")
        sys.exit(1)

if __name__ == "__main__":
    main()
