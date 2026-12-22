# -*- coding: utf-8 -*-
"""test_v53000 — v5.30.0 词表加载层拆分（重构一期，行为等价）。

覆盖：缓存共享/clear 委托/薄包装兼容/guard 合并/lexicon 追加/金标 scan/文档接线。
"""
import json, os, sys, tempfile, subprocess
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..")
SCRIPTS = os.path.join(ROOT, "scripts")
sys.path.insert(0, SCRIPTS)
sys.dont_write_bytecode = True
import hxt_core, patterns_loader
PASS, FAIL = [], []
def check(name, cond, detail=""):
    (PASS if cond else FAIL).append(name)
    print(("PASS  " if cond else "FAIL  ") + name + (("  " + detail) if detail and not cond else ""))

def test_equivalence():
    d1 = hxt_core.load_patterns("zh")
    # v5.59.0 键升级为 (lang, extra, 词表 mtime+size, 守卫 mtime+size)——按 lang 位定位
    _zk = next(k for k in patterns_loader._PATTERN_CACHE
               if isinstance(k, tuple) and k[0] == "zh")
    check("e.缓存共享", d1 is patterns_loader._PATTERN_CACHE[_zk])
    hxt_core.clear_pattern_cache()
    check("e.clear委托", len(patterns_loader._PATTERN_CACHE) == 0)
    check("e.薄包装en", len(hxt_core.load_patterns("en")["vocabulary"]) > 50)
    check("e.guards兼容", isinstance(hxt_core._load_user_guards(), list))
    r = hxt_core.scan("众所周知，该方法具有重要意义。本研究分析 120 例患者。")
    check("e.scan出分", isinstance(r.get("score"), int))

def test_lexicon():
    td = tempfile.mkdtemp()
    lex = os.path.join(td, "lex.json")
    json.dump({"vocabulary": [{"w": "超量子奇点", "alt": "机制"}]}, open(lex, "w", encoding="utf-8"), ensure_ascii=False)
    r = hxt_core.scan("本方案实现了超量子奇点效应。")
    r2 = hxt_core.scan("本方案实现了超量子奇点效应。", lexicon=lex)
    check("l.外挂生效", r2["score"] > r["score"], "%s vs %s" % (r["score"], r2["score"]))
    try:
        hxt_core.scan("x", lexicon=os.path.join(td, "none.json"))
        check("l.坏外挂响亮", False)
    except ValueError:
        check("l.坏外挂响亮", True)

def test_wiring():
    fs = open(os.path.join(ROOT, "references/feature_status.md"), encoding="utf-8").read()
    check("w.fs双语", fs.count("| v5.30 |") >= 1 and fs.count("| Stable | v5.30 |") >= 1)
    api = open(os.path.join(ROOT, "references/api.md"), encoding="utf-8").read()
    check("w.api注", "patterns_loader" in api)
    mk = open(os.path.join(HERE, "test_feature_markers.py"), encoding="utf-8").read()
    check("w.markers指loader", '"scripts/patterns_loader.py"' in mk)

def test_version():
    check("ver.5.30.0", hxt_core.__version__ == "5.59.0", hxt_core.__version__)
    rm = open(os.path.join(ROOT, "README.md"), encoding="utf-8").read()
    check("ver.README对账", "Current: v%s" % hxt_core.__version__ in rm)

def main():
    for fn in (test_equivalence, test_lexicon, test_wiring, test_version):
        print("── %s" % fn.__name__)
        fn()
    print("\n通过 %d / 失败 %d" % (len(PASS), len(FAIL)))
    if FAIL:
        print("FAILED:", *FAIL, sep="\n  - ")
        sys.exit(1)

if __name__ == "__main__":
    main()
