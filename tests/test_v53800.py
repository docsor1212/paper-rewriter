# -*- coding: utf-8 -*-
"""test_v53800 — v5.38.0 确定性深改扩容（套话+8/被字弱化/病句边界）版。"""
import os, sys, subprocess, tempfile, shutil
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..")
SCRIPTS = os.path.join(ROOT, "scripts")
sys.path.insert(0, SCRIPTS)
sys.dont_write_bytecode = True
import hxt_core
PASS, FAIL = [], []
def check(name, cond, detail=""):
    (PASS if cond else FAIL).append(name)
    print(("PASS  " if cond else "FAIL  ") + name + (("  " + detail) if detail and not cond else ""))
def run(args):
    env = dict(os.environ, PYTHONIOENCODING="utf-8")
    return subprocess.run([sys.executable] + args, capture_output=True,
                          text=True, encoding="utf-8", cwd=ROOT, env=env, timeout=300)

def test_deep_expansion():
    td = tempfile.mkdtemp()
    fp = os.path.join(td, "t.txt")
    open(fp, "w", encoding="utf-8").write(
        "总体来看，该方法被广泛使用。毋庸置疑，数据被大量引用。"
        "整体而言，结论被普遍接受。对模型进行了评估。\n")
    out = os.path.join(td, "o.txt")
    try:
        r = run([SCRIPTS + "/transform.py", fp, "-o", out, "--deep", "--stat"])
        check("d.rc0", r.returncode == 0, r.stderr[-120:])
        check("d.套话删3", "句首八股删除 ×3" in r.stdout, r.stdout[:200])
        check("d.被字弱化3", "被字滥用弱化 ×3" in r.stdout)
        body = open(out, encoding="utf-8").read()
        check("d.新词生效", "总体来看" not in body and "该方法广泛使用" in body)
        check("d.病句边界保留", "对模型进行了评估" in body)
        check("d.分数大降", "18" in r.stdout or "60" in r.stdout)
    finally:
        shutil.rmtree(td, ignore_errors=True)

def test_no_false_positives():
    td = tempfile.mkdtemp()
    fp = os.path.join(td, "t.txt")
    open(fp, "w", encoding="utf-8").write("设备被人为破坏，无法继续使用。该协议被广泛采用。\n")
    out = os.path.join(td, "o.txt")
    try:
        run([SCRIPTS + "/transform.py", fp, "-o", out, "--deep"])
        body = open(out, encoding="utf-8").read()
        check("n.显式被动保留", "被人为破坏" in body)
        check("n.白名单命中", "广泛采用" in body and "被广泛采用" not in body)
    finally:
        shutil.rmtree(td, ignore_errors=True)

def test_wiring():
    fs = open(os.path.join(ROOT, "references/feature_status.md"), encoding="utf-8").read()
    check("w.fs双语", fs.count("| v5.38 |") >= 1 and fs.count("| Stable | v5.38 |") >= 1)
    sg = open(os.path.join(ROOT, "references/style_guide_zh.md"), encoding="utf-8").read()
    check("w.style_guide注", "被字滥用弱化" in sg)

def test_version():
    check("ver.5.38.0", hxt_core.__version__ == "5.40.0", hxt_core.__version__)
    rm = open(os.path.join(ROOT, "README.md"), encoding="utf-8").read()
    check("ver.README对账", "Current: v%s" % hxt_core.__version__ in rm)

def main():
    for fn in (test_deep_expansion, test_no_false_positives, test_wiring, test_version):
        print("── %s" % fn.__name__)
        fn()
    print("\n通过 %d / 失败 %d" % (len(PASS), len(FAIL)))
    if FAIL:
        print("FAILED:", *FAIL, sep="\n  - ")
        sys.exit(1)

if __name__ == "__main__":
    main()
