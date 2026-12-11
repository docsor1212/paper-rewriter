# -*- coding: utf-8 -*-
"""test_v53300 — v5.33.0 文档纵深与 README 刷新版。"""
import os, re, sys
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..")
sys.path.insert(0, os.path.join(ROOT, "scripts"))
import hxt_core
PASS, FAIL = [], []
def check(name, cond, detail=""):
    (PASS if cond else FAIL).append(name)
    print(("PASS  " if cond else "FAIL  ") + name + (("  " + detail) if detail and not cond else ""))

def test_docs():
    bp = open(os.path.join(ROOT, "references/best_practices.md"), encoding="utf-8").read()
    check("d.场景8", "场景 8" in bp and "--sentences-top 5" in bp)
    check("d.口径提醒", "对外表述永远引用全文分" in bp)
    rm = open(os.path.join(ROOT, "README.md"), encoding="utf-8").read()
    check("d.highlights", "Recent highlights (v5.22-v5.32)" in rm and "--sentences --html" in rm)
    check("d.版本行仍在", "Current: v%s" % hxt_core.__version__ in rm)
    pit = open(os.path.join(ROOT, "references/pitfalls.md"), encoding="utf-8").read()
    check("d.pitfalls资产条", "--stats 当检测力证明" in pit)
    check("d.pitfalls边界条", "patterns_loader/density" in pit)

def test_wiring():
    fs = open(os.path.join(ROOT, "references/feature_status.md"), encoding="utf-8").read()
    check("w.fs双语", fs.count("| v5.33 |") >= 1 and fs.count("| Stable | v5.33 |") >= 1)
    key = lambda s: tuple(int(x) for x in s.split("."))
    env = [x for x in re.findall(r"\| Stable \| v([\d.]+) \|", fs) if key(x) >= (5, 8)]
    check("w.EN升序", env == sorted(env, key=key), str(env[-3:]))

def test_version():
    check("ver.5.33.0", hxt_core.__version__ == "5.39.0", hxt_core.__version__)

def main():
    for fn in (test_docs, test_wiring, test_version):
        print("── %s" % fn.__name__)
        fn()
    print("\n通过 %d / 失败 %d" % (len(PASS), len(FAIL)))
    if FAIL:
        print("FAILED:", *FAIL, sep="\n  - ")
        sys.exit(1)

if __name__ == "__main__":
    main()
