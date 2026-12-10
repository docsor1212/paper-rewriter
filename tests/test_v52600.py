# -*- coding: utf-8 -*-
"""test_v52600 — v5.26.0 豁免清单预检 + check_stats 批量 CSV 导出版。

覆盖：
  1. validate --allow-list（好清单 OK/坏正则 FAIL/超长行 FAIL/缺路径 rc2）
  2. check_stats --batch --csv（BOM+表头+文件行+跨文件行）
  3. 文档接线（五类行/INDEX/feature_status 双语）+ 版本锚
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


def test_allowlist_validate():
    td = tempfile.mkdtemp()
    good = os.path.join(td, "good.txt")
    open(good, "w", encoding="utf-8").write("# 注释\n术语甲\nre:提供了有力的\\w+支撑\n")
    r = run_cli([SCRIPTS + "/learn_guards.py", "validate", good, "--allow-list"])
    check("a.好清单rc0", r.returncode == 0 and "VALIDATE OK" in r.stdout, r.stderr[-100:])
    check("a.分类计数", "纯词 1 项" in r.stdout and "re: 正则 1 条" in r.stdout)
    bad = os.path.join(td, "bad.txt")
    open(bad, "w", encoding="utf-8").write("术语甲\nre:[unclosed\n")
    r2 = run_cli([SCRIPTS + "/learn_guards.py", "validate", bad, "--allow-list"])
    check("a.坏正则FAIL", r2.returncode == 1 and "坏正则" in r2.stderr and "[unclosed" in r2.stderr,
          str(r2.returncode))
    long_f = os.path.join(td, "long.txt")
    open(long_f, "w", encoding="utf-8").write("长" * 130 + "\n")
    r3 = run_cli([SCRIPTS + "/learn_guards.py", "validate", long_f, "--allow-list"])
    check("a.超长FAIL", r3.returncode == 1 and "超 120 字符" in r3.stderr, str(r3.returncode))
    r4 = run_cli([SCRIPTS + "/learn_guards.py", "validate", "--allow-list"])
    check("a.缺路径rc2", r4.returncode == 2, str(r4.returncode))
    # 与 verify 运行时同款清单可用
    doc = os.path.join(td, "d.txt")
    open(doc, "w", encoding="utf-8").write("术语甲研究。\n")
    r5 = run_cli([SCRIPTS + "/verify.py", doc, doc, "--allow-list", good])
    check("a.verify兼容", r5.returncode in (0, 1), str(r5.returncode))


def test_stats_csv():
    td = tempfile.mkdtemp()
    open(os.path.join(td, "a.md"), "w", encoding="utf-8").write("共纳入 120 例，其中 60 例为男性。\n")
    open(os.path.join(td, "b.md"), "w", encoding="utf-8").write("本研究纳入 118 例患者。\n")
    csvp = os.path.join(td, "out.csv")
    r = run_cli([SCRIPTS + "/check_stats.py", "--batch", td, "--csv", csvp])
    check("c.rc0或1", r.returncode in (0, 1), str(r.returncode))
    check("c.提示", "批量汇总 CSV 已写入" in r.stderr)
    raw = open(csvp, "rb").read()
    check("c.BOM", raw[:3] == b"\xef\xbb\xbf")
    lines = raw.decode("utf-8-sig").strip().split("\n")
    check("c.表头", lines[0].rstrip("\r") == "file,issues,kinds", repr(lines[0]))
    names = [l.split(",")[0] for l in lines[1:]]
    check("c.文件行", "a.md" in names and "b.md" in names, str(names))
    check("c.跨文件行", "__cross_hard__" in names and "__cross_candidate__" in names, str(names))


def test_wiring():
    zh = open(os.path.join(ROOT, "SKILL_ZH.md"), encoding="utf-8").read()
    en = open(os.path.join(ROOT, "SKILL.md"), encoding="utf-8").read()
    check("w.ZH统计行csv", "统计一致性 --html/--csv" in zh)
    check("w.ZH守卫行预检", "豁免清单预检 --allow-list" in zh)
    check("w.EN统计行csv", "consistency --html / --csv" in en)
    check("w.EN守卫行预检", "allow-list precheck --allow-list" in en)
    idx = open(os.path.join(ROOT, "references/INDEX.md"), encoding="utf-8").read()
    check("w.INDEX预检行", "validate 清单.txt --allow-list" in idx)
    fs = open(os.path.join(ROOT, "references/feature_status.md"), encoding="utf-8").read()
    check("w.fs双语行", fs.count("| v5.26 |") >= 1 and fs.count("| Stable | v5.26 |") >= 1)


def test_version():
    check("ver.5.26.0", hxt_core.__version__ == "5.36.0", hxt_core.__version__)
    rm = open(os.path.join(ROOT, "README.md"), encoding="utf-8").read()
    check("ver.README对账", "Current: v%s" % hxt_core.__version__ in rm)


def main():
    for fn in (test_allowlist_validate, test_stats_csv, test_wiring, test_version):
        print("── %s" % fn.__name__)
        fn()
    print("\n通过 %d / 失败 %d" % (len(PASS), len(FAIL)))
    if FAIL:
        print("FAILED:", *FAIL, sep="\n  - ")
        sys.exit(1)


if __name__ == "__main__":
    main()
