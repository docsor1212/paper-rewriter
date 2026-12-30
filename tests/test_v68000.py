# -*- coding: utf-8 -*-
"""test_v68000 — v6.8.0 AHA 可解释性审计层（detect --audit，信息层不改评分）。"""
import json, os, subprocess, sys
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..")
SCRIPTS = os.path.join(ROOT, "scripts")
env = dict(os.environ, PYTHONIOENCODING="utf-8")
PASS, FAIL = [], []
def check(name, cond, detail=""):
    (PASS if cond else FAIL).append(name)
    print(("PASS  " if cond else "FAIL  ") + name + (("  " + detail) if detail and not cond else ""))

def _detect(text, extra=()):
    return subprocess.run([sys.executable, SCRIPTS + "/detect.py", "-j"] + list(extra),
                          input=text, capture_output=True, text=True, encoding="utf-8",
                          env=env, timeout=90)

def test_audit_json():
    text = "综上所述，本研究多措并举提质增效，值得注意的是该方向具有重要意义。此外，众所周知其影响深远。"
    r0 = _detect(text)
    r1 = _detect(text, ("--audit",))
    check("a.两轮 rc0", r0.returncode == r1.returncode == 0)
    d0, d1 = json.loads(r0.stdout), json.loads(r1.stdout)
    check("a.缺省契约不变", "audit" not in d0)
    check("a.审计注入", "audit" in d1 and isinstance(d1["audit"]["items"], list))
    check("a.评分不变", d0["score"] == d1["score"] == d1["audit"]["score"])
    tiers = {x["evidence_tier"] for x in d1["audit"]["items"]}
    check("a.证据分级", tiers <= {"硬信号", "密度信号", "词表/结构信号"}, str(tiers))
    check("a.依据与核对", all(x.get("rationale") and x.get("cross_check")
                               for x in d1["audit"]["items"]))
    check("a.诚实口径", "非任何官方检测" in d1["audit"]["honest_note"])

def test_audit_human_and_hard_signal():
    text = "Hope this helps! As an AI language model, I cannot provide medical advice."
    r = subprocess.run([sys.executable, SCRIPTS + "/detect.py", "--audit"],
                       input=text, capture_output=True, text=True, encoding="utf-8",
                       env=env, timeout=90)
    check("h.人读审计节", "可解释性审计" in r.stdout and "不改评分" in r.stdout)
    d = json.loads(_detect(text, ("--audit",)).stdout)
    hard = [x for x in d["audit"]["items"] if x["evidence_tier"] == "硬信号"]
    check("h.硬信号分级", len(hard) >= 1, str([x["id"] for x in d["audit"]["items"]]))

if __name__ == "__main__":
    test_audit_json()
    test_audit_human_and_hard_signal()
    print("\n== test_v68000: PASS=%d FAIL=%d" % (len(PASS), len(FAIL)))
    sys.exit(1 if FAIL else 0)
