# -*- coding: utf-8 -*-
"""test_v53700 — v5.37.0 行为回归基准 goldset 版。"""
import json, os, sys, subprocess, shutil, tempfile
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

def test_goldset():
    r = run([SCRIPTS + "/goldset_check.py"])
    check("g.rc0", r.returncode == 0 and "GOLDSET_OK" in r.stdout, r.stdout[-120:])
    man = json.load(open(os.path.join(ROOT, "references/goldset/manifest.json"), encoding="utf-8"))
    n_cases = len([k for k in man if k != "_meta"])
    check("g.六篇（v5.44 代际放宽：扩至 8 篇）", n_cases >= 6, str(n_cases))
    check("g.meta诚实", "非检测力" in man["_meta"]["note"])
    # 漂移实测（副本树上删词→红）
    shutil.copytree(ROOT, os.path.join(td := tempfile.mkdtemp(), "tree"),
                    ignore=lambda d, names: [x for x in names if x in (".git", "__pycache__")] if "__pycache__" in str(names) or True else [])
    tree = os.path.join(td, "tree")
    pf = os.path.join(tree, "scripts/patterns_zh.json")
    d = json.load(open(pf, encoding="utf-8"))
    d["regex_signals"] = [r_ for r_ in d["regex_signals"] if "众所周知" not in json.dumps(r_, ensure_ascii=False)]
    json.dump(d, open(pf, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    r2 = run([os.path.join(tree, "scripts/goldset_check.py")])
    check("g.漂移红", r2.returncode == 1 and "GOLDSET_FAIL" in r2.stdout and "众所周知" not in r2.stdout, r2.stdout[:200])
    shutil.rmtree(td, ignore_errors=True)

def test_wiring():
    hb = open(os.path.join(ROOT, "references/honest_boundaries.md"), encoding="utf-8").read()
    check("w.hb复验段", "行为回归基准（v5.37 起）" in hb and "不是检测力证据" in hb)
    zh = open(os.path.join(ROOT, "SKILL_ZH.md"), encoding="utf-8").read()
    check("w.ZH交付行", "行为回归基准 goldset_check" in zh)
    fs = open(os.path.join(ROOT, "references/feature_status.md"), encoding="utf-8").read()
    check("w.fs双语", fs.count("| v5.37 |") >= 1 and fs.count("| Stable | v5.37 |") >= 1)

def test_version():
    check("ver.5.37.0", hxt_core.__version__ == "5.47.0", hxt_core.__version__)
    rm = open(os.path.join(ROOT, "README.md"), encoding="utf-8").read()
    check("ver.README对账", "Current: v%s" % hxt_core.__version__ in rm)

def main():
    for fn in (test_goldset, test_wiring, test_version):
        print("── %s" % fn.__name__)
        fn()
    print("\n通过 %d / 失败 %d" % (len(PASS), len(FAIL)))
    if FAIL:
        print("FAILED:", *FAIL, sep="\n  - ")
        sys.exit(1)

if __name__ == "__main__":
    main()
