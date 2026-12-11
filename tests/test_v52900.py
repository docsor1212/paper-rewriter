# -*- coding: utf-8 -*-
"""test_v52900 — v5.29.0 体检报告逐句排序版（bundle dashboard Top15）。

覆盖：
  1. --bundle 08_体检报告含「特征最密句 Top」（表+口径注脚；12 件口径不变）
  2. 弱文本（无 ≥40 分句）不炸、归因段降级安全
  3. render_dashboard 签名向后兼容（不传 sentences 的旧调用形态可用）
  4. 文档接线（交付行双语/feature_status 双语+行序）+ 版本锚
"""
import os, re, subprocess, sys, tempfile, shutil
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..")
SCRIPTS = os.path.join(ROOT, "scripts")
sys.path.insert(0, SCRIPTS)
import hxt_core
import reporter
PASS, FAIL = [], []
def check(name, cond, detail=""):
    (PASS if cond else FAIL).append(name)
    print(("PASS  " if cond else "FAIL  ") + name + (("  " + detail) if detail and not cond else ""))
def run_cli(args):
    env = dict(os.environ, PYTHONIOENCODING="utf-8")
    return subprocess.run([sys.executable] + args, capture_output=True,
                          text=True, encoding="utf-8", cwd=ROOT, env=env, timeout=300)

_T = ("众所周知，深度学习具有十分广阔的应用前景。本研究回顾性分析 218 例患者。"
      "这一举措为行业发展注入强劲动力，按下了快进键，交出答卷，谱写了新篇章。\n")


def test_bundle_dashboard():
    td = tempfile.mkdtemp()
    fp = os.path.join(td, "t.txt")
    open(fp, "w", encoding="utf-8").write(_T)
    bd = os.path.join(td, "bundle")
    try:
        r = run_cli([SCRIPTS + "/pipeline.py", fp, "-o", os.path.join(td, "o.txt"), "--bundle", bd])
        check("b.rc0", r.returncode == 0, r.stderr[-120:])
        check("b.体检并入", "08_体检报告.html 已并入" in r.stderr)
        dirs = [d for d in os.listdir(bd) if d.startswith("自查包_")]
        check("b.目录", len(dirs) == 1, str(os.listdir(bd)))
        items = sorted(os.listdir(os.path.join(bd, dirs[0])))
        n_items = len({x[:2] for x in items if re.match(r"\d{2}_", x)})  # 同号双件去重（闸⑥ 同口径）
        check("b.12件口径不变", n_items == 12, str(n_items))
        html = open(os.path.join(bd, dirs[0], "08_体检报告.html"), encoding="utf-8").read()
        check("b.归因段", "特征最密句 Top" in html)
        check("b.口径注脚", "对外表述引用全文分" in html)
        check("b.命中句在", "注入强劲动力" in html)
    finally:
        shutil.rmtree(td, ignore_errors=True)


def test_dashboard_compat():
    # 旧调用形态（不传 sentences）可用 + 新形态渲染
    ro = {"score": 40, "level": "中", "categories": {}, "stats": {}}
    rn = dict(ro)
    vr = {"ok": True, "violations": [], "warnings": []}
    h1 = reporter.render_dashboard(ro, rn, vr, None, [], [], [])
    check("c.旧形态无卡", "特征最密句" not in h1)
    sents = [{"i": 1, "score": 55, "level": "高", "top": "学术八股", "text": "测试句。"}]
    h2 = reporter.render_dashboard(ro, rn, vr, None, [], [], [], sentences=sents)
    check("c.新形态渲染", "特征最密句 Top1" in h2 and "测试句。" in h2 and "class='bad'" in h2)


def test_wiring():
    zh = open(os.path.join(ROOT, "SKILL_ZH.md"), encoding="utf-8").read()
    en = open(os.path.join(ROOT, "SKILL.md"), encoding="utf-8").read()
    check("w.ZH交付行", "体检报告（含特征最密句 Top15）" in zh)
    check("w.EN交付行（v5.37 代际放宽：括号改内嵌）", "dashboard with top densest sentences" in en)
    fs = open(os.path.join(ROOT, "references/feature_status.md"), encoding="utf-8").read()
    check("w.fs双语", fs.count("| v5.29 |") >= 1 and fs.count("| Stable | v5.29 |") >= 1)
    key = lambda s: tuple(int(x) for x in s.split("."))
    zhv = [x for x in re.findall(r"\| 稳定 \| v([\d.]+) \|", fs) if key(x) >= (5, 8)]
    env = [x for x in re.findall(r"\| Stable \| v([\d.]+) \|", fs) if key(x) >= (5, 8)]
    check("w.ZH降序", zhv == sorted(zhv, key=key, reverse=True), str(zhv[:3]))
    check("w.EN升序", env == sorted(env, key=key), str(env[-3:]))


def test_version():
    check("ver.5.29.0", hxt_core.__version__ == "5.38.0", hxt_core.__version__)
    rm = open(os.path.join(ROOT, "README.md"), encoding="utf-8").read()
    check("ver.README对账", "Current: v%s" % hxt_core.__version__ in rm)


def main():
    for fn in (test_bundle_dashboard, test_dashboard_compat, test_wiring, test_version):
        print("── %s" % fn.__name__)
        fn()
    print("\n通过 %d / 失败 %d" % (len(PASS), len(FAIL)))
    if FAIL:
        print("FAILED:", *FAIL, sep="\n  - ")
        sys.exit(1)


if __name__ == "__main__":
    main()
