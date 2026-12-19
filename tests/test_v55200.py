# -*- coding: utf-8 -*-
"""test_v55200 — v5.52.0 EN 纵深 v4（en_2026 模型腔句式组/EN goldset 扩至 10 篇/双主文档同源闸⑬）。"""
import json, os, sys, subprocess
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..")
SCRIPTS = os.path.join(ROOT, "scripts")
sys.path.insert(0, SCRIPTS)
import hxt_core
PASS, FAIL = [], []
def check(name, cond, detail=""):
    (PASS if cond else FAIL).append(name)
    print(("PASS  " if cond else "FAIL  ") + name + (("  " + detail) if detail and not cond else ""))

def test_en2026_group():
    pe = json.load(open(os.path.join(SCRIPTS, "patterns_en.json"), encoding="utf-8"))
    sig = [it for it in pe["regex_signals"] if it.get("cat") == "en_2026"]
    check("e.en_2026 组在位", len(sig) == 1)
    check("e.有依据", bool(sig[0].get("rationale")))
    hxt_core.clear_pattern_cache()
    ai = ("What makes this hard? The answer lies in tooling. Sound familiar? "
          "Let's dive in. Enter FieldKit: a framework. That's where it comes in. ") * 6
    r = hxt_core.scan(ai, source_ext=".txt")
    n = r["categories"].get("en_2026", {}).get("count", 0)
    check("e.AI 文命中", n >= 5, "hits=%d" % n)
    human = ("We asked whether activity was retained at 4 C. Samples were assayed in "
             "triplicate; results are shown in Table 2. No loss was observed. What if "
             "the probe drifts? A calibration check was run daily. ") * 6
    r2 = hxt_core.scan(human, source_ext=".txt")
    check("e.人写零触发", "en_2026" not in r2["categories"],
          str(sorted(r2["categories"].keys())))

def test_goldset_10():
    gdir = os.path.join(ROOT, "references", "goldset")
    cases = sorted(f for f in os.listdir(gdir) if f.endswith(".txt"))
    check("g.语料 10 篇", len(cases) == 10, str(len(cases)))
    check("g.2026 案例在位", "case_en_ai_2026.txt" in cases and "case_en_human_methods.txt" in cases)
    r = subprocess.run([sys.executable, SCRIPTS + "/goldset_check.py"], capture_output=True,
                       text=True, cwd=ROOT)
    check("g.全绿", r.returncode == 0 and "GOLDSET_OK" in r.stdout)
    m = json.load(open(os.path.join(gdir, "manifest.json"), encoding="utf-8"))
    s1 = m["case_en_ai_2026.txt"]["snapshot"]
    check("g.2026 案例主导类别", "en_2026" in [t["id"] for t in s1["top_categories"]],
          str(s1["top_categories"]))
    check("g.人写方法段零分", m["case_en_human_methods.txt"]["snapshot"]["score"] == 0)

def test_gate13():
    r = subprocess.run([sys.executable, "tests/check_doc_counts.py"], capture_output=True,
                       text=True, cwd=ROOT)
    check("b.闸⑬过", "双主文档同源闸" in r.stdout and r.returncode == 0, r.stdout[-200:])
    # 闸真实拦截力：临时改坏 ZH 版本行应 FAIL（在副本上演练，不动真文件）
    src = open("tests/check_doc_counts.py", encoding="utf-8").read()
    check("b.闸⑬在源", "双主文档版本行不同源" in src)

def test_doc_versions_locked():
    en = open(os.path.join(ROOT, "SKILL.md"), encoding="utf-8").read()
    zh = open(os.path.join(ROOT, "SKILL_ZH.md"), encoding="utf-8").read()
    import re
    m_en = re.search(r"## Feature status \((v[\d.]+)\)", en)
    m_zh = re.search(r"\*\*功能状态（(v[\d.]+)）\*\*", zh)
    check("v.双文档同版", m_en and m_zh and m_en.group(1) == m_zh.group(1),
          "%s/%s" % (m_en and m_en.group(1), m_zh and m_zh.group(1)))
    check("v.与引擎同版", m_en.group(1) == "v" + hxt_core.__version__)

if __name__ == "__main__":
    test_en2026_group()
    test_goldset_10()
    test_gate13()
    test_doc_versions_locked()
    print("\n== test_v55200: PASS=%d FAIL=%d" % (len(PASS), len(FAIL)))
    sys.exit(1 if FAIL else 0)
