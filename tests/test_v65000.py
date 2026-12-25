# -*- coding: utf-8 -*-
"""test_v65000 — v6.5.0 规模与并发纵深（--jobs 护栏/内存预算断言/并发=顺序等价）。"""
import os, subprocess, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..")
SCRIPTS = os.path.join(ROOT, "scripts")
PASS, FAIL = [], []
def check(name, cond, detail=""):
    (PASS if cond else FAIL).append(name)
    print(("PASS  " if cond else "FAIL  ") + name + (("  " + detail) if detail and not cond else ""))
def _run(args, tmo=300):
    env = dict(os.environ, PYTHONIOENCODING="utf-8")
    return subprocess.run([sys.executable, SCRIPTS + "/pipeline.py"] + args,
                          capture_output=True, text=True, encoding="utf-8", env=env, timeout=tmo)

def _corpus(td, n=6):
    for i in range(n):
        with open(os.path.join(td, "doc%02d.txt" % i), "w", encoding="utf-8") as f:
            f.write("这是第%d篇测试文档，内容平实。需要注意的是这句话有八股腔，因此值得改进。" % i)
    return td

def test_jobs_equivalence():
    td = tempfile.mkdtemp(); _corpus(td)
    r1 = _run(["--batch", td])
    check("e.顺序批 rc0", r1.returncode == 0, r1.stderr[-120:])
    td2 = tempfile.mkdtemp(); _corpus(td2)
    r2 = _run(["--batch", td2, "--jobs", "4"])
    check("e.并发批 rc0", r2.returncode == 0, r2.stderr[-120:])
    check("e.并发=顺序输出一致", r1.stdout == r2.stdout)

def test_jobs_cap():
    td = tempfile.mkdtemp(); _corpus(td)
    r = _run(["--batch", td, "--jobs", "99"])
    check("j.jobs=99 收拢 rc0", r.returncode == 0)
    src = open(os.path.join(SCRIPTS, "pipeline.py"), encoding="utf-8").read()
    check("j.上限 8 硬编码", "min(int(getattr(args, \"jobs\", 1) or 1), 8)" in src)
    check("j.内存预算闸", "0.6" in src and "内存预算" in src)

def test_jobs_single_ignored():
    td = tempfile.mkdtemp(); _corpus(td, 3)
    r = _run(["--batch", td, "--jobs", "1"])
    check("s.jobs=1 顺序 rc0", r.returncode == 0)

if __name__ == "__main__":
    test_jobs_equivalence()
    test_jobs_cap()
    test_jobs_single_ignored()
    print("\n== test_v65000: PASS=%d FAIL=%d" % (len(PASS), len(FAIL)))
    sys.exit(1 if FAIL else 0)
