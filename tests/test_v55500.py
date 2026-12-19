# -*- coding: utf-8 -*-
"""test_v55500 — v5.55.0 随包可复验（selfcheck 语料自验三件：goldset 基准/人稿零触发直探/语料随包）。"""
import os, subprocess, sys, json
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..")
PASS, FAIL = [], []
def check(name, cond, detail=""):
    (PASS if cond else FAIL).append(name)
    print(("PASS  " if cond else "FAIL  ") + name + (("  " + detail) if detail and not cond else ""))

def test_selfcheck_repro():
    r = subprocess.run([sys.executable, "scripts/selfcheck.py", "--json"],
                       capture_output=True, text=True, cwd=ROOT, timeout=300)
    # --json 形态=人读输出+尾部 JSON 块（取最后一个顶层 { 起解析）
    _k = r.stdout.rfind("\n{\n")
    d = json.loads(r.stdout[_k:])
    items = {i.get("name"): i for i in d.get("items", []) if isinstance(i, dict)}
    check("s.rc0", r.returncode == 0, r.stdout[-120:])
    for name in ("S3.演示语料随包", "S3.goldset 基准", "S3.人稿零触发直探"):
        hit = items.get(name)
        check("s.%s" % name, hit is not None and hit.get("ok") is True,
              json.dumps(hit, ensure_ascii=False)[:120] if hit else "缺项")

def test_package_corpus():
    import glob
    n = len(glob.glob(os.path.join(ROOT, "references", "calib_corpus", "*.txt")))
    check("c.语料 ≥8 篇", n >= 8, str(n))
    # 复现命令链：calibrate + goldset 双口在包内可跑
    r1 = subprocess.run([sys.executable, "scripts/calibrate.py"], capture_output=True,
                        text=True, cwd=ROOT, timeout=300)
    check("c.calibrate 复现", r1.returncode == 0 and "CALIBRATION_OK" in r1.stdout)
    r2 = subprocess.run([sys.executable, "scripts/goldset_check.py"], capture_output=True,
                        text=True, cwd=ROOT, timeout=300)
    check("c.goldset 复现", r2.returncode == 0 and "GOLDSET_OK" in r2.stdout)

def test_readme_pointer():
    rm = open(os.path.join(ROOT, "README.md"), encoding="utf-8").read()
    check("r.selfcheck 指针在", "selfcheck.py" in rm)
    check("r.calibrate 指针在", "calibrate.py" in rm)

if __name__ == "__main__":
    test_selfcheck_repro()
    test_package_corpus()
    test_readme_pointer()
    print("\n== test_v55500: PASS=%d FAIL=%d" % (len(PASS), len(FAIL)))
    sys.exit(1 if FAIL else 0)
