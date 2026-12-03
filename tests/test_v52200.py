# -*- coding: utf-8 -*-
"""test_v52200 — v5.22.0 口径实证化 + detect --sentences 逐句归因版。

覆盖：
  1. --sentences 三形态（人类可读/JSON/互斥 exit 2）+ sentence_attrib 撞名根修回归
  2. README tests/ 实证化（裸 pytest 命令不得作为包内主路径）
  3. 件数口径时点化（feature_status 旧口径带「当时」+ 闸⑥ 扩容生效）
  4. 主文档功能状态行拆分（无超长 mega-line + 五类行锚 + 版本锚）
  5. 文档接线（SKILL/INDEX/api/errors/feature_status --sentences 条目）+ 版本锚
"""
import json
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
def run_cli(args, cwd=None):
    env = dict(os.environ, PYTHONIOENCODING="utf-8")
    return subprocess.run([sys.executable] + args, capture_output=True,
                          text=True, encoding="utf-8", cwd=cwd or ROOT, env=env, timeout=300)


AI_T = ("众所周知，深度学习具有十分广阔的应用前景。本研究回顾性分析 2023 年收治的"
        "急性胰腺炎患者 218 例。首先，综上所述，该方法具有重要意义。其次，值得注意的是"
        "样本量仍然有限。此外，不言而喻的是，这一领域取得了显著进展。纳入标准参照"
        "修订版亚特兰大分类。\n")


def _mktmp():
    import tempfile
    fd, fp = tempfile.mkstemp(suffix=".txt")
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        f.write(AI_T)
    return fp


def test_sentences_cli():
    fp = _mktmp()
    try:
        # 人类可读：逐句归因段 + 口径声明
        r = run_cli([SCRIPTS + "/detect.py", fp, "--sentences"])
        check("s.人类可读 rc0", r.returncode == 0, r.stderr[-120:])
        check("s.归因段在", "逐句归因" in r.stdout)
        check("s.口径声明在", "句级分数=单句特征命中" in r.stdout)
        check("s.八股句高分", "众所周知" in r.stdout and "0 " in r.stdout)
        # JSON：契约键 sentences(int) 保留 + sentence_attrib[] 新键
        r2 = run_cli([SCRIPTS + "/detect.py", fp, "--sentences", "-j"])
        check("s.json rc0", r2.returncode == 0, r2.stderr[-120:])
        d = json.loads(r2.stdout)
        check("s.契约键保留", isinstance(d.get("sentences"), int), str(type(d.get("sentences"))))
        sa = d.get("sentence_attrib")
        check("s.attrib数组", isinstance(sa, list) and len(sa) >= 5, str(len(sa or [])))
        check("s.attrib字段", sa and all(set(("i", "score", "level", "top", "hits", "text")) <= set(x) for x in sa))
        check("s.首条命中", sa and sa[0]["score"] >= 20 and "众所周知" in sa[0]["text"])
        # 不带 --sentences 时无新键（契约不变）
        r3 = run_cli([SCRIPTS + "/detect.py", fp, "-j"])
        d3 = json.loads(r3.stdout)
        check("s.缺省无attrib", "sentence_attrib" not in d3)
    finally:
        os.unlink(fp)
    # 互斥（rc=2，管道外直取）
    fp = _mktmp()
    try:
        r4 = run_cli([SCRIPTS + "/detect.py", fp, "--sentences", "--batch", "/tmp"])
        check("s.batch互斥rc2", r4.returncode == 2 and "--batch 互斥" in r4.stderr, str(r4.returncode))
        r5 = run_cli([SCRIPTS + "/detect.py", fp, "--sentences", "--structure"])
        check("s.structure互斥rc2", r5.returncode == 2 and "--structure/--section 互斥" in r5.stderr,
              str(r5.returncode))
        r6 = run_cli([SCRIPTS + "/detect.py", fp, "--sentences", "--section", "abstract"])
        check("s.section互斥rc2", r6.returncode == 2, str(r6.returncode))
    finally:
        os.unlink(fp)


def test_readme_tests():
    rm = open(os.path.join(ROOT, "README.md"), encoding="utf-8").read()
    # 包内主路径=selfcheck；pytest 不再作为 Verification 代码块主命令
    check("r.selfcheck在", "selfcheck.py" in rm)
    m = re.search(r"```bash\n(.*?)```", rm[rm.index("## Verification"):], re.S)
    check("r.代码块无裸pytest", m is not None and "pytest" not in (m.group(1) if m else "pytest"),
          m.group(1)[:80] if m else "")
    check("r.byDesign在", "without `tests/` by" in rm.replace("**", ""))
    check("r.仓库指引在", "docsor1212/paper-rewriter" in rm)


