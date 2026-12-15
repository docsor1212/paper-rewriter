# -*- coding: utf-8 -*-
"""test_v54800 — v5.48.0 多样性特征版（structural_uniformity 计分信号/TTR 段间波动/2026 词族补充）。

2026-12 检测研究「多样性信号」方向（arXiv 2509.18880 / 2601.03812）的本地接入：
- 均匀性旗升级为计分层（密度表 uniformity；规模门槛 zh≥400 字/en≥300 词）
- 人稿零触发校准（calib_corpus 人稿 cv≥0.36、带≤0.611；AI 稿带≥0.667）
- TTR 段间波动=信息层（不改评分）
- 词族：公文腔 2026 补充/zh 高频软词/en showcase 补充/排比从…到…式
"""
import os, sys, subprocess
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..")
SCRIPTS = os.path.join(ROOT, "scripts")
sys.path.insert(0, SCRIPTS)
import hxt_core
from density import DENSITY_THRESHOLDS
PASS, FAIL = [], []
def check(name, cond, detail=""):
    (PASS if cond else FAIL).append(name)
    print(("PASS  " if cond else "FAIL  ") + name + (("  " + detail) if detail and not cond else ""))
def run(args):
    env = dict(os.environ, PYTHONIOENCODING="utf-8")
    return subprocess.run([sys.executable] + args, capture_output=True,
                          text=True, encoding="utf-8", cwd=ROOT, env=env, timeout=300)

# 均匀 AI 文：句长接近（每个句子同长），总量过规模门槛
_UNIFORM_EN = (" ".join(
    "The study examines the various factors that influence the overall outcome "
    "of the process in a manner that is both systematic and quite thorough today."
) + " ") * 12
# 人写风格：句长长短悬殊
_VARIED_EN = (
    "It worked. The team, after months of delay and a budget fight that nearly "
    "killed the project over the winter, shipped the thing anyway. Nobody slept. "
    "Results came in fast: 42 cases resolved in the first week, 17 the next, then "
    "a trickle. What surprised us most was not the volume but the texture of the "
    "complaints, which shifted from procedural gripes to genuine confusion about "
    "scope. We rewrote the manual. Twice. The second version stuck, mostly because "
    "the front desk staff had stopped reading the first one by page three and told "
    "us so in blunt terms during the March review meeting."
) * 3

def test_uniformity_scored():
    check("t.密度表在位", "uniformity" in DENSITY_THRESHOLDS)
    hxt_core.clear_pattern_cache()
    r = hxt_core.scan(_UNIFORM_EN, source_ext=".txt")
    check("t.AI均匀文本触发", "structural_uniformity" in r["categories"],
          str(sorted(r["categories"].keys())))
    c = r["categories"].get("structural_uniformity", {})
    check("t.权重0.5", c.get("weight") == 0.5, str(c.get("weight")))
    check("t.依据在位", bool(c.get("rationale")), str(c)[:200])
    r2 = hxt_core.scan(_VARIED_EN, source_ext=".txt")
    check("t.参差文本不触发", "structural_uniformity" not in r2["categories"],
          str(r2["stats"].get("burstiness_cv")) + "/" + str(r2["stats"].get("band_conc")))
    check("t.参差文本uniform_signal=0", r2["stats"].get("uniform_signal") == 0.0,
          str(r2["stats"].get("uniform_signal")))

def test_uniformity_scale_gate():
    hxt_core.clear_pattern_cache()
    short = (" ".join(["The study examines the outcome today."] * 20))
    r = hxt_core.scan(short, source_ext=".txt")
    # 20 句均匀但词数 <300：规模门槛拦住（短文本不计分）
    check("g.短文不触发", "structural_uniformity" not in r["categories"],
          "words=%s" % r["stats"].get("words_en"))
    stats = r["stats"]
    check("g.uniform_signal仍在统计", stats.get("uniform_signal") in (0.0, 1.0),
          str(stats.get("uniform_signal")))

