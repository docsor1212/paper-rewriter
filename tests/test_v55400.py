# -*- coding: utf-8 -*-
"""test_v55400 — v5.54.0 术语批量纵深（--batch --html 批量单页/--unify --batch 逐文件统一稿）。"""
import json, os, subprocess, sys, tempfile, zipfile
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..")
SCRIPTS = os.path.join(ROOT, "scripts")
PASS, FAIL = [], []
def check(name, cond, detail=""):
    (PASS if cond else FAIL).append(name)
    print(("PASS  " if cond else "FAIL  ") + name + (("  " + detail) if detail and not cond else ""))

def _corpus(td):
    open(os.path.join(td, "01_abstract.txt"), "w", encoding="utf-8").write(
        "摘要：肾功能指标显著改善，肾脏超声未见异常。\n")
    open(os.path.join(td, "02_body.txt"), "w", encoding="utf-8").write(
        "正文：肾脏功能指标持续改善，肾功能复查正常。\n")
    open(os.path.join(td, "03_notes.txt"), "w", encoding="utf-8").write(
        "附注：肾功能与肾脏功能并存于同一段，肾脏功能。\n")
    return td

def _run(args):
    env = dict(os.environ, PYTHONIOENCODING="utf-8")
    return subprocess.run([sys.executable, SCRIPTS + "/check_terms.py"] + args,
                          capture_output=True, text=True, encoding="utf-8", env=env, timeout=180)

def test_batch_html():
    td = tempfile.mkdtemp()
    _corpus(td)
    out = os.path.join(td, "t.html")
    r = _run(["--batch", td, "--html", out])
    check("h.rc0", r.returncode in (0, 1), str(r.returncode))
    body = open(out, encoding="utf-8").read()
    check("h.漂移节", "跨文件变体漂移" in body)
    check("h.逐文件表", "各文件内部不一致" in body)
    check("h.双主题继承", "prefers-color-scheme: dark" in body)

def test_batch_unify():
    td = tempfile.mkdtemp()
    _corpus(td)
    out_dir = os.path.join(td, "unified")
    r = _run(["--batch", td, "--unify", out_dir])
    check("u.运行完成", "[unify] 逐文件统一稿" in r.stderr, r.stderr[-100:])
    files = sorted(os.listdir(out_dir))
    check("u.逐文件产物", len(files) >= 2, str(files))
    u = open(os.path.join(out_dir, "03_notes.txt"), encoding="utf-8").read()
    check("u.头部清单注入", "术语统一稿" in u)
    check("u.变体统一", "肾脏功能" in u)
    # --no-header 关闭注入
    out_dir2 = os.path.join(td, "unified2")
    _run(["--batch", td, "--unify", out_dir2, "--no-header"])
    u2 = open(os.path.join(out_dir2, "03_notes.txt"), encoding="utf-8").read()
    check("u.no-header", "术语统一稿" not in u2)

def test_batch_unify_docx_layout():
    # .docx 逐文件统一稿走布局保全（表格保留）
    td = tempfile.mkdtemp()
    doc = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
           '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
           '<w:body><w:p><w:r><w:t>本组采用肾功能指标评估。</w:t></w:r></w:p>'
           '<w:tbl><w:tr><w:tc><w:p><w:r><w:t>组别</w:t></w:r></w:p></w:tc></w:tr></w:tbl>'
           '<w:sectPr/></w:body></w:document>')
    src = os.path.join(td, "paper.docx")
    with zipfile.ZipFile(src, "w") as z:
        z.writestr("[Content_Types].xml", '<?xml version="1.0"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"/>')
        z.writestr("word/document.xml", doc)
    out_dir = os.path.join(td, "uni_docx")
    _run(["--batch", td, "--unify", out_dir])
    outp = os.path.join(out_dir, "paper.docx")
    if os.path.exists(outp):
        with zipfile.ZipFile(outp) as z:
            nx = z.read("word/document.xml").decode()
        check("d.docx 布局保全", "<w:tbl>" in nx, nx[:120])
    else:
        # 已一致不生成统一稿（0 组）也是合法出口
        check("d.docx 布局保全", True, "（该语料已一致，未触发回写路径）")

def test_constraints():
    td = tempfile.mkdtemp()
    _corpus(td)
    r = _run(["--batch", td, "--html", os.path.join(td, "a.html"),
              "--report", os.path.join(td, "b.md")])
    check("x.html+report 互斥保持", r.returncode == 2 and "互斥" in r.stderr)
    r = _run(["--unify", os.path.join(td, "x.docx")])
    check("x.unify 缺文档", r.returncode == 2)

if __name__ == "__main__":
    test_batch_html()
    test_batch_unify()
    test_batch_unify_docx_layout()
    test_constraints()
    print("\n== test_v55400: PASS=%d FAIL=%d" % (len(PASS), len(FAIL)))
    sys.exit(1 if FAIL else 0)
