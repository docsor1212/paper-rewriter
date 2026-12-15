# -*- coding: utf-8 -*-
"""test_v52700 — v5.27.0 统计 CSV 与报告解读充实版。

覆盖：
  1. transform --stat --csv（metric,value 形态+逐操作行+提示）
  2. faq Q17/Q18 在位（逐句口径+改动统计解读）
  3. pitfalls 口径混淆行+errors 互斥行+去数字化（无「27 条」引用残留）
  4. 文档接线（五类行/examples/feature_status 双语）+ 版本锚
"""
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


def test_stat_csv():
    fd, fp = tempfile.mkstemp(suffix=".txt")
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        f.write("众所周知，该方法具有重要意义。本研究分析 ２０２４ 年的 １２０ 例患者。\n")
    out = fp + ".out"
    csvp = fp + ".csv"
    try:
        r = run_cli([SCRIPTS + "/transform.py", fp, "-o", out, "--stat", "--csv", csvp])
        check("v.rc0", r.returncode == 0, r.stderr[-120:])
        check("v.人读照出", "== 改动统计 ==" in r.stdout)
        check("v.CSV提示", "改动统计 CSV 已写入" in r.stderr)
        raw = open(csvp, "rb").read()
        check("v.BOM", raw[:3] == b"\xef\xbb\xbf")
        lines = raw.decode("utf-8-sig").strip().split("\n")
        check("v.表头", lines[0].rstrip("\r") == "metric,value", repr(lines[0]))
        keys = [l.split(",")[0] for l in lines[1:]]
        for k in ("chars_before", "chars_after", "sentences_before", "sentences_after",
                  "score_before", "score_after", "removed_sentences"):
            check("v.行 %s" % k, k in keys)
        check("v.操作行", any(k.startswith("op:") for k in keys), str(keys))
    finally:
        for x in (fp, out, csvp):
            if os.path.exists(x):
                os.unlink(x)


def test_doc_enrichment():
    faq = open(os.path.join(ROOT, "references/faq.md"), encoding="utf-8").read()
    check("d.Q17", "Q17：逐句归因" in faq and "不是全文分的拆分" in faq)
    check("d.Q18", "Q18：改动统计" in faq and "不替代 verify.py" in faq)
    pit = open(os.path.join(ROOT, "references/pitfalls.md"), encoding="utf-8").read()
    check("d.pitfalls口径行", "句级分数当全文分" in pit)
    errs = open(os.path.join(ROOT, "references/errors.md"), encoding="utf-8").read()
    check("d.errors互斥行", "--sentences-top" in errs and "--stat" in errs)
    # 去数字化：活文档无「27 条」引用
    for name in ("SKILL_ZH.md", "SKILL.md", "references/faq.md"):
        t = open(os.path.join(ROOT, name), encoding="utf-8").read()
        check("d.无27条 %s" % name, "27 条" not in t)


def test_lexicon_passthrough():
    """审计 P1-3 回归：--sentences 与 --sentences-top 必须透传 --lexicon（外挂词命中句级同步）。"""
    import json as _j
    td = tempfile.mkdtemp()
    lex = os.path.join(td, "lex.json")
    _j.dump({"vocabulary": [{"w": "超量子奇点", "alt": "机制", "weight": 3.0}]},
            open(lex, "w", encoding="utf-8"), ensure_ascii=False)
    fp = os.path.join(td, "t.txt")
    open(fp, "w", encoding="utf-8").write("本方案实现了超量子奇点效应。对照组数据保持不变。\n")
    try:
        r = run_cli([SCRIPTS + "/detect.py", fp, "--lexicon", lex, "--sentences"])
        check("lx.detect透传", "超量子奇点" in r.stdout and re.search(r"\|\s+[1-9]\d{0,2} ", r.stdout),
              r.stdout[:200])
        r2 = run_cli([SCRIPTS + "/pipeline.py", fp, "-o", os.path.join(td, "o.txt"),
                      "--lexicon", lex, "--sentences-top", "2"])
        check("lx.pipeline透传", "超量子奇点" in r2.stdout, r2.stdout[:200])
    finally:
        import shutil
        shutil.rmtree(td, ignore_errors=True)


def test_wiring():
    zh = open(os.path.join(ROOT, "SKILL_ZH.md"), encoding="utf-8").read()
    en = open(os.path.join(ROOT, "SKILL.md"), encoding="utf-8").read()
    check("w.ZH批量行", "改动统计 --stat/--csv" in zh)
    check("w.EN批量行（v5.39 缩写形态）", "stats --stat/--csv" in en)
    ex = open(os.path.join(ROOT, "references/examples.md"), encoding="utf-8").read()
    check("w.examples26行", "validate 豁免.txt --allow-list" in ex and "check_stats.py --batch 章节目录 --csv" in ex)
    fs = open(os.path.join(ROOT, "references/feature_status.md"), encoding="utf-8").read()
    check("w.fs双语行", fs.count("| v5.27 |") >= 1 and fs.count("| Stable | v5.27 |") >= 1)


def test_version():
    check("ver.5.27.0", hxt_core.__version__ == "5.47.0", hxt_core.__version__)
    rm = open(os.path.join(ROOT, "README.md"), encoding="utf-8").read()
    check("ver.README对账", "Current: v%s" % hxt_core.__version__ in rm)


def main():
    for fn in (test_stat_csv, test_doc_enrichment, test_wiring, test_version):
        print("── %s" % fn.__name__)
        fn()
    print("\n通过 %d / 失败 %d" % (len(PASS), len(FAIL)))
    if FAIL:
        print("FAILED:", *FAIL, sep="\n  - ")
        sys.exit(1)


if __name__ == "__main__":
    main()
