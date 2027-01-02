# -*- coding: utf-8 -*-
"""test_v75000 — v7.5.0 合规与溯源口径 + 作者过程证据空白清单。"""
import json, os, subprocess, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..")
SCRIPTS = os.path.join(ROOT, "scripts")
env = dict(os.environ, PYTHONIOENCODING="utf-8")
PASS, FAIL = [], []
def check(name, cond, detail=""):
    (PASS if cond else FAIL).append(name)
    print(("PASS  " if cond else "FAIL  ") + name + (("  " + detail) if detail and not cond else ""))

def test_checklist():
    r = subprocess.run([sys.executable, SCRIPTS + "/evidence_checklist.py", "--title", "样稿"],
                       capture_output=True, text=True, encoding="utf-8", env=env, timeout=60)
    check("c.rc0", r.returncode == 0)
    body = r.stdout
    check("c.标题", "# 作者过程证据清单：样稿" in body)
    check("c.五类", all(k in body for k in ("草稿与版本历史", "写作笔记与提纲",
                                            "实验/调研过程", "文献管理痕迹", "协作与修订痕迹")))
    check("c.空白待填", "☐" in body and "不代填" in body)
    td = tempfile.mkdtemp(); fp = os.path.join(td, "out.md")
    r2 = subprocess.run([sys.executable, SCRIPTS + "/evidence_checklist.py", "-o", fp],
                        capture_output=True, text=True, env=env, timeout=60)
    check("c.写盘", r2.returncode == 0 and os.path.exists(fp))

def test_compliance_docs():
    hb = open(os.path.join(ROOT, "references", "honest_boundaries.md"), encoding="utf-8").read()
    co = open(os.path.join(ROOT, "references", "compliance.md"), encoding="utf-8").read()
    check("d.诚实边界更新", "2612.35160" in hb and "evidence_checklist.py" in hb)
    check("d.合规口径更新", "textGrain" in co and "不检测、不移除、不绕过" in co)
    cm = json.load(open(os.path.join(SCRIPTS, "cli_manifest.json"), encoding="utf-8"))
    check("m.manifest 挂载", "evidence_checklist.py" in cm["scripts"])

if __name__ == "__main__":
    test_checklist()
    test_compliance_docs()
    print("\n== test_v75000: PASS=%d FAIL=%d" % (len(PASS), len(FAIL)))
    sys.exit(1 if FAIL else 0)
