# -*- coding: utf-8 -*-
"""test_v53600 — v5.36.0 作者声音保持度（voice.py 三指标）版。"""
import os, sys, tempfile, subprocess, shutil
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..")
SCRIPTS = os.path.join(ROOT, "scripts")
sys.path.insert(0, SCRIPTS)
sys.dont_write_bytecode = True
import hxt_core, voice
PASS, FAIL = [], []
def check(name, cond, detail=""):
    (PASS if cond else FAIL).append(name)
    print(("PASS  " if cond else "FAIL  ") + name + (("  " + detail) if detail and not cond else ""))
def run(args):
    env = dict(os.environ, PYTHONIOENCODING="utf-8")
    return subprocess.run([sys.executable] + args, capture_output=True,
                          text=True, encoding="utf-8", cwd=ROOT, env=env, timeout=300)

_LONG_O = ("众所周知，该方法具有重要意义。本研究回顾性分析 120 例患者，随访 24 个月。"
           "此外，结果具有显著差异。综上所述，方案完全可行。结论十分明确。"
           "然而，研究存在一定局限。首先，样本规模有限。其次，随访时间较短。"
           "值得注意的是，结果仍具参考价值。未来需要多中心验证。\n")
_LONG_M = ("该方法的意义不言自明。本研究回顾性分析 120 例患者，随访 24 个月。"
           "此外，结果具有显著差异。综上，方案完全可行。结论十分明确。"
           "然而，研究存在一定局限。首先，样本规模有限。其次，随访时间较短。"
           "值得注意的是，结果仍具参考价值。未来需要多中心验证。\n")
_UNIF = ("研究开展。数据整理。随访完成。结果分析。差异评估。方案验证。"
         "结论给出。局限说明。样本讨论。时间核对。价值评估。验证规划。\n")

def test_voice_module():
    r = voice.voice_retention(_LONG_O, _LONG_M)
    check("v.轻度=保持/轻微", r["grade"] in ("保持", "轻微漂移"), str(r))
    r2 = voice.voice_retention(_LONG_O, _UNIF)
    check("v.统一化=明显漂移", r2["grade"] == "明显漂移", str(r2["grade"]))
    check("v.指标区间", 0 <= r["opener_sim"] <= 1 and 0 <= r2["drift_len"] < 3)
    r3 = voice.voice_retention("短句一。短句二。", "短句一改。短句二改。")
    check("v.短文不判级", "不判级" in r3["grade"])

def test_compare_integrate():
    td = tempfile.mkdtemp()
    a = os.path.join(td, "a.txt"); b = os.path.join(td, "b.txt")
    open(a, "w", encoding="utf-8").write(_LONG_O)
    open(b, "w", encoding="utf-8").write(_LONG_M)
    try:
        r = run([SCRIPTS + "/compare.py", a, b, "--stat"])
        check("c.stat含声音", "作者声音保持" in r.stdout, r.stdout[-160:])
        r2 = run([SCRIPTS + "/compare.py", a, b, "--json"])
        import json as _j
        d = _j.loads(r2.stdout)
        check("c.json键", "voice_retention" in d and "grade" in d["voice_retention"])
        r3 = run([SCRIPTS + "/stylecheck.py", a, b, "--compare"])
        check("c.stylecheck含声音", "作者声音保持度" in r3.stdout, r3.stdout[-160:])
    finally:
        shutil.rmtree(td, ignore_errors=True)

def test_wiring():
    fs = open(os.path.join(ROOT, "references/feature_status.md"), encoding="utf-8").read()
    check("w.fs双语", fs.count("| v5.36 |") >= 1 and fs.count("| Stable | v5.36 |") >= 1)
    api = open(os.path.join(ROOT, "references/api.md"), encoding="utf-8").read()
    check("w.api注", "voice.py" in api)

def test_version():
    check("ver.5.36.0", hxt_core.__version__ == "5.38.0", hxt_core.__version__)
    rm = open(os.path.join(ROOT, "README.md"), encoding="utf-8").read()
    check("ver.README对账", "Current: v%s" % hxt_core.__version__ in rm)

def main():
    for fn in (test_voice_module, test_compare_integrate, test_wiring, test_version):
        print("── %s" % fn.__name__)
        fn()
    print("\n通过 %d / 失败 %d" % (len(PASS), len(FAIL)))
    if FAIL:
        print("FAILED:", *FAIL, sep="\n  - ")
        sys.exit(1)

if __name__ == "__main__":
    main()
