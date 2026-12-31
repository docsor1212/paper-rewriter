# -*- coding: utf-8 -*-
"""test_v52500 — v5.25.0 transform --stat 改动统计 + detect --sentences --csv 逐句导出版。

覆盖：
  1. --stat 三形态（人读/互斥 rc2/缺省不受影响）+ 统计字段正确性
  2. --sentences --csv（BOM CSV 表头+行数+字段）
  3. 提示行更新（--csv 双语义）
  4. 文档接线（五类行/速查行/examples/feature_status 双语）+ 版本锚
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

_T = "众所周知，该方法具有重要意义。本研究分析 ２０２４ 年的 １２０ 例患者。\n"


def _mktmp(suffix=".txt", body=_T):
    fd, fp = tempfile.mkstemp(suffix=suffix)
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        f.write(body)
    return fp


def test_stat():
    fp = _mktmp()
    out = fp + ".out"
    try:
        r = run_cli([SCRIPTS + "/transform.py", fp, "-o", out, "--stat"])
        check("s.rc0", r.returncode == 0, r.stderr[-120:])
        check("s.标题", "== 改动统计 ==" in r.stdout)
        check("s.字符行", "字符:" in r.stdout and "句数:" in r.stdout)
        check("s.分数行", "前后特征分" in r.stdout and "机械层预期" in r.stdout)
        check("s.明细", "替换明细" in r.stdout)
        check("s.全角归一命中", "全角字母数字归一" in r.stdout)
        check("s.口径行", "机械清洗只覆盖语法安全层" in r.stdout)
        check("s.输出已写", os.path.exists(out))
        # 缺省（无 --stat）不受影响：仍是 JSON 报告
        r2 = run_cli([SCRIPTS + "/transform.py", fp, "-o", out])
        d2 = json.loads(r2.stdout)
        check("s.缺省JSON保留", d2.get("input_chars") == len(_T.rstrip("\n")) + 1 or "input_chars" in d2)
        # 互斥
        r3 = run_cli([SCRIPTS + "/transform.py", fp, "--stat", "--dry-run"])
        check("s.dryrun互斥rc2", r3.returncode == 2 and "互斥" in r3.stderr, str(r3.returncode))
        r4 = run_cli([SCRIPTS + "/transform.py", fp, "--stat", "--batch", "/tmp"])
        check("s.batch互斥rc2", r4.returncode == 2, str(r4.returncode))
    finally:
        for x in (fp, out):
            if os.path.exists(x):
                os.unlink(x)


def test_sentences_csv():
    fp = _mktmp(body="众所周知，深度学习具有十分广阔的应用前景。本研究回顾性分析 218 例患者。\n")
    csvp = fp + ".csv"
    try:
        r = run_cli([SCRIPTS + "/detect.py", fp, "--sentences", "--csv", csvp])
        check("c.rc0", r.returncode == 0, r.stderr[-120:])
        check("c.写盘提示", "逐句归因 CSV 已写入" in r.stderr)
        raw = open(csvp, "rb").read()
        check("c.BOM", raw[:3] == b"\xef\xbb\xbf")
        text = raw.decode("utf-8-sig")
        lines = text.strip().split("\n")
        # v6.9 增 span 列
        check("c.表头", lines[0].rstrip("\r") == "i,score,level,top,hits,text,spans", repr(lines[0]))
        check("c.行数", len(lines) == 3, str(len(lines)))
        check("c.首行命中", "32" in lines[1] and "众所周知" in lines[1], lines[1][:60])
        # 不带 --csv 不写盘
        r2 = run_cli([SCRIPTS + "/detect.py", fp, "--sentences"])
        check("c.缺省无csv提示", "逐句归因 CSV" not in r2.stderr)
        # 提示行更新（--csv 无 batch/sentences 时）
        r3 = run_cli([SCRIPTS + "/detect.py", fp, "--csv", "/tmp/_x.csv"])
        check("c.提示行双语义", "或 --sentences（逐句表）" in r3.stderr)
    finally:
        for x in (fp, csvp):
            if os.path.exists(x):
                os.unlink(x)


def test_wiring():
    zh = open(os.path.join(ROOT, "SKILL_ZH.md"), encoding="utf-8").read()
    en = open(os.path.join(ROOT, "SKILL.md"), encoding="utf-8").read()
    check("w.ZH批量行stat", "改动统计 --stat" in zh)
    check("w.ZH逐句csv", "`--csv` 导出逐句表" in zh)
    check("w.EN批量行stat（v5.39 缩写形态）", "stats --stat/--csv" in en)
    check("w.EN逐句csv（v5.34 代际放宽：简写形态）", "exports it" in en or "exports the per-sentence table" in en)
    ex = open(os.path.join(ROOT, "references/examples.md"), encoding="utf-8").read()
    check("w.examples段", "--sentences --csv" in ex and "== 改动统计 ==" in ex)
    fs = open(os.path.join(ROOT, "references/feature_status.md"), encoding="utf-8").read()
    check("w.fs双语行", fs.count("| v5.25 |") >= 1 and fs.count("| Stable | v5.25 |") >= 1)


def test_version():
    check("ver.5.25.0", hxt_core.__version__ == "7.1.0", hxt_core.__version__)
    rm = open(os.path.join(ROOT, "README.md"), encoding="utf-8").read()
    check("ver.README对账", "Current: v%s" % hxt_core.__version__ in rm)


def main():
    for fn in (test_stat, test_sentences_csv, test_wiring, test_version):
        print("── %s" % fn.__name__)
        fn()
    print("\n通过 %d / 失败 %d" % (len(PASS), len(FAIL)))
    if FAIL:
        print("FAILED:", *FAIL, sep="\n  - ")
        sys.exit(1)


if __name__ == "__main__":
    main()
