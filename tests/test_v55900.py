# -*- coding: utf-8 -*-
"""test_v55900 — v5.59.0 词表缓存升级（重复初始化清偿/mtime 自动失效/热更新免 clear）。

12-16 HXT 评测 accuracy 扣分点直击：「patterns_loader.py 缓存变量重复初始化」——
_PATTERN_CACHE 双行赋值清偿为单行（源级 grep 闸）。缓存键升级：
(lang, extra, 词表 mtime+size, 守卫 mtime+size)——文件变更自动失效重建，
learn_guards 热更新与外挂词表编辑免手动 clear；clear_pattern_cache 语义保留。
"""
import json, os, sys, time
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..")
SCRIPTS = os.path.join(ROOT, "scripts")
sys.path.insert(0, SCRIPTS)
import patterns_loader as pl
import hxt_core
PASS, FAIL = [], []
def check(name, cond, detail=""):
    (PASS if cond else FAIL).append(name)
    print(("PASS  " if cond else "FAIL  ") + name + (("  " + detail) if detail and not cond else ""))

def test_dup_cleared():
    src = open(os.path.join(SCRIPTS, "patterns_loader.py"), encoding="utf-8").read()
    check("d.重复初始化清偿", src.count("_PATTERN_CACHE = {}") == 1,
          "count=%d" % src.count("_PATTERN_CACHE = {}"))
    check("d.失效键函数在位", "_fkey" in src and "st_mtime_ns" in src)

def test_cache_semantics():
    hxt_core.clear_pattern_cache()
    a = hxt_core.load_patterns("zh")
    b = hxt_core.load_patterns("zh")
    check("c.同键命中", a is b)
    time.sleep(0.02)
    os.utime(os.path.join(SCRIPTS, "patterns_zh.json"), None)
    c = hxt_core.load_patterns("zh")
    check("c.词表 mtime 自失效", c is not a)
    time.sleep(0.02)
    os.utime(os.path.join(SCRIPTS, "user_guards.json"), None)
    d = hxt_core.load_patterns("zh")
    check("c.守卫 mtime 自失效", d is not c)
    # 内容不变性（utime 只动戳不动内容）
    check("c.内容不变", len(d.get("vocabulary", [])) == len(a.get("vocabulary", [])))
    check("c.en 路径", hxt_core.load_patterns("en") is hxt_core.load_patterns("en"))
    # 强制清语义保留
    e = hxt_core.load_patterns("zh")
    hxt_core.clear_pattern_cache()
    f = hxt_core.load_patterns("zh")
    check("c.clear 语义保留", f is not e)

def test_guards_merge_unchanged():
    # 守卫合并行为不变（升级只动缓存键，不动合并逻辑）
    hxt_core.clear_pattern_cache()
    pats = hxt_core.load_patterns("zh")
    gs = pats.get("term_guards", [])
    check("g.守卫列表结构", isinstance(gs, list) and all("term" in x for x in gs[:3]))
    # learn_guards 全链（validate/export/import/diff）不受影响
    import subprocess
    env = dict(os.environ, PYTHONIOENCODING="utf-8")
    r = subprocess.run([sys.executable, SCRIPTS + "/learn_guards.py", "list"],
                       capture_output=True, text=True, env=env, timeout=60)
    check("g.learn_guards 链", r.returncode == 0)

def test_stats_gate():
    import subprocess
    env = dict(os.environ, PYTHONIOENCODING="utf-8")
    r = subprocess.run([sys.executable, SCRIPTS + "/calibrate.py", "--stats"],
                       capture_output=True, text=True, env=env, timeout=120)
    check("s.calibrate --stats 对账", "LEX_STATS_OK" in r.stdout, r.stdout[-120:])

if __name__ == "__main__":
    test_dup_cleared()
    test_cache_semantics()
    test_guards_merge_unchanged()
    test_stats_gate()
    print("\n== test_v55900: PASS=%d FAIL=%d" % (len(PASS), len(FAIL)))
    sys.exit(1 if FAIL else 0)
