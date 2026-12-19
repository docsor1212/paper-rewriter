# -*- coding: utf-8 -*-
"""test_v54600 — v5.46.0 互操作预备版（cli_manifest+对账闸+README 刷新）。"""
import json, os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..")
SCRIPTS = os.path.join(ROOT, "scripts")
sys.path.insert(0, SCRIPTS)
import hxt_core
PASS, FAIL = [], []
def check(name, cond, detail=""):
    (PASS if cond else FAIL).append(name)
    print(("PASS  " if cond else "FAIL  ") + name + (("  " + detail) if detail and not cond else ""))

def test_manifest():
    cm = json.load(open(os.path.join(SCRIPTS, "cli_manifest.json"), encoding="utf-8"))
    check("m.version随roll", cm["_meta"]["version"] == hxt_core.__version__,
          "%s vs %s" % (cm["_meta"]["version"], hxt_core.__version__))
    # v5.53 起含 mcp_server 共 14 项
    check("m.13脚本", len(cm["scripts"]) >= 14, str(len(cm["scripts"])))
    for sn, sd in cm["scripts"].items():
        check("m.%s存在" % sn, os.path.exists(os.path.join(SCRIPTS, sn)))
        check("m.%s退出码" % sn, "exit_codes" in sd and sd["exit_codes"])

def test_gate():
    import subprocess
    r = subprocess.run([sys.executable, "-I", "-B",
                        os.path.join(HERE, "check_doc_counts.py")],
                       capture_output=True, text=True,
                       env=dict(os.environ, PYTHONIOENCODING="utf-8"))
    check("g.闸过", r.returncode == 0, r.stdout[-200:])
    check("g.cli_manifest行", "cli_manifest" in r.stdout)

def test_readme():
    rm = open(os.path.join(ROOT, "README.md"), encoding="utf-8").read()
    check("r.highlights刷新", "v5.22-v5.45" in rm and "voice-retention" in rm)
    check("r.版本行", "Current: v%s" % hxt_core.__version__ in rm)

def test_wiring():
    fs = open(os.path.join(ROOT, "references/feature_status.md"), encoding="utf-8").read()
    check("w.fs双语", fs.count("| v5.46 |") >= 1 and fs.count("| Stable | v5.46 |") >= 1)

def main():
    for fn in (test_manifest, test_gate, test_readme, test_wiring):
        print("── %s" % fn.__name__)
        fn()
    print("\n通过 %d / 失败 %d" % (len(PASS), len(FAIL)))
    if FAIL:
        print("FAILED:", *FAIL, sep="\n  - ")
        sys.exit(1)

if __name__ == "__main__":
    main()
