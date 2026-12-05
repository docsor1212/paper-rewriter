# -*- coding: utf-8 -*-
"""test_v52800 — v5.28.0 逐句归因进 HTML 报告版。

覆盖：
  1. --sentences --html（报告含归因表/高分句高亮 class/口径注脚）
  2. 缺省 --html 不带归因卡（零变化）
  3. 文档接线（SKILL 双语/examples/feature_status 双语）+ 版本锚
"""
import os, re, subprocess, sys, tempfile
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

_T = ("众所周知，深度学习具有十分广阔的应用前景。本研究回顾性分析 218 例患者。"
      "首先，综上所述，该方法具有重要意义。这一举措为行业发展注入强劲动力，"
      "按下了快进键，为项目建设交出答卷，谱写了新篇章。\n")


def test_html_attrib():
    td = tempfile.mkdtemp()
    fp = os.path.join(td, "t.txt")
    open(fp, "w", encoding="utf-8").write(_T)
    h1 = os.path.join(td, "with.html")
    h2 = os.path.join(td, "plain.html")
    try:
        r = run_cli([SCRIPTS + "/detect.py", fp, "--sentences", "--html", h1])
        check("h.rc0", r.returncode == 0, r.stderr[-100:])
        html = open(h1, encoding="utf-8").read()
        check("h.归因卡", "逐句归因" in html and "<table>" in html)
        check("h.口径注脚", "非全文分拆分" in html)
        check("h.高分高亮", "class='bad'" in html)
        check("h.句摘在", "众所周知" in html)
        check("h.行数与句数一致", html.count("<tr") >= 4)  # 表头行+至少 3 句
        # 缺省不带
        r2 = run_cli([SCRIPTS + "/detect.py", fp, "--html", h2])
        html2 = open(h2, encoding="utf-8").read()
        check("h.缺省无卡", "逐句归因" not in html2)
    finally:
        import shutil
        shutil.rmtree(td, ignore_errors=True)


def test_wiring():
    zh = open(os.path.join(ROOT, "SKILL_ZH.md"), encoding="utf-8").read()
    en = open(os.path.join(ROOT, "SKILL.md"), encoding="utf-8").read()
    check("w.ZH速查", "--sentences --html 报告.html" in zh)
    check("w.EN速查", "--sentences --html report.html" in en)
    ex = open(os.path.join(ROOT, "references/examples.md"), encoding="utf-8").read()
    check("w.examples", "--sentences --html 归因报告.html" in ex)
    fs = open(os.path.join(ROOT, "references/feature_status.md"), encoding="utf-8").read()
    check("w.fs双语", fs.count("| v5.28 |") >= 1 and fs.count("| Stable | v5.28 |") >= 1)
    # 行序对账（ZH 降序/EN 升序——5.28 行插入后仍须成立）
    key = lambda s: tuple(int(x) for x in s.split("."))
    zhv = [x for x in re.findall(r"\| 稳定 \| v([\d.]+) \|", fs) if key(x) >= (5, 8)]
    env = [x for x in re.findall(r"\| Stable \| v([\d.]+) \|", fs) if key(x) >= (5, 8)]
    check("w.ZH降序保持", zhv == sorted(zhv, key=key, reverse=True), str(zhv[:4]))
    check("w.EN升序保持", env == sorted(env, key=key), str(env[-4:]))


def test_version():
    check("ver.5.28.0", hxt_core.__version__ == "5.29.0", hxt_core.__version__)
    rm = open(os.path.join(ROOT, "README.md"), encoding="utf-8").read()
    check("ver.README对账", "Current: v%s" % hxt_core.__version__ in rm)
    for name, anchor in (("SKILL_ZH.md", "功能状态（v%s）"), ("SKILL.md", "## Feature status (v%s)")):
        t = open(os.path.join(ROOT, name), encoding="utf-8").read()
        check("ver.%s" % name, anchor % hxt_core.__version__ in t)


def main():
    for fn in (test_html_attrib, test_wiring, test_version):
        print("── %s" % fn.__name__)
        fn()
    print("\n通过 %d / 失败 %d" % (len(PASS), len(FAIL)))
    if FAIL:
        print("FAILED:", *FAIL, sep="\n  - ")
        sys.exit(1)


if __name__ == "__main__":
    main()
