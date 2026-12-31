# -*- coding: utf-8 -*-
"""test_v60000 — v6.0.0 major·薄壳化收官（runtime.py 分家/hxt_core 74 行薄壳）。

架构里程碑：hxt_core 5.59 的 547 行 → 74 行薄壳（版本+patterns 包装+五块再导出）；
运行时件（修订日志/输出分发/建议工作单/线索提示/批量状态机/风格画像/词表审计/
CLI 统一入口）全部移 runtime.py。等价硬闸同 5.50/5.58 口径：is 同一性+AST 无环
+行为冒烟。版本进位=十进制规则（5.59→6.0.0，不发 5.60）。
"""
import ast, os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..")
SCRIPTS = os.path.join(ROOT, "scripts")
sys.path.insert(0, SCRIPTS)
import hxt_core
import runtime
import errors
import scanner
import io_layer
import docx_layer
PASS, FAIL = [], []
def check(name, cond, detail=""):
    (PASS if cond else FAIL).append(name)
    print(("PASS  " if cond else "FAIL  ") + name + (("  " + detail) if detail and not cond else ""))

def test_identity():
    for n in ("build_revision_log", "write_output", "build_suggestions", "build_hints",
              "batch_state_path", "batch_state_fingerprint", "batch_state_load",
              "batch_state_save", "batch_resume_prepare", "batch_state_store",
              "style_profile", "audit_patterns", "cli_entry"):
        check("a.%s 同一性" % n, getattr(hxt_core, n, None) is getattr(runtime, n))
    check("a.STYLE_BANDS", hxt_core.STYLE_BANDS is runtime.STYLE_BANDS)
    check("a._ADVICE", hxt_core._ADVICE is runtime._ADVICE)
    check("a.批量常量", hxt_core.BATCH_STATE_NAME == ".pr_batch_state.json"
          and runtime.BATCH_STATE_NAME == ".pr_batch_state.json")
    check("a.链上对象保持", (hxt_core.CliError is errors.CliError
                             and hxt_core.scan is scanner.scan
                             and hxt_core.write_docx is docx_layer.write_docx))

def test_no_cycle():
    ALLOWED = {"runtime": {"json", "os", "re", "sys", "time", "unicodedata", "datetime",
                           "errors", "docx_layer", "patterns_loader", "scanner", "hxt_core", "fcntl", "collections"},
               "hxt_core": set()}  # hxt_core 自身不再含实现，无法用此口径（跳过集合断言）
    src = open(os.path.join(SCRIPTS, "runtime.py"), encoding="utf-8").read()
    mods = set()
    for node in ast.walk(ast.parse(src)):
        if isinstance(node, ast.Import):
            mods.update(a.name for a in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            mods.add(node.module)
    check("n.runtime 无模块级 hxt_core import",
          all(not (isinstance(n_, ast.ImportFrom) and n_.module == "hxt_core")
              for n_ in ast.walk(ast.parse(src))),
          str(sorted(mods)))
    if "runtime" == "runtime":
        mods = mods - {"hxt_core"}  # _ver() 函数级懒取例外（避免模块级环）
    check("n.runtime 依赖面收敛", mods <= ALLOWED["runtime"], str(sorted(mods)))

def test_shell_shape():
    hx = open(os.path.join(SCRIPTS, "hxt_core.py"), encoding="utf-8").read()
    n = len(hx.split("\n"))
    check("s.薄壳 ≤90 行", n <= 90, "%d 行" % n)
    check("s.无 style_profile 实现", "def style_profile" not in hx)
    check("s.无 batch 实现", "def batch_state_save" not in hx)
    check("s.五块再导出在位", all(k in hx for k in (
        "from scanner import", "from io_layer import", "from docx_layer import",
        "from errors import", "from runtime import", "from density import")))

def test_behavior_smoke():
    r = hxt_core.scan("这个方案为业务赋能，打法清晰。")
    s = hxt_core.style_profile("综上所述，本研究多措并举提质增效。" * 8)
    check("b.style_profile", s["global"]["jargon_1k"]["value"] >= 0)
    md = hxt_core.build_suggestions("这个方案为业务赋能。", r,
                                    "references/style_guide_zh.md")
    check("b.建议工作单", "修订建议" in md and "v" + hxt_core.__version__ in md)
    rl = hxt_core.build_revision_log({"被字句": 2}, [], source="t")
    check("b.修订记录", isinstance(rl, tuple) and "v" + hxt_core.__version__ in rl[0])
    st = os.path.join(os.sep, "tmp")
    bp = hxt_core.batch_state_path(st)
    check("b.batch 路径", bp.endswith(".pr_batch_state.json"))
    hints = hxt_core.build_hints("综上，该方法具有重要意义。", r)
    check("b.hints", isinstance(hints, (list, dict)) or hints is None)

def test_version_scheme():
    # 十进制规则：6.0.0 为 major 进位（5.59 后不发 5.60）
    check("v.major 进位", tuple(int(x) for x in hxt_core.__version__.split(".")) >= (7, 0, 0))  # v7.0 后 major≥7

if __name__ == "__main__":
    test_identity()
    test_no_cycle()
    test_shell_shape()
    test_behavior_smoke()
    test_version_scheme()
    print("\n== test_v60000: PASS=%d FAIL=%d" % (len(PASS), len(FAIL)))
    sys.exit(1 if FAIL else 0)
