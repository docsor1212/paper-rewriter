# -*- coding: utf-8 -*-
"""test_v53900 — v5.39.0 公文腔词族扩容+书名号守卫版。"""
import os, sys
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

def test_officialese():
    r = hxt_core.scan("为深入贯彻落实相关精神，压实责任，落到实处。")
    check("o.词族生效", r["score"] >= 40, str(r["score"]))
    r2 = hxt_core.scan("贯彻落实《关于加强科研诚信建设的若干意见》的要求，本研究严格执行数据留存规范。")
    check("o.书名号豁免", r2["score"] <= 10 and any(g["hit"] == "贯彻落实" for g in r2.get("guards_applied", [])),
          str(r2["score"]))
    r3 = hxt_core.scan("短板弱项仍存，需要精准施策。")
    check("o.短文本命中", r3["score"] > 0)

def test_goldset_flow():
    r = os.path.join(SCRIPTS, "goldset_check.py")
    import subprocess
    e = dict(os.environ, PYTHONIOENCODING="utf-8")
    rr = subprocess.run([sys.executable, "-I", r], capture_output=True, text=True, env=e)
    check("f.对账一致", rr.returncode == 0 and "GOLDSET_OK" in rr.stdout, rr.stdout[-100:])
    man = json.load(open(os.path.join(ROOT, "references/goldset/manifest.json"), encoding="utf-8")) if False else None
    import json
    man = json.load(open(os.path.join(ROOT, "references/goldset/manifest.json"), encoding="utf-8"))
    check("f.officialese快照", man["case_zh_officialese.txt"]["snapshot"]["score"] == 100,
          str(man["case_zh_officialese.txt"]["snapshot"]["score"]))

import json
def test_meta():
    d = json.load(open(os.path.join(SCRIPTS, "patterns_zh.json"), encoding="utf-8"))
    drift = {k: (d["_meta"]["counts"].get(k), len(d.get(k) or [])) for k in d["_meta"]["counts"]
             if d["_meta"]["counts"].get(k) != len(d.get(k) or [])}
    check("c.counts一致", not drift, str(drift))
    check("c.词族fam", any(e.get("fam") == "officialese" for e in d["vocabulary"]))

def test_version():
    check("ver.5.39.0", hxt_core.__version__ == "5.39.0", hxt_core.__version__)
    rm = open(os.path.join(ROOT, "README.md"), encoding="utf-8").read()
    check("ver.README对账", "Current: v%s" % hxt_core.__version__ in rm)

def main():
    for fn in (test_officialese, test_goldset_flow, test_meta, test_version):
        print("── %s" % fn.__name__)
        fn()
    print("\n通过 %d / 失败 %d" % (len(PASS), len(FAIL)))
    if FAIL:
        print("FAILED:", *FAIL, sep="\n  - ")
        sys.exit(1)

if __name__ == "__main__":
    main()
