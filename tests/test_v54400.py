# -*- coding: utf-8 -*-
"""test_v54400 — v5.44.0 声音与基准纵深版。"""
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

def test_voice_reports():
    td = tempfile.mkdtemp()
    a = os.path.join(td, "a.txt"); b = os.path.join(td, "b.txt"); h = os.path.join(td, "c.html")
    open(a, "w", encoding="utf-8").write("众所周知，该方法具有重要意义。本研究分析 120 例。此外，结果显著。综上所述，可行。结论明确。局限明显。\n")
    open(b, "w", encoding="utf-8").write("该方法的意义不言自明。本研究分析 120 例。此外，结果显著。综上，可行。结论明确。局限明显。\n")
    try:
        r = run([SCRIPTS + "/compare.py", a, b, "--html", h])
        html = open(h, encoding="utf-8").read()
        check("v.compare html", "作者声音保持度" in html)
        bd = os.path.join(td, "bundle")
        r2 = run([SCRIPTS + "/pipeline.py", a, "-o", os.path.join(td, "o.txt"), "--bundle", bd])
        d = [x for x in os.listdir(bd) if x.startswith("自查包_")][0]
        dash = open(os.path.join(bd, d, "08_体检报告.html"), encoding="utf-8").read()
        check("v.bundle dashboard", "作者声音保持度" in dash)
    finally:
        shutil.rmtree(td, ignore_errors=True)

def test_goldset_json():
    r = run([SCRIPTS + "/goldset_check.py", "--json"])
    d = json.loads(r.stdout)
    # v5.52 起 goldset 扩至 10 篇
    check("g.json ok", d.get("ok") is True and d.get("n_cases") >= 10, str(d.get("n_cases")))

def test_wiring():
    fs = open(os.path.join(ROOT, "references/feature_status.md"), encoding="utf-8").read()
    check("w.fs双语", fs.count("| v5.44 |") >= 1 and fs.count("| Stable | v5.44 |") >= 1)
    zh = open(os.path.join(ROOT, "SKILL_ZH.md"), encoding="utf-8").read()
    check("w.ZH交付行", "声音保持度" in zh)

def test_version():
    check("ver.5.44.0", hxt_core.__version__ == "5.57.0", hxt_core.__version__)
    rm = open(os.path.join(ROOT, "README.md"), encoding="utf-8").read()
    check("ver.README对账", "Current: v%s" % hxt_core.__version__ in rm)

def main():
    for fn in (test_voice_reports, test_goldset_json, test_wiring, test_version):
        print("── %s" % fn.__name__)
        fn()
    print("\n通过 %d / 失败 %d" % (len(PASS), len(FAIL)))
    if FAIL:
        print("FAILED:", *FAIL, sep="\n  - ")
        sys.exit(1)

if __name__ == "__main__":
    main()
