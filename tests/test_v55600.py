# -*- coding: utf-8 -*-
"""test_v55600 — v5.56.0 词表共享 HR3（交换格式版本化/公文腔词族迭代 +8）。"""
import json, os, subprocess, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..")
SCRIPTS = os.path.join(ROOT, "scripts")
sys.path.insert(0, SCRIPTS)
import hxt_core
PASS, FAIL = [], []
def check(name, cond, detail=""):
    (PASS if cond else FAIL).append(name)
    print(("PASS  " if cond else "FAIL  ") + name + (("  " + detail) if detail and not cond else ""))
def _run(args, tmo=120):
    env = dict(os.environ, PYTHONIOENCODING="utf-8")
    return subprocess.run([sys.executable, SCRIPTS + "/learn_guards.py"] + args,
                          capture_output=True, text=True, encoding="utf-8", env=env, timeout=tmo)

def test_officialese_batch8():
    pz = json.load(open(os.path.join(SCRIPTS, "patterns_zh.json"), encoding="utf-8"))
    ws = {e["w"] for e in pz["vocabulary"]}
    for w in ("压茬推进", "挂图作战", "踔厉奋发", "勇毅前行", "久久为功"):
        check("o.%s 在位" % w, w in ws)
    check("o.counts 同步", pz["_meta"]["counts"]["vocabulary"] == len(pz["vocabulary"]))
    hxt_core.clear_pattern_cache()
    r = hxt_core.scan("以踔厉奋发的姿态压茬推进各项任务，久久为功、善作善成。" * 12, source_ext=".txt")
    check("o.scan 命中", r["categories"].get("zh_jargon", {}).get("count", 0) >= 8)
    # 人稿零触发校准不失效
    gdir = os.path.join(ROOT, "references", "calib_corpus")
    ok = True
    for fn in sorted(os.listdir(gdir)):
        if fn.startswith("human") and fn.endswith(".txt"):
            rr = hxt_core.scan(open(os.path.join(gdir, fn), encoding="utf-8").read(),
                               source_ext=".txt")
            if rr["score"] >= 40:
                ok = False
    check("o.人稿校准不失效", ok)

def test_exchange_lineage():
    td = tempfile.mkdtemp()
    # import 供应链闸：坏格式拒绝
    bad = os.path.join(td, "bad.json")
    json.dump({"term_guards": [{"nope": 1}]}, open(bad, "w"))
    r = _run(["import", bad])
    check("x.坏格式拒绝", r.returncode == 2 and "schema" in r.stderr)
    # 好格式：代际回显
    good = os.path.join(td, "good.json")
    json.dump({"_meta": {"lib_version": "5.55.0"}, "term_guards": [
        {"term": "landscape", "allow_before": ["mutational"], "allow_after": [], "lang": "en"}]},
        open(good, "w"))
    r = _run(["import", good])
    check("x.代际回显", r.returncode == 0 and "5.55.0" in r.stdout)
    # export 代际戳
    exp = os.path.join(td, "exp.json")
    r = _run(["export", exp])
    d = json.load(open(exp))
    check("x.export 代际戳", bool(d["_meta"].get("lib_version") and d["_meta"].get("updated_at")))
    # validate 共享回归
    r = _run(["validate", exp])
    check("x.validate 共享", "VALIDATE OK" in r.stdout)

def test_goldset_and_customization():
    r = subprocess.run([sys.executable, SCRIPTS + "/goldset_check.py"], capture_output=True,
                       text=True, cwd=ROOT, timeout=120)
    check("g.goldset 绿", r.returncode == 0 and "GOLDSET_OK" in r.stdout)
    cu = open(os.path.join(ROOT, "references", "customization.md"), encoding="utf-8").read()
    check("d.schema 文档更新", "交换格式代际戳" in cu and "供应链闸" in cu)

if __name__ == "__main__":
    test_officialese_batch8()
    test_exchange_lineage()
    test_goldset_and_customization()
    print("\n== test_v55600: PASS=%d FAIL=%d" % (len(PASS), len(FAIL)))
    sys.exit(1 if FAIL else 0)