def test_ttr_range_info_layer():
    hxt_core.clear_pattern_cache()
    zh_uniform = "\n\n".join(
        ("本研究采用系统性的方法对相关数据进行全面分析，并在此基础上得出相应结论。"
         "研究结果为该领域的发展提供了一定的参考价值与理论支撑。"
         "后续工作将围绕这一方向持续深入地展开探索与验证工作。")
        for _ in range(5))
    text = zh_uniform + "\n\n" + zh_uniform
    r = hxt_core.scan(text, source_ext=".txt")
    st = r["stats"]
    if st.get("ttr_range") is not None:
        check("i.ttr_range字段", isinstance(st["ttr_range"], float) and 0 <= st["ttr_range"] <= 1,
              str(st["ttr_range"]))
    # TTR 波动必须只进 notes/统计，不产生新 category
    check("i.TTR不改评分", not any("ttr" in k for k in r["categories"]),
          str(sorted(r["categories"].keys())))

def test_2026_vocab():
    hxt_core.clear_pattern_cache()
    r = hxt_core.scan("本项目多措并举、提质增效，各项工作走深走实、见行见效，"
                      "示范引领与协同发力并重，以真抓实干推进数智化转型。" * 6,
                      source_ext=".txt")
    zhj = r["categories"].get("zh_jargon", {})
    n = zhj.get("count", 0)
    check("v.公文腔新词命中", n >= 6, "count=%d" % n)
    r2 = hxt_core.scan("The findings resonate across the rapidly evolving landscape. " * 20,
                       source_ext=".txt")
    env = r2["categories"].get("en_vocab", {})
    check("v.en新词命中", env.get("count", 0) >= 2, "count=%d" % env.get("count"))
    # 排比从…到…式
    r3 = hxt_core.scan("从顶层设计到基层落实，从制度建设到文化培育，都需要长期投入。"
                       "从规划到施工，从验收到运维，各环节均有专人负责把关。"
                       "从需求到开发，从测试到上线，流程已经全部打通并稳定运行。" * 4,
                       source_ext=".txt")
    js = r3["categories"].get("zh_jargon_struct", {})
    check("v.从到排比命中", js.get("count", 0) >= 3, "count=%d" % js.get("count"))

def test_human_corpus_zero_trigger():
    # 随包校准语料人稿：uniformity 不触发（校准不失效）
    gdir = os.path.join(ROOT, "references", "calib_corpus")
    hxt_core.clear_pattern_cache()
    for fn in sorted(os.listdir(gdir)):
        if not (fn.startswith("human") and fn.endswith(".txt")):
            continue
        text = open(os.path.join(gdir, fn), encoding="utf-8").read()
        r = hxt_core.scan(text, source_ext=".txt")
        check("c.%s 零触发" % fn, "structural_uniformity" not in r["categories"],
              "cv=%s band=%s" % (r["stats"].get("burstiness_cv"), r["stats"].get("band_conc")))

def test_calibrate_still_ok():
    r = run([SCRIPTS + "/calibrate.py", "--sweep"])
    check("q.calibrate OK", r.returncode == 0 and "CALIBRATION_OK" in r.stdout,
          r.stdout[-200:] if r.returncode else "")
    check("q.uniformity入表", "uniformity" in r.stdout)

def test_goldset_green():
    r = run([SCRIPTS + "/goldset_check.py"])
    check("b.goldset OK", r.returncode == 0 and "GOLDSET_OK" in r.stdout,
          (r.stdout + r.stderr)[-200:])

if __name__ == "__main__":
    test_uniformity_scored()
    test_uniformity_scale_gate()
    test_ttr_range_info_layer()
    test_2026_vocab()
    test_human_corpus_zero_trigger()
    test_calibrate_still_ok()
    test_goldset_green()
    print("\n== test_v54800: PASS=%d FAIL=%d" % (len(PASS), len(FAIL)))
    sys.exit(1 if FAIL else 0)
