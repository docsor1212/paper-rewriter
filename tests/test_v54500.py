# -*- coding: utf-8 -*-
"""test_v54500 — v5.45.0 覆盖扩容与演示语料版。"""
import json, os, sys, subprocess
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

def test_lexicon():
    for f, w in (("patterns_en.json", "delve into"), ("patterns_en.json", "tapestry")):
        d = json.load(open(os.path.join(SCRIPTS, f), encoding="utf-8"))
        check("l.%s" % w, any(e.get("w") == w for e in d["vocabulary"]))
    d = json.load(open(os.path.join(SCRIPTS, "patterns_zh.json"), encoding="utf-8"))
    drift = {k: (d["_meta"]["counts"].get(k), len(d.get(k) or [])) for k in d["_meta"]["counts"]
             if d["_meta"]["counts"].get(k) != len(d.get(k) or [])}
    check("l.counts一致", not drift, str(drift))

def test_calib_corpus():
    cd = os.path.join(ROOT, "references/calib_corpus")
    check("c.新语料", os.path.exists(os.path.join(cd, "ai_zh3.txt")) and os.path.exists(os.path.join(cd, "ai_en2.txt")))
    r = run([SCRIPTS + "/calibrate.py"])
    check("c.校准rc0", r.returncode == 0, r.stderr[-100:])
    r2 = run([SCRIPTS + "/goldset_check.py"])
    check("c.goldset一致", r2.returncode == 0)

def test_wiring():
    fs = open(os.path.join(ROOT, "references/feature_status.md"), encoding="utf-8").read()
    check("w.fs双语", fs.count("| v5.45 |") >= 1 and fs.count("| Stable | v5.45 |") >= 1)

def test_version():
    check("ver.5.45.0", hxt_core.__version__ == "5.48.0", hxt_core.__version__)
    rm = open(os.path.join(ROOT, "README.md"), encoding="utf-8").read()
    check("ver.README对账", "Current: v%s" % hxt_core.__version__ in rm)

def main():
    for fn in (test_lexicon, test_calib_corpus, test_wiring, test_version):
        print("── %s" % fn.__name__)
        fn()
    print("\n通过 %d / 失败 %d" % (len(PASS), len(FAIL)))
    if FAIL:
        print("FAILED:", *FAIL, sep="\n  - ")
        sys.exit(1)

if __name__ == "__main__":
    main()
