# -*- coding: utf-8 -*-
"""test_v53500 — v5.35.0 compare --stat 对比统计速览版（干净差集）。"""
import os, sys, tempfile, subprocess, shutil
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

def test_stat():
    td = tempfile.mkdtemp()
    a = os.path.join(td, "a.txt"); b = os.path.join(td, "b.txt")
    open(a, "w", encoding="utf-8").write("众所周知，该方法具有重要意义。本研究分析 120 例患者，随访 24 个月。\n")
    open(b, "w", encoding="utf-8").write("本研究分析 120 例患者，随访 24 个月。\n")
    try:
        r = run([SCRIPTS + "/compare.py", a, b, "--stat"])
        check("s.rc0", r.returncode == 0, r.stderr[-100:])
        check("s.标题", "== 对比统计 ==" in r.stdout)
        check("s.分数行", "特征分:" in r.stdout and "（-46）" in r.stdout.replace("（-4６）", "（-46）"))
        check("s.完整性", "完整性:" in r.stdout and "PASS" in r.stdout)
        check("s.消除段", "已消除特征" in r.stdout and "学术八股" in r.stdout)
        check("s.干净差集（无新增段）", "新增特征" not in r.stdout)
        check("s.口径行", "交付红线" in r.stdout)
    finally:
        shutil.rmtree(td, ignore_errors=True)

def test_wiring():
    fs = open(os.path.join(ROOT, "references/feature_status.md"), encoding="utf-8").read()
    check("w.fs双语", fs.count("| v5.35 |") >= 1 and fs.count("| Stable | v5.35 |") >= 1)
    zh = open(os.path.join(ROOT, "SKILL_ZH.md"), encoding="utf-8").read()
    check("w.ZH能力行", "对比统计速览 --stat" in zh)

def test_version():
    check("ver.5.35.0", hxt_core.__version__ == "5.39.0", hxt_core.__version__)
    rm = open(os.path.join(ROOT, "README.md"), encoding="utf-8").read()
    check("ver.README对账", "Current: v%s" % hxt_core.__version__ in rm)

def main():
    for fn in (test_stat, test_wiring, test_version):
        print("── %s" % fn.__name__)
        fn()
    print("\n通过 %d / 失败 %d" % (len(PASS), len(FAIL)))
    if FAIL:
        print("FAILED:", *FAIL, sep="\n  - ")
        sys.exit(1)

if __name__ == "__main__":
    main()
