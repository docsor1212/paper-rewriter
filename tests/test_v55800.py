# -*- coding: utf-8 -*-
"""test_v55800 — v5.58.0 重构三期·拆分二期（io_layer/docx_layer/errors 三分）。

等价硬闸同 5.50 口径：hxt_core 薄再导出对象同一性（is）；io_layer/docx_layer/errors
无 hxt_core 反向依赖（AST 闸）；行为冒烟（txt 读取/docx 布局保全 roundtrip/pdf gate）。
死代码清偿：hxt_core 内 _MD_* 旧副本（strip_markdown 5.50 已移 scanner，其私有正则
随迁，hxt_core 残留副本零引用）删除。
"""
import ast, os, sys, zipfile, tempfile
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..")
SCRIPTS = os.path.join(ROOT, "scripts")
sys.path.insert(0, SCRIPTS)
import hxt_core
import io_layer
import docx_layer
import errors
PASS, FAIL = [], []
def check(name, cond, detail=""):
    (PASS if cond else FAIL).append(name)
    print(("PASS  " if cond else "FAIL  ") + name + (("  " + detail) if detail and not cond else ""))

def test_identity():
    pairs = [("read_text", io_layer.read_text), ("read_text_ex", io_layer.read_text_ex),
             ("_transcode_sane", io_layer._transcode_sane),
             ("_extract_pdf", io_layer._extract_pdf),
             ("pdf_confidence_ok", io_layer.pdf_confidence_ok),
             ("PdfGateRejected", io_layer.PdfGateRejected),
             ("pdf_gate_error", io_layer.pdf_gate_error),
             ("write_docx", docx_layer.write_docx),
             ("_extract_docx", docx_layer._extract_docx),
             ("_docx_text_from_xml", docx_layer._docx_text_from_xml),
             ("_scan_doc_paragraphs", docx_layer._scan_doc_paragraphs),
             ("_docx_para_text", docx_layer._docx_para_text),
             ("_docx_rewrite_preserving", docx_layer._docx_rewrite_preserving),
             ("CliError", errors.CliError), ("fail", errors.fail)]
    for name, obj in pairs:
        check("a.%s 同一性" % name, getattr(hxt_core, name, None) is obj)

def test_no_cycle():
    ALLOWED = {"io_layer": {"os", "re", "sys", "time", "zlib", "errors", "docx_layer"},
               "docx_layer": {"html", "os", "re", "shutil", "sys", "zipfile", "errors", "collections", "xml.sax.saxutils"},
               "errors": {"sys"}}
    for mod in ("io_layer", "docx_layer", "errors"):
        src = open(os.path.join(SCRIPTS, mod + ".py"), encoding="utf-8").read()
        mods = set()
        for node in ast.walk(ast.parse(src)):
            if isinstance(node, ast.Import):
                mods.update(a.name for a in node.names)
            elif isinstance(node, ast.ImportFrom) and node.module:
                mods.add(node.module)
        check("n.%s 无 hxt_core 反向依赖" % mod, "hxt_core" not in mods, str(sorted(mods)))
        check("n.%s 依赖面收敛" % mod, mods <= ALLOWED[mod], str(sorted(mods)))

def test_behavior_smoke():
    td = tempfile.mkdtemp()
    fp = os.path.join(td, "t.txt")
    with open(fp, "w", encoding="utf-8") as f:
        f.write("测试文本 Hello")
    check("b.read_text", hxt_core.read_text(fp).strip() == "测试文本 Hello")
    check("b.pdf gate", hxt_core.pdf_confidence_ok("中", "中") is True)
    orig = os.path.join(td, "o.docx")
    doc = ('<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
           '<w:body><w:p><w:r><w:t>段落一：需要改写的句子。</w:t></w:r></w:p>'
           '<w:tbl><w:tr><w:tc><w:p><w:r><w:t>表格保留</w:t></w:r></w:p></w:tc></w:tr></w:tbl>'
           '<w:sectPr/></w:body></w:document>')
    with zipfile.ZipFile(orig, "w") as z:
        z.writestr("[Content_Types].xml", '<x/>')
        z.writestr("word/document.xml", doc)
    t = hxt_core._extract_docx(orig)
    out = os.path.join(td, "n.docx")
    hxt_core.write_docx(t.replace("需要改写的句子", "改写后的句子"), out, src_path=orig)
    with zipfile.ZipFile(out) as z:
        nx = z.read("word/document.xml").decode()
    check("b.docx 布局保全", "<w:tbl>" in nx and "改写后的句子" in nx)
    check("b.docx roundtrip", hxt_core._extract_docx(out) ==
          t.replace("需要改写的句子", "改写后的句子"))

def test_dead_md_cleared():
    hx = open(os.path.join(SCRIPTS, "hxt_core.py"), encoding="utf-8").read()
    check("d.hxt_core 死 _MD_ 清偿", "_MD_CODE_FENCE_RX" not in hx)
    sc = open(os.path.join(SCRIPTS, "scanner.py"), encoding="utf-8").read()
    check("d.scanner 自有 _MD_ 在位", "_MD_CODE_FENCE_RX" in sc)

def test_marker_migration():
    io = open(os.path.join(SCRIPTS, "io_layer.py"), encoding="utf-8").read()
    dx = open(os.path.join(SCRIPTS, "docx_layer.py"), encoding="utf-8").read()
    hx = open(os.path.join(SCRIPTS, "hxt_core.py"), encoding="utf-8").read()
    check("m.transcode 在 io_layer", "_transcode_sane" in io)
    check("m.write_docx 在 docx_layer", "def write_docx" in dx)
    check("m._XML_ILLEGAL 在 docx_layer", "_XML_ILLEGAL" in dx)
    check("m.hxt_core 薄壳化声明", "拆分二期" in hx)

def test_goldset_green():
    r = os.popen("cd %s && python3 scripts/goldset_check.py" % ROOT).read()
    check("g.goldset OK", "GOLDSET_OK" in r)

if __name__ == "__main__":
    test_identity()
    test_no_cycle()
    test_behavior_smoke()
    test_dead_md_cleared()
    test_marker_migration()
    test_goldset_green()
    print("\n== test_v55800: PASS=%d FAIL=%d" % (len(PASS), len(FAIL)))
    sys.exit(1 if FAIL else 0)
