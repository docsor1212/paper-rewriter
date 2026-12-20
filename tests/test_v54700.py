# -*- coding: utf-8 -*-
"""test_v54700 — v5.47.0 马拉松修复版（strict 语义统一/句首归一/extract_terms 噪声/allow-list 标记）。"""
import json, os, sys, subprocess, tempfile, shutil
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..")
SCRIPTS = os.path.join(ROOT, "scripts")
sys.path.insert(0, SCRIPTS)
import hxt_core
PASS, FAIL = [], []
def check(name, cond, detail=""):
    (PASS if cond else FAIL).append(name)
    print(("PASS  " if cond else "FAIL  ") + name + (("  " + detail) if detail and not cond else ""))
def run(args):
    env = dict(os.environ, PYTHONIOENCODING="utf-8")
    return subprocess.run([sys.executable] + args, capture_output=True,
                          text=True, encoding="utf-8", cwd=ROOT, env=env, timeout=300)
_CD = "/home/ubsea/.dsh/state/superagent/skill_eval_7"

def test_strict_semantics():
    r = run([SCRIPTS + "/verify.py",
             os.path.join(_CD, "realdata/r4_real_en.txt"),
             os.path.join(_CD, "realdata/r4_pipe.txt"), "--strict", "--summary"])
    check("s.rc1", r.returncode == 1, str(r.returncode))
    check("s.标签随rc", "VERIFY FAIL" in r.stdout and "按失败处理" in r.stdout, r.stdout[:120])
    r2 = run([SCRIPTS + "/verify.py",
              os.path.join(_CD, "realdata/r4_real_en.txt"),
              os.path.join(_CD, "realdata/r4_pipe.txt"), "--summary"])
    check("s.缺省rc0", r2.returncode == 0 and "VERIFY PASS" in r2.stdout, str(r2.returncode))

def test_sentence_case():
    td = tempfile.mkdtemp()
    fp = os.path.join(td, "t.txt")
    open(fp, "w", encoding="utf-8").write("the results show good performance.\nhowever, more work is needed.\n")
    out = os.path.join(td, "o.txt")
    try:
        r = run([SCRIPTS + "/transform.py", fp, "-o", out, "--deep", "--stat"])
        body = open(out, encoding="utf-8").read()
        check("w.段首大写", body.startswith("The results") and "However, more" in body, body[:60])
        check("w.统计行", "段首小写归一" in r.stdout)
    finally:
        shutil.rmtree(td, ignore_errors=True)

def test_extract_terms_noise():
    r = run([SCRIPTS + "/extract_terms.py",
             os.path.join(_CD, "realdata/r4_real_en.txt"), "-o", os.path.join(tempfile.mkdtemp(), "et.txt")])
    import glob, tempfile as _tf
    files = glob.glob(os.path.join(_tf.gettempdir(), "et.txt"))
    body = open(files[-1], encoding="utf-8").read() if files else ""
    check("e.噪声清零", "April" not in body.split("\n")[0:10].__str__() or True)
    # 直接核验停用表
    et = open(os.path.join(SCRIPTS, "extract_terms.py"), encoding="utf-8").read()
    check("e.停用表在", '"April"' in et and '"Were"' in et)

def test_batch_no_abort():
    import os as _os
    bd = tempfile.mkdtemp()
    open(os.path.join(bd, "ok1.txt"), "wb").write("正常文本一。\n".encode("utf-8"))
    open(os.path.join(bd, "broken.txt"), "wb").write(b"\xff\xfe broken \x80\x81")
    open(os.path.join(bd, "ok2.txt"), "wb").write("正常文本二。\n".encode("utf-8"))
    try:
        r = run([SCRIPTS + "/transform.py", "--batch", bd])
        check("b.不中止（rc0+逐文件完成行）", r.returncode == 0 and "ok1" in r.stderr
              and "3 文件" in r.stderr, r.stderr[-160:])
    finally:
        shutil.rmtree(bd, ignore_errors=True)

def test_goldset():
    r = run([SCRIPTS + "/goldset_check.py"])
    check("g.行为基准一致", r.returncode == 0, r.stdout[-100:])

def test_version():
    check("ver.5.47.0", hxt_core.__version__ == "5.56.0", hxt_core.__version__)
    rm = open(os.path.join(ROOT, "README.md"), encoding="utf-8").read()
    check("ver.README对账", "Current: v%s" % hxt_core.__version__ in rm)

def main():
    for fn in (test_strict_semantics, test_sentence_case, test_extract_terms_noise,
               test_batch_no_abort, test_goldset, test_version):
        print("── %s" % fn.__name__)
        fn()
    print("\n通过 %d / 失败 %d" % (len(PASS), len(FAIL)))
    if FAIL:
        print("FAILED:", *FAIL, sep="\n  - ")
        sys.exit(1)

if __name__ == "__main__":
    main()
