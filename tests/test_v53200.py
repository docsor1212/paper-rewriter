# -*- coding: utf-8 -*-
"""test_v53200 — v5.32.0 词表资产版本戳+--stats 统计对账版。"""
import json, os, sys, subprocess, tempfile
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..")
SCRIPTS = os.path.join(ROOT, "scripts")
sys.path.insert(0, SCRIPTS)
sys.dont_write_bytecode = True
import hxt_core
PASS, FAIL = [], []
def check(name, cond, detail=""):
    (PASS if cond else FAIL).append(name)
    print(("PASS  " if cond else "FAIL  ") + name + (("  " + detail) if detail and not cond else ""))
def _run(args):
    env = dict(os.environ, PYTHONIOENCODING="utf-8")
    return subprocess.run([sys.executable] + args, capture_output=True,
                          text=True, encoding="utf-8", cwd=ROOT, env=env, timeout=300)

def test_meta():
    for lang in ("zh", "en"):
        d = json.load(open(os.path.join(SCRIPTS, "patterns_%s.json" % lang), encoding="utf-8"))
        meta = d.get("_meta") or {}
        # 词表代际戳（v5.32 立机制）：随词表变更滚动，只验 semver 形态不锚引擎版本
        import re as _re
        check("m.%s lib_version" % lang,
              bool(_re.match(r"\d+\.\d+\.\d+$", str(meta.get("lib_version")))),
              str(meta.get("lib_version")))
        counts = meta.get("counts") or {}
        drift = {k: (counts.get(k), len(d.get(k) or [])) for k in counts
                 if counts.get(k) != len(d.get(k) or [])}
        check("m.%s counts一致" % lang, not drift, str(drift))

def test_stats():
    r = _run([SCRIPTS + "/calibrate.py", "--stats"])
    check("s.rc0", r.returncode == 0, r.stderr[-120:])
    check("s.表头", "词表资产统计" in r.stdout and "LEX_STATS_OK" in r.stdout)
    check("s.双语言", "zh 词表" in r.stdout and "en 词表" in r.stdout)
    r2 = _run([SCRIPTS + "/calibrate.py", "--stats", "--json"])
    d = json.loads(r2.stdout)
    check("s.json", d.get("stats") is True and len(d["table"]) == 2)
    # 漂移实测（临时改 counts）
    import shutil, re
    td = tempfile.mkdtemp()
    # 直接构造漂移：临时改 _meta.counts 后跑（用文件副本路径不可配——calibrate 读包内固定路径；
    # 漂移检查以单测层面模拟：篡改内存文件→还原）
    pf = os.path.join(SCRIPTS, "patterns_en.json")
    bak = open(pf, encoding="utf-8").read()
    try:
        d = json.loads(bak)
        d["_meta"]["counts"]["vocabulary"] = 999
        open(pf, "w", encoding="utf-8").write(json.dumps(d, ensure_ascii=False, indent=1))
        r3 = _run([SCRIPTS + "/calibrate.py", "--stats"])
        check("s.漂移exit1", r3.returncode == 1 and "LEX_STATS_FAIL" in r3.stdout, str(r3.returncode))
    finally:
        open(pf, "w", encoding="utf-8").write(bak)
    # 互斥
    r4 = _run([SCRIPTS + "/calibrate.py", "--stats", "--coverage"])
    check("s.互斥rc2", r4.returncode == 2, str(r4.returncode))

def test_wiring():
    zh = open(os.path.join(ROOT, "SKILL_ZH.md"), encoding="utf-8").read()
    check("w.ZH诊断行", "--coverage/--sweep/--stats" in zh)
    idx = open(os.path.join(ROOT, "references/INDEX.md"), encoding="utf-8").read()
    check("w.INDEX行", "--stats" in idx)
    fs = open(os.path.join(ROOT, "references/feature_status.md"), encoding="utf-8").read()
    check("w.fs双语", fs.count("| v5.32 |") >= 1 and fs.count("| Stable | v5.32 |") >= 1)

def test_version():
    check("ver.5.32.0", hxt_core.__version__ == "5.53.0", hxt_core.__version__)
    rm = open(os.path.join(ROOT, "README.md"), encoding="utf-8").read()
    check("ver.README对账", "Current: v%s" % hxt_core.__version__ in rm)

def main():
    for fn in (test_meta, test_stats, test_wiring, test_version):
        print("── %s" % fn.__name__)
        fn()
    print("\n通过 %d / 失败 %d" % (len(PASS), len(FAIL)))
    if FAIL:
        print("FAILED:", *FAIL, sep="\n  - ")
        sys.exit(1)

if __name__ == "__main__":
    main()
