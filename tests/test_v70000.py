# -*- coding: utf-8 -*-
"""test_v70000 — v7.0.0 major：功能分层特征库 + 归属诚实边界。"""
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

def test_strata():
    hxt_core.clear_pattern_cache()
    r = hxt_core.scan("What makes this hard? The answer lies in tooling. It isn't just nice. It's essential.")
    st = r.get("signal_strata")
    check("s.分层在位", isinstance(st, dict) and "counts" in st)
    check("s.四层完整", set(st["counts"]) == {"rhetorical_setup", "paired_elevation",
                                              "meta_transition", "assurance_close"})
    check("s.分层命中", sum(st["counts"].values()) >= 3, str(st["counts"]))
    check("s.归属诚实", st["attribution_reliable"] is False and "趋同" in st["note"])
    # 中文文本不注入 EN 分层
    r2 = hxt_core.scan("综上所述，本研究多措并举提质增效。")
    check("s.zh 不注入", r2.get("signal_strata") is None)

def test_major_version():
    check("v.major 进位", tuple(int(x) for x in hxt_core.__version__.split(".")) >= (7, 0, 0))
    d = json.load(open(os.path.join(SCRIPTS, "patterns_en.json"), encoding="utf-8"))
    check("v.分层元数据", d["signal_strata"]["_meta"]["attribution_reliable"] is False)
    import re as _re; check("v.lib_version", bool(_re.match(r"\d+\.\d+\.\d+$", str(d["_meta"]["lib_version"]))))

def test_no_score_change():
    # 信息层：goldset 快照应零漂移（在电池外单独核对）
    import subprocess
    r = subprocess.run([sys.executable, SCRIPTS + "/goldset_check.py"],
                       capture_output=True, text=True, cwd=ROOT)
    check("g.goldset 零漂移", "GOLDSET_OK" in r.stdout)

if __name__ == "__main__":
    test_strata()
    test_major_version()
    test_no_score_change()
    print("\n== test_v70000: PASS=%d FAIL=%d" % (len(PASS), len(FAIL)))
    sys.exit(1 if FAIL else 0)
