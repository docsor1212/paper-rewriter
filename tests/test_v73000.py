# -*- coding: utf-8 -*-
"""test_v73000 — v7.3.0 行为信号实证探针（NO_SEPARATION 诚实纪律）。"""
import json, os, subprocess, sys
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..")
SCRIPTS = os.path.join(ROOT, "scripts")
env = dict(os.environ, PYTHONIOENCODING="utf-8")
PASS, FAIL = [], []
def check(name, cond, detail=""):
    (PASS if cond else FAIL).append(name)
    print(("PASS  " if cond else "FAIL  ") + name + (("  " + detail) if detail and not cond else ""))

def test_probe():
    r = subprocess.run([sys.executable, SCRIPTS + "/behavior_probe.py", "--json"],
                       capture_output=True, text=True, encoding="utf-8", env=env,
                       cwd=ROOT, timeout=120)
    check("p.rc0", r.returncode == 0, r.stderr[-120:])
    d = json.loads(r.stdout)
    check("p.三信号", len(d["signals"]) == 3)
    check("p.诚实结论", all(s["verdict"] == "NO_SEPARATION" for s in d["signals"]),
          str([s["verdict"] for s in d["signals"]]))
    check("p.诚实口径", "不设判据" in d["honest_note"])

def test_gate_and_manifest():
    sys.path.insert(0, SCRIPTS)
    import behavior_probe as bp
    syn = bp.verdict([{"file": "h%d" % i, "group": "human", "burstiness_cv": 0.1 + i * 0.01}
                      for i in range(4)] +
                     [{"file": "a%d" % i, "group": "ai", "burstiness_cv": 0.5 + i * 0.01}
                      for i in range(4)], "burstiness_cv")
    check("g.真分离可识别", syn["verdict"] == "SEPARATED", str(syn))
    cm = json.load(open(os.path.join(SCRIPTS, "cli_manifest.json"), encoding="utf-8"))
    check("m.manifest 挂载", "behavior_probe.py" in cm["scripts"])

if __name__ == "__main__":
    test_probe()
    test_gate_and_manifest()
    print("\n== test_v73000: PASS=%d FAIL=%d" % (len(PASS), len(FAIL)))
    sys.exit(1 if FAIL else 0)
