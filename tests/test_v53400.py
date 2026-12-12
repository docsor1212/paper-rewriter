# -*- coding: utf-8 -*-
"""test_v53400 — v5.34.0 归因过滤与术语报告 HTML 版。"""
import json, os, sys, tempfile, subprocess, shutil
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

_T = ("众所周知，深度学习具有十分广阔的应用前景。本研究回顾性分析 218 例患者。"
      "首先，综上所述，该方法具有重要意义。\n")

def test_min_score():
    td = tempfile.mkdtemp()
    fp = os.path.join(td, "t.txt")
    open(fp, "w", encoding="utf-8").write(_T)
    try:
        r = run([SCRIPTS + "/detect.py", fp, "--sentences", "--min-score", "19"])
        check("m.rc0", r.returncode == 0, r.stderr[-100:])
        seg = r.stdout[r.stdout.index("逐句归因"):]
        n_shown = len([l for l in seg.split("\n") if l.strip().startswith(tuple(str(i) + " |" for i in range(1, 10)))])
        check("m.人读过滤", n_shown == 2, str(n_shown))
        r2 = run([SCRIPTS + "/detect.py", fp, "--sentences", "--min-score", "19", "-j"])
        d = json.loads(r2.stdout)
        check("m.JSON全量", len(d["sentence_attrib"]) == 3, str(len(d["sentence_attrib"])))
        r3 = run([SCRIPTS + "/detect.py", fp, "--sentences", "--min-score", "99"])
        seg3 = r3.stdout[r3.stdout.index("逐句归因"):]
        check("m.高阈值空表", "逐句归因（0 句" in seg3 or "0 句" in seg3.split("\n")[0], seg3.split("\n")[0][:60])
    finally:
        shutil.rmtree(td, ignore_errors=True)

def test_terms_html():
    td = tempfile.mkdtemp()
    fp = os.path.join(td, "d.txt")
    open(fp, "w", encoding="utf-8").write("共纳入 120 例患者，HF 患者占 60。心衰组随访 24 个月。\n")
    h = os.path.join(td, "ct.html")
    try:
        r = run([SCRIPTS + "/check_terms.py", fp, "--html", h])
        check("t.rc∈{0,1}", r.returncode in (0, 1), str(r.returncode))  # 检出不一致=exit 1 正常语义
        check("t.页壳", "术语一致性报告" in open(h, encoding="utf-8").read())
        # 互斥
        r2 = run([SCRIPTS + "/check_terms.py", fp, "--html", h, "--report", os.path.join(td, "r.md")])
        check("t.互斥rc2", r2.returncode == 2, str(r2.returncode))
    finally:
        shutil.rmtree(td, ignore_errors=True)

def test_wiring():
    fs = open(os.path.join(ROOT, "references/feature_status.md"), encoding="utf-8").read()
    check("w.fs双语", fs.count("| v5.34 |") >= 1 and fs.count("| Stable | v5.34 |") >= 1)
    key = lambda s: tuple(int(x) for x in s.split("."))
    env = [x for x in re.findall(r"\| Stable \| v([\d.]+) \|", fs) if key(x) >= (5, 8)]
    check("w.EN升序", env == sorted(env, key=key), str(env[-3:]))

def test_version():
    check("ver.5.34.0", hxt_core.__version__ == "5.40.0", hxt_core.__version__)
    rm = open(os.path.join(ROOT, "README.md"), encoding="utf-8").read()
    check("ver.README对账", "Current: v%s" % hxt_core.__version__ in rm)

import re
def main():
    for fn in (test_min_score, test_terms_html, test_wiring, test_version):
        print("── %s" % fn.__name__)
        fn()
    print("\n通过 %d / 失败 %d" % (len(PASS), len(FAIL)))
    if FAIL:
        print("FAILED:", *FAIL, sep="\n  - ")
        sys.exit(1)

if __name__ == "__main__":
    main()
