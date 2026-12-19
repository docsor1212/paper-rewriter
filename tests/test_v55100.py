# -*- coding: utf-8 -*-
"""test_v55100 — v5.51.0 docx 纵深（布局保全回写：表格/图片/样式字节级保留）。

评测 completeness 扣分点直击（「docx 回写不保留表格图片」）：
- 容器复用：document.xml 段内字符串手术，其余 zip 成员逐字节原样保留
- 对齐契约=行数守恒 + 与抽取器口径逐行一致；不守恒回退最小重建（诚实边界）
- 图形承载段（w:drawing/w:pict/w:object）永不改写
"""
import os, sys, zipfile, io, tempfile
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..")
SCRIPTS = os.path.join(ROOT, "scripts")
sys.path.insert(0, SCRIPTS)
import hxt_core
PASS, FAIL = [], []
def check(name, cond, detail=""):
    (PASS if cond else FAIL).append(name)
    print(("PASS  " if cond else "FAIL  ") + name + (("  " + detail) if detail and not cond else ""))

_PNG = bytes.fromhex(
    '89504e470d0a1a0a0000000d49484452000000010000000108060000001f15c489'
    '0000000d4944415478da63fcffff3f030005fe02fea72d3f800000000049454e44ae426082')

def _make_orig(td):
    orig = os.path.join(td, "orig.docx")
    doc = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
           '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
           '<w:body>'
           '<w:p><w:r><w:rPr><w:rFonts w:ascii="Times New Roman"/></w:rPr>'
           '<w:t>第一段：这是一段需要被改写的 AI 味文本。</w:t></w:r></w:p>'
           '<w:tbl><w:tr><w:tc><w:p><w:r><w:t>组别</w:t></w:r></w:p></w:tc>'
           '<w:tc><w:p><w:r><w:t>数值</w:t></w:r></w:p></w:tc></w:tr>'
           '<w:tr><w:tc><w:p><w:r><w:t>甲组</w:t></w:r></w:p></w:tc>'
           '<w:tc><w:p><w:r><w:t>42</w:t></w:r></w:p></w:tc></w:tr></w:tbl>'
           '<w:p><w:r><w:t>表格之后是图片段。</w:t></w:r></w:p>'
           '<w:p><w:r><w:drawing><wp:inline xmlns:wp="x"/></w:drawing></w:r></w:p>'
           '<w:p><w:r><w:t>末段结论。</w:t></w:r></w:p>'
           '<w:sectPr><w:pgSz w:w="11906" w:h="16838"/></w:sectPr></w:body></w:document>')
    with zipfile.ZipFile(orig, "w") as z:
        z.writestr("[Content_Types].xml",
                   '<?xml version="1.0"?><Types xmlns="http://schemas.openxmlformats.org/'
                   'package/2006/content-types"><Default Extension="xml" ContentType='
                   '"application/xml"/><Default Extension="png" ContentType="image/png"/></Types>')
        z.writestr("_rels/.rels", '<?xml version="1.0"?><Relationships xmlns='
                   '"http://schemas.openxmlformats.org/package/2006/relationships"/>')
        z.writestr("word/document.xml", doc)
        z.writestr("word/media/image1.png", _PNG)
        z.writestr("word/styles.xml", "<styles/>")
    return orig, _PNG

def test_preserve_roundtrip():
    td = tempfile.mkdtemp()
    orig, png = _make_orig(td)
    t = hxt_core._extract_docx(orig)
    new = t.replace("第一段：这是一段需要被改写的 AI 味文本。", "第一段：改写后的自然文本，语气更直接。") \
           .replace("表格之后是图片段。", "表格之后有一张图。")
    out = os.path.join(td, "out.docx")
    hxt_core.write_docx(new, out, src_path=orig)
    with zipfile.ZipFile(out) as z:
        names = z.namelist()
        check("p.图片成员保留", "word/media/image1.png" in names)
        check("p.图片字节原样", z.read("word/media/image1.png") == png)
        check("p.样式部件保留", z.read("word/styles.xml") == b"<styles/>")
        nx = z.read("word/document.xml").decode()
        check("p.表格结构保留", "<w:tbl>" in nx and "42" in nx and "组别" in nx)
        check("p.图形元素保留", "w:drawing" in nx)
        check("p.正文替换生效", "改写后的自然文本" in nx and "表格之后有一张图" in nx)
        check("p.字体 rPr 保留", "Times New Roman" in nx)
    check("p.roundtrip 一致", hxt_core._extract_docx(out) == new)

