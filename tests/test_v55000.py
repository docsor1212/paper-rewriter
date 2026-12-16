# -*- coding: utf-8 -*-
"""test_v55000 — v5.50.0 重构三期·拆分一期（scan 主链 hxt_core→scanner.py）。

等价硬闸：
1. api 契约零变化：hxt_core 保留全部再导出（对象同一性 is 断言）
2. scanner 无 hxt_core 反向依赖（无环：AST 检查 import 面）
3. 行为等价：goldset/golden/电池由闸链保证；本测试覆盖契约与结构
4. 断言迁移纪律：发布件 hxt_core 侧「节奏均一信号/zh_aifreq」随拆分迁 scanner
"""
import ast, os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..")
SCRIPTS = os.path.join(ROOT, "scripts")
sys.path.insert(0, SCRIPTS)
import hxt_core
import scanner
from density import DENSITY_THRESHOLDS
PASS, FAIL = [], []
def check(name, cond, detail=""):
    (PASS if cond else FAIL).append(name)
    print(("PASS  " if cond else "FAIL  ") + name + (("  " + detail) if detail and not cond else ""))

def test_api_contract():
    # 再导出对象同一性（薄包装=同一对象，非副本）
    pairs = [("scan", hxt_core.scan), ("scan_md", hxt_core.scan_md),
             ("scan_sections", hxt_core.scan_sections), ("scan_chunked", hxt_core.scan_chunked),
             ("_structural_stats", hxt_core._structural_stats),
             ("split_sentences", hxt_core.split_sentences),
             ("detect_language", hxt_core.detect_language),
             ("guard_hit", hxt_core.guard_hit),
             ("detect_sections", hxt_core.detect_sections),
             ("chunk_text", hxt_core.chunk_text),
             ("strip_markdown", hxt_core.strip_markdown),
             ("verdict_exit_code", hxt_core.verdict_exit_code),
             ("_score", hxt_core._score)]
    for name, obj in pairs:
        check("a.%s 同一性" % name, getattr(scanner, name, None) is obj)
    check("a.AUTO_FIXABLE", hxt_core.AUTO_FIXABLE is scanner.AUTO_FIXABLE)
    check("a.SCAN_TIME_BUDGET", hxt_core.SCAN_TIME_BUDGET is scanner.SCAN_TIME_BUDGET)
    check("a.LEVEL 阈值", (hxt_core.LEVEL_MID_THRESHOLD is scanner.LEVEL_MID_THRESHOLD
                           and hxt_core.LEVEL_HIGH_THRESHOLD is scanner.LEVEL_HIGH_THRESHOLD))
    check("a.DENSITY 同源", (hxt_core.DENSITY_THRESHOLDS is DENSITY_THRESHOLDS
                             and scanner.DENSITY_THRESHOLDS is DENSITY_THRESHOLDS))

def test_no_cycle():
    src = open(os.path.join(SCRIPTS, "scanner.py"), encoding="utf-8").read()
    tree = ast.parse(src)
    mods = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            mods.update(a.name for a in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            mods.add(node.module)
    check("n.无 hxt_core 反向依赖", "hxt_core" not in mods, str(sorted(mods)))
    check("n.依赖面收敛", mods <= {"re", "time", "bisect", "density", "patterns_loader", "_sections_block"},
          str(sorted(mods)))

def test_behavior_smoke():
    hxt_core.clear_pattern_cache()
    zh = "综上所述，本研究多措并举提质增效，值得注意的是该方向具有重要意义。" * 12
    r1 = hxt_core.scan(zh)
    r2 = scanner.scan(zh)
    check("b.双入口同分", r1["score"] == r2["score"] and r1["level"] == r2["level"],
          "%s/%s" % (r1["score"], r2["score"]))
    check("b.逐句归因可复现", (hxt_core.scan(zh)["categories"].get("zh_aifreq", {}).get("count")
                               == r1["categories"].get("zh_aifreq", {}).get("count")))
    check("b.en 路径", hxt_core.scan("This study delves into a myriad of aspects. " * 15)["score"] >= 0)
    check("b.verdict 契约", (hxt_core.verdict_exit_code(27) == 0
                             and hxt_core.verdict_exit_code(28) == 3
                             and hxt_core.verdict_exit_code(90, verify_ok=False) == 1))
    _chunks = hxt_core.chunk_text("字" * 2000, max_chars=800)
    check("b.分块契约", _chunks and all(len(x) <= 800 for x in _chunks) and len(_chunks) >= 2)

def test_marker_migration():
    # 拆分后标记归属：scan 链标记在 scanner，I/O 标记留 hxt_core
    sc = open(os.path.join(SCRIPTS, "scanner.py"), encoding="utf-8").read()
    hx = open(os.path.join(SCRIPTS, "hxt_core.py"), encoding="utf-8").read()
    check("m.节奏均一在 scanner", "节奏均一信号" in sc)
    check("m.zh_aifreq 在 scanner", '"zh_aifreq"' in sc)
    check("m.transcode 留守", "_transcode_sane" in hx)
    check("m.degraded_chunks 在 scanner", "degraded_chunks" in sc)
    check("m.DENSITY 真源引用在 hxt_core", "DENSITY_THRESHOLDS" in hx)

if __name__ == "__main__":
    test_api_contract()
    test_no_cycle()
    test_behavior_smoke()
    test_marker_migration()
    print("\n== test_v55000: PASS=%d FAIL=%d" % (len(PASS), len(FAIL)))
    sys.exit(1 if FAIL else 0)