def test_count_timeanchor():
    fs = open(os.path.join(ROOT, "references/feature_status.md"), encoding="utf-8").read()
    # 旧口径行必须带「当时」限定（闸⑥ 扩容口径）
    bad = [l for l in fs.splitlines() if "11 个编号件（00-10）" in l and "当时" not in l]
    check("c.旧口径时点化", not bad, str(len(bad)))
    check("c.现役12件口径在", "00-11 共 12" in fs or "12 件" in fs)
    # 闸脚本本身含扩容检查
    gate = open(os.path.join(HERE, "check_doc_counts.py"), encoding="utf-8").read()
    check("c.闸⑥扩容在", "11 个编号件（00-10）" in gate and "当时" in gate)
    # EN 历史行 then-current 保持
    check("c.EN时点化保持", "then-current" in fs)


def test_megaline_split():
    for name, anchor in (("SKILL_ZH.md", "功能状态（v%s）"), ("SKILL.md", "## Feature status (v%s)")):
        t = open(os.path.join(ROOT, name), encoding="utf-8").read()
        check("m.%s版本锚" % name, anchor % hxt_core.__version__ in t)
        ls = t.split("\n")
        # 功能状态段内不得有 >300 字符的 mega-line（markdown 表格行必须单行，排除）
        start = next(i for i, l in enumerate(ls) if ("功能状态（" in l or "Feature status (" in l))
        seg = ls[start:start + 14]
        mega = [l for l in seg if len(l) > 300 and not l.lstrip().startswith("|")]
        check("m.%s无mega行" % name, not mega, str([len(x) for x in mega]))
    zh = open(os.path.join(ROOT, "SKILL_ZH.md"), encoding="utf-8").read()
    en = open(os.path.join(ROOT, "SKILL.md"), encoding="utf-8").read()
    for w in ("- **诊断**：", "- **深改**：", "- **守卫**：", "- **批量**：", "- **交付**："):
        check("m.ZH五类行 %s" % w[3:6], w in zh)
    for w in ("- **Diagnose**:", "- **Deep-rewrite**:", "- **Guard**:", "- **Batch**:", "- **Deliver**:"):
        check("m.EN五类行 %s" % w[3:12], w in en)
    check("m.ZH守卫去重", zh.count("豁免清单 --allow-list") == 0)
    check("m.ZH逐句在位", ("逐句归因 --sentences" in zh or ("逐句归因" in zh and "--sentences" in zh)))
    check("m.EN逐句在位", ("sentence attribution --sentences" in en or ("Sentence attribution" in en and "--sentences" in en)))
    # 行数墙（拆分后仍须在墙内）
    check("m.ZH行数墙", zh.count("\n") + 1 <= 280, str(zh.count("\n") + 1))
    check("m.EN行数墙", en.count("\n") + 1 <= 340, str(en.count("\n") + 1))


def test_wiring():
    idx = open(os.path.join(ROOT, "references/INDEX.md"), encoding="utf-8").read()
    check("w.INDEX路由", "逐句归因" in idx and "--sentences" in idx)
    api = open(os.path.join(ROOT, "references/api.md"), encoding="utf-8").read()
    check("w.api.attrib键", "sentence_attrib" in api)
    errs = open(os.path.join(ROOT, "references/errors.md"), encoding="utf-8").read()
    check("w.errors互斥行", "--sentences" in errs and "二选一" in errs)
    fs = open(os.path.join(ROOT, "references/feature_status.md"), encoding="utf-8").read()
    check("w.fs双语行", fs.count("| v5.22 |") >= 1 and fs.count("| Stable | v5.22 |") >= 1)
    check("w.fs数据来源行", "来源与复验" in fs or "data-provenance" in fs)
    hb = open(os.path.join(ROOT, "references/honest_boundaries.md"), encoding="utf-8").read()
    check("w.诚实边界来源节", "来源与复验" in hb and "语料" in hb)


def test_version():
    check("ver.5.22.0", hxt_core.__version__ == "5.26.0", hxt_core.__version__)
    rm = open(os.path.join(ROOT, "README.md"), encoding="utf-8").read()
    check("ver.README对账", "Current: v%s" % hxt_core.__version__ in rm)
    # detect --version 与引擎一致
    r = run_cli([SCRIPTS + "/detect.py", "--version"])
    check("ver.CLI一致", hxt_core.__version__ in r.stdout, r.stdout)


def main():
    for fn in (test_sentences_cli, test_readme_tests, test_count_timeanchor,
               test_megaline_split, test_wiring, test_version):
        print("── %s" % fn.__name__)
        fn()
    print("\n通过 %d / 失败 %d" % (len(PASS), len(FAIL)))
    if FAIL:
        print("FAILED:", *FAIL, sep="\n  - ")
        sys.exit(1)


if __name__ == "__main__":
    main()
