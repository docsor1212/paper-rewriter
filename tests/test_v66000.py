# -*- coding: utf-8 -*-
"""test_v66000 — v6.6.0 可发现性（llms.txt 生成器/词根矩阵对齐）。"""
import json, os, subprocess, sys
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..")
SCRIPTS = os.path.join(ROOT, "scripts")
env = dict(os.environ, PYTHONIOENCODING="utf-8")
PASS, FAIL = [], []
def check(name, cond, detail=""):
    (PASS if cond else FAIL).append(name)
    print(("PASS  " if cond else "FAIL  ") + name + (("  " + detail) if detail and not cond else ""))

def test_llms():
    r = subprocess.run([sys.executable, SCRIPTS + "/make_llms.py"],
                       capture_output=True, text=True, env=env,
                       cwd=ROOT, timeout=60)
    check("g.生成 rc0", r.returncode == 0, r.stderr[-120:])
    body = open(os.path.join(ROOT, "llms.txt"), encoding="utf-8").read()
    check("g.标题", "# paper-rewriter" in body)
    check("g.脚本节", "## Scripts" in body and "check_terms" in body)
    check("g.文档节", "## Key docs" in body and "honest_boundaries" in body)
    check("g.验证节", "## Verification" in body and "selfcheck" in body)
    check("g.无真实换行残破", chr(10) in body and body.count(chr(10)) > 15)

def test_manifest():
    cm = json.load(open(os.path.join(SCRIPTS, "cli_manifest.json"), encoding="utf-8"))
    check("m.make_llms 挂载", "make_llms.py" in cm["scripts"])

if __name__ == "__main__":
    test_llms()
    test_manifest()
    print("\n== test_v66000: PASS=%d FAIL=%d" % (len(PASS), len(FAIL)))
    sys.exit(1 if FAIL else 0)
