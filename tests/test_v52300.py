# -*- coding: utf-8 -*-
"""test_v52300 — v5.23.0 calibrate --sweep 阈值网格扫描 + learn_guards diff 词表对比版。

覆盖：
  1. --sweep 三形态（人读/JSON/与 --coverage 互斥 exit 2）+ 现役档人稿零触发判据
  2. sweep 与校准表自洽（现役档结果与普通模式 human_clears 一致）
  3. diff 术语级三段（新增/删除/变更）+ JSON + 同文件零差异
  4. 文档接线（SKILL 双语五类行/calibration/customization/INDEX/feature_status）
  5. 版本锚
"""
import json
import os, subprocess, sys, tempfile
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


def test_sweep():
    r = run_cli([SCRIPTS + "/calibrate.py", "--sweep"])
    check("sw.人读 rc0", r.returncode == 0, r.stderr[-120:])
    check("sw.表头在", "阈值网格扫描" in r.stdout and "0.4" in r.stdout)
    check("sw.现役档括标", "[1.00×" in r.stdout)
    check("sw.口径行", "不构成检测力声明" in r.stdout)
    check("sw.CALIBRATION_OK", "CALIBRATION_OK" in r.stdout)
    # JSON
    r2 = run_cli([SCRIPTS + "/calibrate.py", "--sweep", "--json"])
    d = json.loads(r2.stdout)
    check("sw.json旗标", d.get("sweep") is True and d.get("factors") == [0.4, 0.6, 0.8, 1.0, 1.2, 1.5])
    check("sw.五信号", len(d["table"]) == len({k for k in d["table"] and [r["signal"] for r in d["table"]]}),
          str(len(d["table"])))
    cur_zero = all(next(c for c in r["cells"] if c["current"])["human"] == 0 for r in d["table"])
    check("sw.现役档人稿零", cur_zero)
    # 与普通校准自洽：普通模式 human_clears 全真
    r3 = run_cli([SCRIPTS + "/calibrate.py", "--json"])
    d3 = json.loads(r3.stdout)
    check("sw.与校准自洽", not d3.get("violations") and cur_zero)
    # 互斥
    r4 = run_cli([SCRIPTS + "/calibrate.py", "--sweep", "--coverage"])
    check("sw.互斥rc2", r4.returncode == 2 and "互斥" in r4.stderr, str(r4.returncode))


_LEX_A = {"term_guards": [{"term": "示例术语", "allow_before": ["作为"], "allow_after": []}],
          "vocabulary": [{"w": "示例黑话", "alt": "规范说法", "fam": "custom"}],
          "ai_freq_vocab": [{"w": "示例高频词"}]}
_LEX_B = {"term_guards": [{"term": "示例术语", "allow_before": ["作为", "基于"], "allow_after": []},
                           {"term": "新术语", "allow_before": [], "allow_after": ["功能"]}],
          "vocabulary": [{"w": "示例黑话", "alt": "规范说法", "fam": "custom"},
                          {"w": "新增黑话", "alt": "说法", "fam": "custom"}]}


def test_diff():
    td = tempfile.mkdtemp()
    fa, fb = os.path.join(td, "A.json"), os.path.join(td, "B.json")
    json.dump(_LEX_A, open(fa, "w", encoding="utf-8"), ensure_ascii=False)
    json.dump(_LEX_B, open(fb, "w", encoding="utf-8"), ensure_ascii=False)
    try:
        r = run_cli([SCRIPTS + "/learn_guards.py", "diff", fa, fb])
        check("df.人读 rc0", r.returncode == 0, r.stderr[-120:])
        check("df.新增段", "新术语" in r.stdout and "新增黑话" in r.stdout)
        check("df.删除段", "示例高频词" in r.stdout and "删除" in r.stdout)
        check("df.变更段", "示例术语" in r.stdout and "变更" in r.stdout)
        r2 = run_cli([SCRIPTS + "/learn_guards.py", "diff", fa, fb, "--json"])
        d = json.loads(r2.stdout)
        check("df.json计数", d["diff"] == 4, str(d["diff"]))  # +term_guards 新增/+vocabulary 新增/~term_guards 变更/-ai_freq 删除
        check("df.jsonadded", [x["term"] for x in d["added"]["term_guards"]] == ["新术语"])
        check("df.jsonchanged", d["changed"]["term_guards"][0]["key"] == "示例术语")
        check("df.jsonremoved", [x["w"] for x in d["removed"]["ai_freq_vocab"]] == ["示例高频词"])
        r3 = run_cli([SCRIPTS + "/learn_guards.py", "diff", fa, fa])
        check("df.同文件零差异", "两份词表一致" in r3.stdout)
        # 坏文件
        bad = os.path.join(td, "bad.json")
        open(bad, "w", encoding="utf-8").write("{oops")
        r4 = run_cli([SCRIPTS + "/learn_guards.py", "diff", bad, fa])
        check("df.坏JSONrc2", r4.returncode == 2 and "不可解析" in r4.stderr, str(r4.returncode))
        r5 = run_cli([SCRIPTS + "/learn_guards.py", "diff", os.path.join(td, "none.json"), fa])
        check("df.缺文件rc2", r5.returncode == 2 and "不存在" in r5.stderr, str(r5.returncode))
    finally:
        import shutil
        shutil.rmtree(td, ignore_errors=True)


def test_wiring():
    zh = open(os.path.join(ROOT, "SKILL_ZH.md"), encoding="utf-8").read()
    en = open(os.path.join(ROOT, "SKILL.md"), encoding="utf-8").read()
    check("w.ZH诊断行sweep", "--coverage/--sweep" in zh and "validate·diff" in zh)
    check("w.ZH速查sweep", "阈值扫描**：`calibrate --sweep`" in zh)
    check("w.EN诊断行sweep", "--coverage / threshold sweep --sweep" in en and "validate · diff" in en)
    check("w.EN速查sweep", "**Threshold sweep**" in en)
    cal = open(os.path.join(ROOT, "references/calibration.md"), encoding="utf-8").read()
    check("w.calibration用法", "--sweep" in cal and "六档" in cal)
    cus = open(os.path.join(ROOT, "references/customization.md"), encoding="utf-8").read()
    check("w.customization_diff", "learn_guards.py diff" in cus)
    idx = open(os.path.join(ROOT, "references/INDEX.md"), encoding="utf-8").read()
    check("w.INDEX两行", "--sweep" in idx and "diff A.json B.json" in idx)


def test_version():
    check("ver.5.23.0", hxt_core.__version__ == "5.25.0", hxt_core.__version__)
    rm = open(os.path.join(ROOT, "README.md"), encoding="utf-8").read()
    check("ver.README对账", "Current: v%s" % hxt_core.__version__ in rm)
    fs = open(os.path.join(ROOT, "references/feature_status.md"), encoding="utf-8").read()
    check("ver.fs双语行", fs.count("| v5.23 |") >= 1 and fs.count("| Stable | v5.23 |") >= 1)


def main():
    for fn in (test_sweep, test_diff, test_wiring, test_version):
        print("── %s" % fn.__name__)
        fn()
    print("\n通过 %d / 失败 %d" % (len(PASS), len(FAIL)))
    if FAIL:
        print("FAILED:", *FAIL, sep="\n  - ")
        sys.exit(1)


if __name__ == "__main__":
    main()