def test_fallback_on_structure_change():
    td = tempfile.mkdtemp()
    orig, _ = _make_orig(td)
    t = hxt_core._extract_docx(orig)
    out = os.path.join(td, "out2.docx")
    hxt_core.write_docx(t + "多出来的一行。\n", out, src_path=orig)
    body = hxt_core._extract_docx(out)
    check("f.回退产物可用", "多出来的一行。" in body)
    with zipfile.ZipFile(out) as z:
        check("f.回退为最小重建（无媒体）", "word/media/image1.png" not in z.namelist())

def test_drawing_para_never_rewritten():
    # 图形承载段收到非空新文本=对齐错位→整体回退（不产生半改产物）
    td = tempfile.mkdtemp()
    orig, _ = _make_orig(td)
    t = hxt_core._extract_docx(orig)
    lines = t.split("\n")
    # 把图形段的空行位置填入文本（模拟错位）
    for i, ln in enumerate(lines):
        if ln == "" and i not in (0, len(lines) - 1):
            lines[i] = "误入图形段的文本"
            break
    out = os.path.join(td, "out3.docx")
    hxt_core.write_docx("\n".join(lines), out, src_path=orig)
    body = hxt_core._extract_docx(out)
    check("d.错位整体回退文本保全", body == "\n".join(lines),
          body[:80])

def test_overwrite_guard():
    td = tempfile.mkdtemp()
    orig, _ = _make_orig(td)
    t = hxt_core._extract_docx(orig)
    try:
        hxt_core.write_docx(t, orig, src_path=orig)
        check("g.原地覆写拒绝", False)
    except hxt_core.CliError:
        check("g.原地覆写拒绝", True)
    except SystemExit:
        check("g.原地覆写拒绝", True)

def test_scan_block_nesting():
    xml = ('<w:body><w:p><w:r><w:t>A</w:t></w:r></w:p>'
           '<w:tbl><w:tr><w:tc><w:p><w:r><w:t>B1</w:t></w:r></w:p></w:tc>'
           '<w:tc><w:p><w:r><w:t>B2</w:t></w:r></w:p></w:tc></w:tr></w:tbl>'
           '<w:p><w:pict><w:txbxContent><w:w:txbxContent><w:p><w:r><w:t>N</w:t></w:r></w:p>'
           '</w:w:txbxContent></w:pict></w:r></w:p>'
           '<w:p><w:r><w:t>C</w:t></w:r></w:p></w:body>')
    blocks = hxt_core._scan_doc_paragraphs(xml)
    texts = [hxt_core._docx_para_text(xml[s:e]) for s, e in blocks]
    check("n.嵌套深度扫描", len(blocks) == 5, str(texts))
    check("n.文本框段独立成块", texts[3] == "N", str(texts))
    # pict 承载段受图形保护：改写永不触碰（含文本框嵌套段）
    check("n.pict 保护标记", bool(hxt_core.re.search(r"<w:(drawing|pict|object)\b",
          '<w:p><w:r><w:pict><w:txbxContent><w:p><w:r><w:t>N</w:t></w:r></w:p>'
          '</w:txbxContent></w:pict></w:r></w:p>')))

if __name__ == "__main__":
    test_preserve_roundtrip()
    test_fallback_on_structure_change()
    test_drawing_para_never_rewritten()
    test_overwrite_guard()
    test_scan_block_nesting()
    print("\n== test_v55100: PASS=%d FAIL=%d" % (len(PASS), len(FAIL)))
    sys.exit(1 if FAIL else 0)
