# -*- coding: utf-8 -*-
"""test_v52400 — v5.24.0 帮助分组 + pipeline --sentences-top + 双文件名披露版。

覆盖：
  1. 三脚本 --help 分组（常用/高级两组在位+常用组参数齐全+--version 例外）
  2. pipeline --sentences-top（Top N 降序/缺省零变化/batch 互斥 rc2）
  3. 双文件名披露行（双语在位）
  4. 文档接线（五类行/速查行/feature_status 双语）+ 版本锚
"""
import os, re, subprocess, sys
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..")
SCRIPTS = os.path.join(ROOT, "scripts")
sys.path.insert(0, SCRIPTS)
import hxt_core
PASS, FAIL = [], []
def check(name, cond, detail=""):
    (PASS if cond else FAIL).append(name)
    print(("PASS  " if cond else "FAIL  ") + name + (("  " + detail) if detail and not cond else ""))
def run_cli(args):
    env = dict(os.environ, PYTHONIOENCODING="utf-8")
    return subprocess.run([sys.executable] + args, capture_output=True,
                          text=True, encoding="utf-8", cwd=ROOT, env=env, timeout=300)


def test_help_groups():
    spec = {
        "detect.py": ({"-j", "--top", "--sentences", "--batch", "-s", "--lang"},
                      {"--fail-under", "--exit-verdict", "--summary-json", "--lexicon"}),
        "transform.py": ({"-o", "--batch", "--dry-run", "--deep", "--track"},
                         {"--csv", "--lexicon", "--lang", "-q"}),
        "pipeline.py": ({"-o", "--terms", "--bundle", "--exit-verdict", "--summary"},
                        {"--html", "--track", "--handoff", "--max-length-change"}),
    }
    for fn, (common, adv) in spec.items():
        r = run_cli([SCRIPTS + "/" + fn, "--help"])
        check("h.%s rc0" % fn, r.returncode == 0, r.stderr[-100:])
        out = r.stdout
        ci = out.index("常用")
        ai = out.index("高级与 CI 集成")
        check("h.%s 组序" % fn, ci < ai)
        common_seg = out[ci:ai]
        adv_seg = out[ai:]
        for fl in common:
            check("h.%s 常用组 %s" % (fn, fl), fl in common_seg)
        for fl in adv:
            check("h.%s 高级组 %s" % (fn, fl), fl in adv_seg)
        check("h.%s version例外" % fn, "--version" not in common_seg and "--version" not in adv_seg)


def test_sentences_top():
    fp = os.path.join("/tmp", "_v524_st.txt")
    open(fp, "w", encoding="utf-8").write(
        "众所周知，深度学习具有十分广阔的应用前景。本研究回顾性分析 218 例患者。"
        "首先，综上所述，该方法具有重要意义。\n")
    out_fp = fp + ".out"
    try:
        r = run_cli([SCRIPTS + "/pipeline.py", fp, "-o", out_fp, "--sentences-top", "2"])
        check("st.rc0", r.returncode == 0, r.stderr[-120:])
        check("st.Top段在", "特征最密句 Top2" in r.stdout)
        # 降序：第一条分数 ≥ 第二条
        scores = [int(x) for x in re.findall(r"\[\s*(\d+) ", r.stdout[r.stdout.index("特征最密句"):])]
        check("st.降序", len(scores) == 2 and scores[0] >= scores[1], str(scores))
        # 缺省零变化
        r2 = run_cli([SCRIPTS + "/pipeline.py", fp, "-o", out_fp])
        check("st.缺省无段", "特征最密句" not in r2.stdout)
        # batch 互斥
        r3 = run_cli([SCRIPTS + "/pipeline.py", fp, "--sentences-top", "3", "--batch", "/tmp"])
        check("st.batch互斥rc2", r3.returncode == 2 and "互斥" in r3.stderr, str(r3.returncode))
    finally:
        for x in (fp, out_fp):
            if os.path.exists(x):
                os.unlink(x)


def test_dual_disclosure():
    zh = open(os.path.join(ROOT, "SKILL_ZH.md"), encoding="utf-8").read()
    en = open(os.path.join(ROOT, "SKILL.md"), encoding="utf-8").read()
    check("d.ZH披露", "不同分发渠道的安装包可能将其中一份以 `SKILL.md` 文件名呈现" in zh)
    check("d.EN披露", "Distribution channels may present either one under the `SKILL.md` filename" in en)
    check("d.ZH五类行sentences-top", "pipeline --sentences-top" in zh)
    check("d.EN五类行sentences-top", "pipeline --sentences-top" in en)


def test_wiring():
    fs = open(os.path.join(ROOT, "references/feature_status.md"), encoding="utf-8").read()
    check("w.fs双语行", fs.count("| v5.24 |") >= 1 and fs.count("| Stable | v5.24 |") >= 1)
    zh = open(os.path.join(ROOT, "SKILL_ZH.md"), encoding="utf-8").read()
    check("w.ZH速查变体", "--sentences-top 3" in zh)


def test_version():
    check("ver.5.24.0", hxt_core.__version__ == "5.37.0", hxt_core.__version__)
    rm = open(os.path.join(ROOT, "README.md"), encoding="utf-8").read()
    check("ver.README对账", "Current: v%s" % hxt_core.__version__ in rm)
    for name, anchor in (("SKILL_ZH.md", "功能状态（v%s）"), ("SKILL.md", "## Feature status (v%s)")):
        t = open(os.path.join(ROOT, name), encoding="utf-8").read()
        check("ver.%s功能行" % name, anchor % hxt_core.__version__ in t)


def main():
    for fn in (test_help_groups, test_sentences_top, test_dual_disclosure,
               test_wiring, test_version):
        print("── %s" % fn.__name__)
        fn()
    print("\n通过 %d / 失败 %d" % (len(PASS), len(FAIL)))
    if FAIL:
        print("FAILED:", *FAIL, sep="\n  - ")
        sys.exit(1)


if __name__ == "__main__":
    main()
