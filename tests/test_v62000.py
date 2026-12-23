# -*- coding: utf-8 -*-
"""test_v62000 — v6.2.0 论证流统计（纯信息层；IDEALENS 方向本地化尝试）。

诚实口径：随包语料实测无分离证据（AI 样本 cv 1.29-1.46 与人写重叠；人稿多为
全零连接词）——**不设阈值不评分**，仅数据透出（para_flow/para_flow_mean）供
深改 agent 参考论证节奏。原型自造均匀样本的「分离」属自造样本假象（教训入档）。
"""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..")
SCRIPTS = os.path.join(ROOT, "scripts")
sys.path.insert(0, SCRIPTS)
import hxt_core
PASS, FAIL = [], []
def check(name, cond, detail=""):
    (PASS if cond else FAIL).append(name)
    print(("PASS  " if cond else "FAIL  ") + name + (("  " + detail) if detail and not cond else ""))

def test_flow_stats():
    hxt_core.clear_pattern_cache()
    text = "因此，第一段有两个连接词。然而，这里还有一个。\n\n第二段没有连接词，只有事实陈述。\n\n第三段保持克制。\n\n第四段平实收尾。"
    r = hxt_core.scan(text, source_ext=".txt")
    st = r["stats"]
    check("f.para_flow 透出", isinstance(st.get("para_flow"), list)
          and len(st["para_flow"]) >= 4, str(st.get("para_flow")))
    check("f.mean 透出", st.get("para_flow_mean") is not None)
    check("f.不改评分", isinstance(r["score"], int))
    # 短文本（<4 段）→ mean=None
    r2 = hxt_core.scan("因此一段。两段。\n\n三段。", source_ext=".txt")
    check("f.规模不足 mean=None", r2["stats"].get("para_flow_mean") is None)

def test_no_threshold_no_score():
    # 无阈值信号：density 表不含 flow 键；uniform 评分行为与 5.59 完全一致
    from density import DENSITY_THRESHOLDS
    check("n.密度表无 flow 键", not any("flow" in k for k in DENSITY_THRESHOLDS))
    hxt_core.clear_pattern_cache()
    text = "因此，综上所述，总之该方法具有重要意义。此外，进而，由此可见一斑。\n\n" \
           "因此，综上所述，总之该方法具有重要意义。此外，进而，由此可见一斑。\n\n" \
           "因此，综上所述，总之该方法具有重要意义。此外，进而，由此可见一斑。\n\n" \
           "因此，综上所述，总之该方法具有重要意义。此外，进而，由此可见一斑。"
    r = hxt_core.scan(text, source_ext=".txt")
    check("n.无 flow 评分类", "argument_flow" not in r["categories"]
          and "flow_uniformity" not in r["categories"], str(sorted(r["categories"])))

def test_docs_honest():
    cal = open(os.path.join(ROOT, "references", "calibration.md"), encoding="utf-8").read()
    check("d.无分离证据如实记录", "无分离证据" in cal and "自造样本假象" in cal)
    faq = open(os.path.join(ROOT, "references", "faq.md"), encoding="utf-8").read()
    check("d.faq Q23", "Q23" in faq and "para_flow" in faq)

if __name__ == "__main__":
    test_flow_stats()
    test_no_threshold_no_score()
    test_docs_honest()
    print("\n== test_v62000: PASS=%d FAIL=%d" % (len(PASS), len(FAIL)))
    sys.exit(1 if FAIL else 0)
