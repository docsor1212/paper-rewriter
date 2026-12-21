# -*- coding: utf-8 -*-
"""hxt_core.py — 学术风格工具箱共享核心：模式加载、语言识别、扫描与评分。

设计原则：
- 纯 Python 标准库，零第三方依赖，100% 本地运行，零上传。
- 诚实口径：本引擎输出的是「风格特征启发式评分」，不是任何外部服务的官方分数，
  也不说明文字由谁写成。
- 术语保护：正当学术用法（如 mutational landscape、pivotal trial、序列对齐、
  沉淀反应）不误报。朴素词表会把它们当机器腔特征，这是本引擎的核心差异化。
"""

__version__ = "5.57.0"

import json
import os
import re
import sys
import time
import unicodedata

from _sections_block import (_SECTION_PATTERNS, _is_heading_line,  # noqa: F401
                             _normalize_heading)

HERE = os.path.dirname(os.path.abspath(__file__))

# ---------------------------------------------------------------------------
# 模式加载
# ---------------------------------------------------------------------------

def read_text(path, max_mb=50.0, retries=2):
    """共享文本读取（v1.8.0 加重试）：三重守卫 + 重试退避。

    只读调用方显式指定的路径；本工具不访问网络、不读其他位置。
    """
    last_err = None
    for attempt in range(1 + max(0, retries)):
        try:
            return _read_text_impl(path, max_mb)
        except OSError as e:
            last_err = e
            if attempt < retries:
                time.sleep(0.1 * (attempt + 1))
    raise last_err


def _read_text_impl(path, max_mb):
    size = os.path.getsize(path)
    if size > max_mb * 1024 * 1024:
        raise ValueError(
            "文件 %.1fMB 超过 %.0fMB 上限（约为常规论文数十倍体量）——"
            "扫描路径支持任意大小自动分块，此上限仅为内存保护；确需处理请拆分文件"
            % (size / 1048576.0, max_mb))
    if path.lower().endswith(".docx"):
        return _extract_docx(path)
    if path.lower().endswith(".pdf"):
        return _extract_pdf(path)
    global _last_encoding
    _last_encoding = None  # 每次读入清位（v4.0.0 评测 P2：防跨文件泄漏到下一次 read_text_ex）
    with open(path, "rb") as f:
        data = f.read()
    # 编码自适应（v4.0.0：极端编码场景此前依赖外部工具导出，本版起包内直读）：
    # UTF-16 BOM 判定最前（UTF-16 的交错 NUL 是合法编码而非二进制特征）→
    # UTF-8 严格解码 → 二进制 NUL 拒收 → GB18030（GBK/GB2312 超集）严格解码+卫生
    # 检查——中文 Windows 记事本/旧导出的 GBK 文件直接透明转码，不再要求用户
    # 手工「另存为 UTF-8」。转码是显式标注的（stderr 提示 + read_text_ex meta），
    # 不做静默改写。全部失败才走旧拒收路径。
    if data[:2] in (b"\xff\xfe", b"\xfe\xff"):
        try:
            text = data.decode("utf-16")
            if _transcode_sane(text):  # 卫生检查同款：垃圾字节解码成控制字符=拒绝
                _note_encoding("UTF-16")
                return text
        except UnicodeDecodeError:
            pass
    try:
        text = data.decode("utf-8-sig")
        # NUL 是合法 UTF-8 码点——二进制判据必须作用在解码后的文本上
        # （v4.0.0 回归修复：原字节级 `0 in data` 会把 UTF-16 误杀，挪后别把二进制放进）
        if "\x00" in text:
            raise ValueError(
                "输入疑似二进制或损坏文件（无法作为可读文本打开）——常见原因：Word/网页"
                "「另存为」时格式选错（.doc/.rtf/.mht），或文件在传输中损坏。"
                "处置：Word 文档请直接用 .docx 输入（支持直读）；其他文件用文本编辑器"
                "打开并另存为 UTF-8 编码的 .txt")
        return text
    except UnicodeDecodeError:
        pass
    if 0 in data:
        raise ValueError(
            "输入疑似二进制或损坏文件（无法作为可读文本打开）——常见原因：Word/网页"
            "「另存为」时格式选错（.doc/.rtf/.mht），或文件在传输中损坏。"
            "处置：Word 文档请直接用 .docx 输入（支持直读）；其他文件用文本编辑器"
            "打开并另存为 UTF-8 编码的 .txt")
    _sample = data if len(data) <= 262144 else data[8192:262144]
    high = sum(1 for b in _sample if b >= 0x80)
    if high >= max(1, len(_sample)) * 0.02:
        try:
            text = data.decode("gb18030")  # GBK/GB2312 的超集，严格解码
        except (UnicodeDecodeError, ValueError):
            text = None
        if (text is not None and _transcode_sane(text)
                and _gbk_prose_signal(text)):
            _note_encoding("GBK/GB18030")
            return text
    text = data.decode("utf-8-sig", errors="replace")
    # replace 兜底里的少量 U+FFFD（v4.0.0 评测 P1-4：低密度 GBK/损坏尾部
    # 不足以拒收，但也不该静默）——标注后放行
    n_fffd = text.count(chr(0xFFFD))
    if 0 < n_fffd <= max(1, len(text)) * 0.02:
        try:
            sys.stderr.write(
                "[提示] 文件含 %d 处无法解码的字节（已用占位符标出）——"
                "常见于编码混杂或尾部损坏，建议核对占位符附近内容\n" % n_fffd)
        except Exception:
            pass
    # 乱码守卫：非 UTF-8 文本（GBK/UTF-16 等）解码后大量 U+FFFD，
    # 「垃圾进→干净出」是对信任判断工具最坏的失败态，必须拒绝
    if text.count(chr(0xFFFD)) / max(1, len(text)) > 0.02:
        raise ValueError(
            "输入文件不是 UTF-8/GBK/UTF-16 等可识别文本编码（解码后乱码过多）——"
            "继续处理会得到成片乱码。处置：确认文件是纯文本（Word 请用 .docx 直读），"
            "或用文本编辑器打开后「另存为」UTF-8 编码再试（Windows 记事本「另存为」"
            "对话框右下角可选编码）")
    return text


_GBK_PUNCT = "，。、；：！？「」『』（）《》\u201c\u201d\u2018\u2019"


def _gbk_prose_signal(text):
    """GBK 接受的行文信号（v4.0.0 审计 P1）：真实 GBK 中文几乎必含全角标点
    （，。等）；而「损坏 UTF-8 被误读成 GB18030」的 mojibake 恰好会把标点
    字节拆成怪 CJK——行文信号消失。无任何中文标点的 GB18030 严格解码结果
    不接受（宁可拒收给指引，不静默产出整篇 mojibake）。"""
    # 密度制：短文 1 个即可，长文按 1/500 递增（mojibake 实测标点数=0，
    # 真 GBK 行文几乎必有标点；中文测试。类短句只有 1 个标点也要放行）
    n_punct = sum(1 for ch in text if ch in _GBK_PUNCT)
    return n_punct >= max(1, len(text) // 500)


def _transcode_sane(text):
    """转码卫生检查（v4.0.0）：解码结果须像人读文本——常规文字（ASCII 可见/
    中文/中文标点/全角/日文/常用标点）占比 ≥70% 且控制字符（除 \t\n\r）
    占比 <1%。不满足=解码出来的是垃圾（如 \x00\x01 序列读成 U+0100 类怪
    字母），转码失败走旧拒收路径。"""
    sample = text[:20000] or text
    normal = bad = 0
    for ch in sample:
        o = ord(ch)
        if o < 32 and ch not in "\t\n\r":
            bad += 1
            continue
        if 0xE000 <= o <= 0xF8FF:
            # PUA 私有区（v4.0.0 审计 P1）：GBK 误转码损坏 UTF-8 的伴生怪字
            # ——乱码 CJK 本身落在 CJK 白名单内拦不住，PUA 是可靠的坏指纹
            bad += 1
            continue
        if (0x20 <= o <= 0x7E or 0x4E00 <= o <= 0x9FFF or 0x3400 <= o <= 0x4DBF
                or 0x3000 <= o <= 0x303F or 0xFF00 <= o <= 0xFFEF
                or 0x3040 <= o <= 0x30FF or 0x2000 <= o <= 0x206F
                or 0xA0 <= o <= 0xFF or o in (9, 10, 13)):
            normal += 1
    if not sample:
        return True
    # 两个比值同用 sample 口径（v4.0.0 评测 P1：normal 全文累计÷采样长会让
    # 大文件的 70% 检查失效）；控制字符率另按全文兜底
    bad_all = sum(1 for ch in text if ord(ch) < 32 and ch not in "\t\n\r")
    return normal / len(sample) >= 0.7 and bad_all / max(1, len(text)) < 0.01


_last_encoding = None  # v4.0.0：_read_text_impl 记录非 UTF-8 转码事件（read_text_ex 消费）


def _note_encoding(enc):
    """转码标注（v4.0.0）：stderr 提示（全部 CLI 经 _read_text_impl 可见）；
    记录到 _last_encoding 供 read_text_ex 带进 meta（结构化消费方）。"""
    global _last_encoding
    _last_encoding = enc
    try:
        sys.stderr.write(
            "[提示] 输入为 %s 编码，已自动转码处理——建议在编辑器中另存为 UTF-8，"
            "后续处理不再出现本提示\n" % enc)
    except Exception:
        pass


def read_text_ex(path, max_mb=50.0, retries=2):
    """read_text 的带元数据版（v2.8.0）：返回 (text, meta)。

    meta 对 .pdf 输入为 {"confidence": 高/中/低, "indicators": {…},
    "notes": [建议…]}——
    置信度由 _pdf_confidence 的四项启发指标合成，把「PDF 直读需人工复核」
    升级为「工具告诉你这次抽取有多可信」。其余格式 meta={}。"""
    global _last_encoding
    text = read_text(path, max_mb=max_mb, retries=retries)
    meta = {}
    if path.lower().endswith(".pdf"):
        meta = _pdf_confidence(
            text, had_tounicode=getattr(_extract_pdf, "last_tounicode", False))
    elif _last_encoding:
        meta = {"encoding": _last_encoding + "（已自动转码）"}
    _last_encoding = None
    return text, meta


# 英文常用词抽样表（~120 高频学术/功能词；命中率是抽取健全性的强信号）
_PDF_PROBE_WORDS = frozenset((
    "the of and to in a is that for it as was with be this are or by from not "
    "which we results method methods study analysis data table figure "
    "between using based group value time than these however their such can "
    "may has have been were more when two different case used shown show "
    "level change significant treatment patients model effect observed "
    "conclusion introduction discussion abstract keywords references et al"
).split())


# ── markdown 感知（v3.6.0，医学知识库场景：隔壁产出 .md 文档扫描假阳性根治）──
# 2026-10-14 实测：风湿免疫知识库 21 篇（27 万字符正文）原始分 26-100 全由
# markdown 标记贡献（×25,782 占命中 99.9%），剥离后 0-1 分/低档——正文是干净的。
_MD_CODE_FENCE_RX = re.compile(r"```.*?```", re.S)
_MD_TABLE_ROW_RX = re.compile(r"^\|.*\|$", re.M)
_MD_HEAD_RX = re.compile(r"^#{1,6}\s*", re.M)
_MD_UL_RX = re.compile(r"^\s*[-*+]\s+", re.M)
_MD_OL_RX = re.compile(r"^\s*\d+\.\s+", re.M)
_MD_BOLD_RX = re.compile(r"\*\*([^*]+)\*\*")


PDF_CONF_RANK = {"低": 0, "中": 1, "高": 2}

def pdf_confidence_ok(confidence, min_confidence):
    """--pdf-min-confidence 门闸（v3.3.0，stability 处方）：置信度低于阈值
    返回 False——调用方据此拒收（低=乱码形态/中=需抽查），提示导出 UTF-8。"""
    if not confidence or not min_confidence:
        return True
    return PDF_CONF_RANK.get(confidence, 0) >= PDF_CONF_RANK.get(min_confidence, 0)


class PdfGateRejected(ValueError):
    """PDF 置信度门闸拒收（v3.8.0）：确定性失败——批量模式据此跳过重试
    队列并计入熔断计数（同批 ≥3 个被拒=源头质量问题，输出批级警告）。"""


def pdf_gate_error(confidence, gate, notes=None):
    """PDF 置信度门闸统一报错（v3.7.0 收拢）：全部 4 处调用点共用一处文案，
    改文案只改这里。返回 PdfGateRejected（ValueError 子类，存量捕获兼容）。
    面向非技术用户说清「为什么拒收 + 该怎么办」；
    文案含「低于门闸」短语——离线测试按此锚点断言。"""
    msg = ("这份 PDF 的文字层质量低（抽取置信度 %s，低于门闸 %s）——直接抽取会得到"
           "乱码或缺字，低质量输入会连带破坏完整性守卫的可靠性，已拒收。"
           % (confidence, gate))
    act = ("处置：优先从原编辑器（Word/LaTeX/Overleaf）导出 UTF-8 纯文本；扫描件先做 "
           "OCR；确要继续可调低 --pdf-min-confidence（输出需人工复核）")
    if notes:
        msg += "（检测注记: %s）" % ("；".join(notes) or "无")
    return PdfGateRejected(msg + "——" + act)


def _pdf_confidence(text, had_tounicode=False):
    """PDF 抽取置信度自评（v2.8.0 四指标合成；v3.0.0 校准）。

    高：常用词命中率 >=25% 且控制字符率 <0.3% 且词均长 3-9；
    低：命中率 <8% 或控制字符率 >=2% 或词均长 >14（乱码典型形态）；
    其余中。置信度自评与门闸判定仍是启发式口径（v3.8.0 起缺省门=中，低置信默认拒收）。
    had_tounicode（v3.0.0）：源 PDF 含 ToUnicode CMap 时「高」封顶为「中」——
    嵌入字体子集存在字面替换风险，乱码探针无法发现语义级错映射。"""
    words = re.findall(r"[A-Za-z]+", text)
    n = len(words)
    if n < 30:
        return {"confidence": "低",
                "indicators": {"words": n},
                "notes": ["可抽取词过少（%d 个）——常见于扫描件/图片型或表格页，"
                          "请用 OCR 或导出 UTF-8 文本" % n]}
    hit = sum(1 for w in words if w.lower() in _PDF_PROBE_WORDS)
    hit_rate = hit / n
    ctrl = sum(1 for c in text if ord(c) < 32 and c not in "\n\t\r") / max(1, len(text))
    avg_len = sum(len(w) for w in words) / n
    indicators = {"words": n, "probe_hit_rate": round(hit_rate, 3),
                  "ctrl_rate": round(ctrl, 4), "avg_word_len": round(avg_len, 1)}
    notes = []
    if hit_rate >= 0.25 and ctrl < 0.003 and 3.0 <= avg_len <= 9.0:
        conf = "高"
        if had_tounicode:
            conf = "中"
            notes.append("源 PDF 含 ToUnicode CMap（嵌入字体）——字面抽取已过乱码"
                         "探针，但字体子集存在字面替换风险，建议抽查关键数字与术语")
    elif hit_rate < 0.08 or ctrl >= 0.02 or avg_len > 14.0:
        conf = "低"
        if avg_len > 14.0:
            notes.append("词均长 %.1f（正常 3-9）——断词/粘连形态，疑字符映射异常"
                         "——强烈建议导出 UTF-8 文本后重试" % avg_len)
        else:
            notes.append("常用词命中率仅 %.0f%%（控制字符 %.1f%%）——疑非英文文本"
                         "或字符映射异常——请人工抽查或导出 UTF-8 文本后重试"
                         % (hit_rate * 100, ctrl * 100))
    else:
        conf = "中"
        notes.append("抽取可用但建议抽查（命中率 %.0f%%/词均长 %.1f）——"
                     "可能存在断词或字符丢失" % (hit_rate * 100, avg_len))
    return {"confidence": conf, "indicators": indicators, "notes": notes}


def _pdf_literal_string(data, i):
    """从 data[i]=='(' 起字符级走查字面串（嵌套括号深度计数+全转义还原）。

    返回 (bytes 内容, 串后位置)。处理 \\n 行续接、\\(\\)\\\\、八进制、
    以及两位数字的未定义转义跳过。"""
    depth = 1
    out = bytearray()
    i += 1
    n = len(data)
    while i < n and depth > 0:
        c = data[i]
        if c == 0x5C:  # backslash
            if i + 1 >= n:
                break
            nxt = data[i + 1]
            if nxt == 0x0A:  # 行续接 \<LF>
                i += 2
                continue
            if nxt == 0x0D:
                i += 2
                if i < n and data[i] == 0x0A:
                    i += 1
                continue
            esc = {0x6E: 0x0A, 0x72: 0x0D, 0x74: 0x09, 0x62: 0x08, 0x66: 0x0C,
                   0x28: 0x28, 0x29: 0x29, 0x5C: 0x5C}
            if nxt in esc:
                out.append(esc[nxt])
                i += 2
                continue
            if 0x30 <= nxt <= 0x37:  # 八进制 \ooo
                j = i + 1
                val = 0
                k = 0
                while j < n and k < 3 and 0x30 <= data[j] <= 0x37:
                    val = val * 8 + (data[j] - 0x30)
                    j += 1
                    k += 1
                out.append(val & 0xFF)
                i = j
                continue
            i += 2  # \8 \9 未定义转义：PDF 规范=忽略反斜杠、字符保留
            out.append(nxt)
            continue
        if c == 0x28:  # 嵌套 (
            depth += 1
            out.append(c)
            i += 1
            continue
        if c == 0x29:  # )
            depth -= 1
            if depth == 0:
                return bytes(out), i + 1
            out.append(c)
            i += 1
            continue
        out.append(c)
        i += 1
    return bytes(out), i


def _pdf_at_operator(data, i, op):
    """判断 data[i:i+len(op)] 是否为内容流操作符（v2.2.0 无空格形态支持）。

    生成器常省略操作符前空格（`72 720Td`）。判定：前一字节是数字/空白
    （操作数收尾）且后一字节是空白/分隔符/串首。字面串与 hex 串内部已被
    状态机整串消费，不会走到这里。"""
    ln = len(op)
    if data[i:i + ln] != op:
        return False
    if i > 0 and data[i - 1:i] not in b" \t\r\n0123456789)]":
        return False
    nxt = data[i + ln:i + ln + 1]
    return nxt in (b"", b" ", b"\t", b"\r", b"\n", b"(", b"[", b"<", b"/")


def _pdf_walk_text(data):
    """走查内容流：抽字面串与 hex 串（跟随 Tj/'/"/TJ 或 TJ 数组内），
    操作符间插空格、BT/ET/T*/Td/TD 处插换行（v2.2.0 起含无空格形态）。"""
    out = []
    i = 0
    n = len(data)
    while i < n:
        c = data[i]
        if c == 0x28:  # ( 字面串
            s, j = _pdf_literal_string(data, i)
            if s.startswith(b"\xfe\xff"):
                # UTF-16BE 字符串（v2.2.0）：英文 PDF 的生成器有时用 UTF-16BE 存
                # 纯 ASCII 文本——解码后可用；含非 ASCII 视为嵌入字体信号，
                # 保留原字节交由下游控制字符/GBK 探针拦截。
                try:
                    dec = s[2:].decode("utf-16-be")
                    if dec.isascii():
                        s = dec.encode("ascii")
                except (UnicodeDecodeError, UnicodeEncodeError):
                    pass
            k = j
            while k < n and data[k:k+1].isspace():
                k += 1
            op2 = data[k:k+2]
            if op2[:2] in (b"Tj", b"' ", b'" ') or (n > k and data[k:k+1] in (b"'", b'"')):
                out.append(s)
                out.append(b" ")
                i = k + (1 if data[k:k+1] in (b"'", b'"') else 2)
                continue
            # TJ 数组内或紧随 ]：也收集（数组元素间插空格）
            out.append(s)
            out.append(b" ")
            i = j
            continue
        if c == 0x3C and data[i:i+2] != b"<<":  # < hex 串（非字典）
            j = data.find(b">", i)
            if j == -1:
                break
            hx = re.sub(rb"[^0-9A-Fa-f]", b"", data[i+1:j])
            if len(hx) % 2 == 1:
                hx += b"0"
            try:
                out.append(bytes.fromhex(hx.decode("ascii")))
                out.append(b" ")
            except Exception:
                pass
            i = j + 1
            continue
        if (data[i:i+2] in (b"BT", b"ET")
                or _pdf_at_operator(data, i, b"T*")
                or _pdf_at_operator(data, i, b"Td")
                or _pdf_at_operator(data, i, b"TD")):
            out.append(b"\n")
        i += 1
    return b"".join(out)


def _extract_pdf(path):
    """PDF 文本直读（v1.6.0 实验性，纯标准库，字符级状态机）。

    能力：未加密、FlateDecode/未压缩、文本型 PDF（v3.0.0 起含嵌字体/ToUnicode
    的英文 PDF——见下）。明确拒绝：加密 PDF；抽取结果乱码/控制字符超阈的 PDF
    （最坏失败态=乱码静默放行，后置三探针设防：控制字符率/GBK 回程/FFFD 占比）。
    ToUnicode CMap 不再硬拒（v3.0.0）：30 篇真实中文医学 PDF 对照实验——29 篇
    仍被控制字符探针拦下、1 篇解压预算拒绝（CID 编码文件对硬拒是冗余），而英文
    嵌字体 PDF 被硬拒纯属误伤——降级为置信度封顶信号（_extract_pdf.last_tounicode，
    read_text_ex 读取后把「高」封顶为「中」并注明建议抽查；校准正本
    references/pdf_confidence.md）。
    尽力探测可漏网：抽取结果请人工检查。"""
    import zlib
    with open(path, "rb") as f:
        raw = f.read()
    _extract_pdf.last_tounicode = b"/ToUnicode" in raw
    if not raw.startswith(b"%PDF"):
        raise ValueError("输入 .pdf 缺少 PDF 头——文件可能损坏或只是改了扩展名")
    if b"/Encrypt" in raw:
        raise ValueError("输入 PDF 受密码保护——请解除密码或导出为 UTF-8 文本")
    parts = []
    total_unc = 0  # v2.2.0 累计解压预算：单流 20MB + 全文 50MB，防多流炸弹
    for m in re.finditer(rb"stream\r?\n(.*?)endstream", raw, re.S):
        comp = m.group(1).rstrip(b"\r\n")
        try:
            d = zlib.decompressobj()
            data = d.decompress(comp, 20 * 1024 * 1024 + 1)
            if d.unconsumed_tail:
                raise ValueError("PDF 内容流解压后超过 20MB 上限——请拆分或导出文本")
        except zlib.error:
            data = comp  # 未压缩内容流（合法 PDF）直接使用
        total_unc += len(data)
        if total_unc > 50 * 1024 * 1024:
            raise ValueError(
                "PDF 内容流累计解压超过 50MB 上限（与 read_text 的 50MB 文件上限"
                "同口径）——请拆分或导出为 UTF-8 文本")
        if b"Tj" not in data and b"TJ" not in data:
            continue
        parts.append(_pdf_walk_text(data))
    if not parts:
        raise ValueError(
            "PDF 中未找到可抽取的文本流（可能是扫描件/纯图片 PDF）——"
            "请用 OCR 或导出为 UTF-8 文本")
    text = "".join(p.decode("latin-1") for p in parts)
    # 乱码探针（最坏失败态=乱码静默放行）：控制字符率 + GBK 回程两道实闸；
    # FFFD 守卫对当前 latin-1 解码路径恒空，留作未来非 latin-1 解码扩展的兜底
    ctrl = sum(1 for c in text if ord(c) < 32 and c not in "\n\t\r")
    if ctrl / max(1, len(text)) > 0.005:
        raise ValueError(
            "PDF 抽取文本含大量控制字符（疑 CJK/嵌入字体编码）——"
            "请导出为 UTF-8 文本后重试")
    try:
        gbk = text.encode("latin-1", errors="strict").decode("gbk", errors="strict")
        cjk = sum(1 for ch in gbk if "\u4e00" <= ch <= "\u9fff")
        if cjk / max(1, len(gbk)) > 0.2:
            raise ValueError(
                "这份 PDF 抽出来的文本疑似中文嵌入字体编码错乱（GBK 回程探测命中 CJK）——"
                "直接使用会得到乱码。处置：从原编辑器导出 UTF-8 纯文本后重试")
    except (UnicodeEncodeError, UnicodeDecodeError):
        pass
    if text.count(chr(0xFFFD)) / max(1, len(text)) > 0.02:
        raise ValueError(
            "这份 PDF 的文字层抽出来大量乱码（嵌入字体缺映射的典型形态）——"
            "直接继续会污染守卫判定。处置：从原编辑器导出 UTF-8 纯文本，或先 OCR")
    return re.sub(r"\n{3,}", "\n\n", text).strip() + "\n"


def build_revision_log(applied, removed, source=""):
    """修订记录构建（v1.6.0 --track）：机械清理层做过的每一处修改。

    返回 (markdown_str, json_obj)。与 compare 的 diff 互补：
    diff 对比任意两稿；本记录审计工具自身的修改行为。
    """
    import datetime as _dt
    entries = []
    for note, n in (applied or {}).items():
        entries.append({"kind": "replace", "rule": note, "count": n})
    for x in (removed or []):
        entries.append({"kind": "delete" if not x.get("kept") else "flag",
                        "text": x.get("text", ""), "reason": x.get("reason", "")})
    md = ["# 修订记录（paper-rewriter v%s）" % __version__, ""]
    if source:
        md.append("来源: %s" % source)
    md.append("生成时间: %s" % _dt.datetime.now().strftime("%Y-%m-%d %H:%M"))
    md.append("")
    rep = [e for e in entries if e["kind"] == "replace"]
    dele = [e for e in entries if e["kind"] == "delete"]
    flag = [e for e in entries if e["kind"] == "flag"]
    if rep:
        md.append("## 替换类修复")
        for e in rep:
            md.append("- %s ×%d" % (e["rule"], e["count"]))
    if dele:
        md.append("## 整句删除")
        for e in dele:
            md.append("- [%s] %s" % (e["reason"], e["text"]))
    if flag:
        md.append("## 标记待审（未自动删除）")
        for e in flag:
            md.append("- [%s] %s" % (e["reason"], e["text"]))
    if not entries:
        md.append("无修改记录。" + ("（--rewrite 模式：机械清理层未参与，仅守卫复核）"
                                   if "rewrite" in (source or "") else ""))
    md.append("")
    if any(str(e.get("rule", "")).startswith("深改档:") for e in entries):
        md.append("口径: 含 --deep 深改档确定性句式转换（见上）；其余黑话/节奏仍由 agent 深改。")
    else:
        md.append("口径: 机械清理层仅做语法安全修复；黑话/八股/节奏由 agent 按指南深改，"
                  "不在本记录范围内。")
    return "\n".join(md), {"entries": entries, "generated": _dt.datetime.now().isoformat(timespec="seconds")}


# 论文章节标题模式（中英双语；行首匹配，标题行 ≤40 字符）
# 标题行加严（v1.7.0）：行内不得含句末标点/句中冒号带内容——排除
# 「方法：回顾性分析…」结构式摘要标签行与「Results are shown in Table 1.」
# 这类以句号结尾的正文句；编号前缀支持「1 引言」「2. Methods」「3.1 数据」。
def _docx_text_from_xml(xml):
    """document.xml 文本抽取（v1.3.0 口径正本，v5.51.0 抽出共享）：
    域代码/删除文本剥除 → 段落/软换行/制表转换行 → 剥标签还原实体 →
    连续空行压缩。布局保全回写用它做对齐口径校验——回写映射与抽取
    必须同源同语义。"""
    import html as _html
    xml = re.sub(r"<w:instrText\b.*?</w:instrText>", "", xml, flags=re.S)
    xml = re.sub(r"<w:delText\b.*?</w:delText>", "", xml, flags=re.S)
    xml = re.sub(r"<w:p\b", "\n<w:p ", xml)
    xml = re.sub(r"<w:br\b|<w:cr\b", "\n<w:br ", xml)
    xml = re.sub(r"<w:tab\b", "\t<w:tab ", xml)
    text = _html.unescape(re.sub(r"<[^>]+>", "", xml))
    text = re.sub(r"\n{3,}", "\n\n", text).strip() + "\n"
    return text


def _extract_docx(path):
    """docx 纯文本抽取（v1.3.0，纯标准库）：zipfile 读 word/document.xml，
    段落边界转换行，剥全部 XML 标签后还原实体。PDF 无零依赖可靠抽取，
    不做假承诺——请先导出为文本。"""
    import zipfile, html as _html
    try:
        with zipfile.ZipFile(path) as z:
            # zip 炸弹守卫：max_mb 量的是压缩包，必须另查未压缩尺寸
            info = z.getinfo("word/document.xml")
            if info.file_size > 20 * 1024 * 1024:
                raise ValueError(
                    "docx 正文解压后超过 20MB——请删除嵌入媒体后另存，或拆分文档")
            xml = z.read("word/document.xml").decode("utf-8", errors="replace")
    except KeyError as e:
        raise ValueError(
            "输入 .docx 缺少正文部件（%s）——可能只是改了扩展名，请另存为真正的 .docx" % e)
    except RuntimeError as e:
        raise ValueError(
            "输入 .docx 受密码保护——请解除密码后另存（%s）" % e)
    except zipfile.BadZipFile as e:
        raise ValueError(
            "输入 .docx 无法解析（文件损坏或实际不是 docx 格式）——"
            "请另存为 .docx，或转存为 UTF-8 纯文本（%s）" % e)
    text = _docx_text_from_xml(xml)
    # 乱码守卫与纯文本路径同款（docx 内嵌非 UTF-8 XML 的最坏失败态）
    if text.count(chr(0xFFFD)) / max(1, len(text)) > 0.02:
        raise ValueError(
            "这个 .docx 的内嵌文本疑似非 UTF-8（常见于旧版转换或第三方工具生成）——"
            "直接继续会得到乱码。处置：用 Word/WPS 打开另存为常规 .docx，"
            "或导出 UTF-8 纯文本")
    return text


# ── docx 回写（v4.4.0，纯标准库）：最小 OOXML 三部件，文本行→段落 ──
# 诚实边界：只做纯段落回写，不重建表格/图片/编号/样式——复杂格式稿件请把
# 文本产物人工合并回原文档，或直接使用 .txt 输出。与 _extract_docx（v1.3.0）
# 合起来构成 Word 工作流闭环：docx 直读 → 清理/统一 → -o 改稿.docx 回 Word。
_DOCX_CT = (
    '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\r\n'
    '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
    '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
    '<Default Extension="xml" ContentType="application/xml"/>'
    '<Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>'
    '</Types>')
_DOCX_RELS = (
    '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\r\n'
    '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
    '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/>'
    '</Relationships>')
_DOCX_DOC_HEAD = (
    '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\r\n'
    '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
    '<w:body>')
_DOCX_DOC_TAIL = ('<w:sectPr><w:pgSz w:w="11906" w:h="16838"/></w:sectPr>'
                  '</w:body></w:document>')


_XML_ILLEGAL = re.compile("[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")


def _docx_paragraph(line):
    from xml.sax.saxutils import escape
    # XML 1.0 只认 \t \n \r 三控制字符；\x1a 等 DOS 残留畅通到此处会产出
    # Word 拒开的损坏文件（escape 只管 & < >，不管字符合法性）——剥除
    line = _XML_ILLEGAL.sub("", line)
    if not line:
        return "<w:p/>"
    return ('<w:p><w:r><w:t xml:space="preserve">%s</w:t></w:r></w:p>'
            % escape(line))


def _scan_doc_paragraphs(xml):
    """线性扫描 document.xml，按嵌套深度记录每个 <w:p>…</w:p> 块的字节跨度。

    返回 [(start, end)]（1-based 半开区间按 python 切片习惯 = xml[start:end]）。
    手写深度扫描而非正则 findall：<w:p> 可嵌套于表格单元格与文本框
    （w:txbxContent），非贪婪正则会把外层段落截断到内层闭合标签——深度计数
    一次线性扫描天然正确。<w:p/> 自闭合段落按零长度正文处理。"""
    blocks = []
    depth = 0
    start = None
    for m in re.finditer(r"<(/?)w:p(?=[\s>/])[^>]*?(/>|>)", xml):
        closing, selfclose = m.group(1) == "/", m.group(2) == "/>"
        if selfclose and not closing:
            if depth == 0:
                blocks.append((m.start(), m.end()))
            continue
        if not closing:
            if depth == 0:
                start = m.start()
            depth += 1
        else:
            depth -= 1
            if depth == 0 and start is not None:
                blocks.append((start, m.end()))
                start = None
    return blocks


def _docx_para_text(para_xml):
    """单段纯文本（与 _extract_docx 同语义）：剥域代码/删除文本，w:br/w:cr→
    换行、w:tab→制表，剥标签后还原实体。"""
    import html as _html
    s = re.sub(r"<w:instrText\b.*?</w:instrText>", "", para_xml, flags=re.S)
    s = re.sub(r"<w:delText\b.*?</w:delText>", "", s, flags=re.S)
    s = re.sub(r"<w:br\b[^>]*/?>|<w:cr\b[^>]*/?>", "\n", s)
    s = re.sub(r"<w:tab\b[^>]*/?>", "\t", s)
    return _html.unescape(re.sub(r"<[^>]+>", "", s))


def _docx_rewrite_preserving(text, src_path, path):
    """布局保全回写（v5.51.0，纯标准库字符串手术）：

    以原 .docx 为容器，逐段落把新文本行替换进对应 <w:p> 块——表格/图片/
    样式/编号等全部 zip 成员**按字节原样保留**（document.xml 只做段内手术，
    其余部件一个字节都不碰）。对齐契约=行数守恒：新文本行数必须等于原文
    抽取行数（extractor 语义：w:p→换行、段内 w:br→换行），否则抛 ValueError
    由调用方回退最小重建模式（诚实边界：结构变动稿不假承诺）。

    段内替换规则：保留 pPr（段落属性）与首个 run 的 rPr（字体），正文统一
    重写为单 run（多行用 <w:br/> 连接）；空段落映射到空行时保持空段。
    """
    import zipfile, html as _html
    from xml.sax.saxutils import escape
    with zipfile.ZipFile(src_path) as z:
        xml = z.read("word/document.xml").decode("utf-8", errors="replace")
    blocks = _scan_doc_paragraphs(xml)
    old_lines = []
    para_of_line = []  # 行号 → (块序号, 块内行序号)
    for bi, (s, e) in enumerate(blocks):
        plines = _docx_para_text(xml[s:e]).split("\n")
        for li, ln in enumerate(plines):
            old_lines.append(ln)
            para_of_line.append((bi, li))
    new_lines = text.split("\n")
    if new_lines and new_lines[-1] == "" and text.endswith("\n"):
        new_lines = new_lines[:-1]  # 抽取器尾换行伪影（_docx_text_from_xml 恒补 \n）
    # 对齐口径强校验：块分解必须与抽取器分解逐行一致（防压缩/边界伪影错位——
    # 一旦错位，新文本行会落进错误的段落，图片/表格内容会被误改）
    if "\n".join(old_lines).strip() != _docx_text_from_xml(xml).strip() \
            or len(new_lines) != len(old_lines):
        raise ValueError(
            "行数不守恒或与抽取口径不一致（原文 %d 行 / 新文 %d 行）——段落结构有变动，"
            "布局保全模式不适用" % (len(old_lines), len(new_lines)))
    # 按块聚合新行（同块多行=段内软换行）
    from collections import defaultdict
    new_by_block = defaultdict(list)
    for (bi, li), nl in zip(para_of_line, new_lines):
        if len(new_by_block[bi]) != li:
            raise ValueError("段落行映射错位——原文抽取与块扫描不一致")
        new_by_block[bi].append(nl)

    def _build_para(para_xml, lines):
        nl = _XML_ILLEGAL.sub("", "\n".join(lines))
        # run 开标签用 (?=[\s>/]) 界定：与 <w:rPr>/<w:rFonts> 等 w:r 前缀Tag 区分
        _RUN_RX = re.compile(r"<w:r(?=[\s>/])")
        if re.search(r"<w:(drawing|pict|object)\b", para_xml):
            # 图形承载段永不改写（图片/形状安全）：新行必须与原文同为空行，
            # 否则视为错位，整体回退
            if nl.strip():
                raise ValueError("图形承载段收到了非空新文本——对齐错位，回退")
            return para_xml
        if para_xml.endswith("/>"):
            # 自闭合空段 <w:p/>：保持空段；有新文本则展开为完整段落
            if not nl.strip():
                return para_xml
            return (para_xml[:-2] + ">" + "<w:r><w:t xml:space=\"preserve\">%s</w:t></w:r>"
                    "</w:p>" % escape(nl))
        if not nl.strip():
            # 空段：保留头部（pPr 等），清空正文 run（空行占位语义不变）
            m0 = _RUN_RX.search(para_xml)
            return para_xml[:m0.start()] + "</w:p>" if m0 else para_xml
        m_rpr = re.search(r"<w:r(?=[\s>/])[^>]*>(<w:rPr>.*?</w:rPr>)?", para_xml, re.S)
        rpr = m_rpr.group(1) or "" if m_rpr else ""
        parts = []
        for k, seg in enumerate(nl.split("\n")):
            if k:
                parts.append("<w:br/>")
            parts.append('<w:t xml:space="preserve">%s</w:t>' % escape(seg))
        run = "<w:r>%s%s</w:r>" % (rpr, "".join(parts))
        m0 = _RUN_RX.search(para_xml)
        if m0:
            # 保留段头（w:p 开标签+pPr+书签等），首个 run 起全部替换
            return para_xml[:m0.start()] + run + "</w:p>"
        return para_xml[:-6] + run + "</w:p>" if para_xml.endswith("</w:p>") else para_xml + run

    out = []
    last = 0
    for bi, (s, e) in enumerate(blocks):
        out.append(xml[last:s])
        out.append(_build_para(xml[s:e], new_by_block.get(bi, [""])))
        last = e
    out.append(xml[last:])
    new_xml = "".join(out)

    # 容器复用：除 document.xml 外全部成员按原压缩形态复制
    import shutil
    tmp = path + ".tmp_docx"
    with zipfile.ZipFile(src_path) as zin, \
         zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as zout:
        for item in zin.infolist():
            data = zin.read(item.filename)
            if item.filename == "word/document.xml":
                data = new_xml.encode("utf-8")
            zout.writestr(item, data)
    shutil.move(tmp, path)
    return path


def write_docx(text, path, src_path=None):
    """把纯文本写回 .docx（v4.4.0 最小 OOXML；v5.51.0 布局保全模式）。

    src_path 提供原 .docx 且**行数守恒**时走布局保全回写（表格/图片/样式
    字节级保留）；行数不守恒（段落结构变动）自动回退最小重建并打印说明——
    诚实边界：重建模式不保留表格图片，复杂格式稿件请人工合并或用 .txt。
    输出与输入同一文件时拒绝（docx 原地覆写=不可逆销毁原排版）。"""
    if not text or not text.strip():
        fail("输出内容为空——不生成空 .docx",
             hint="确认输入文件有正文；或改用 .txt 输出")
    if src_path and os.path.abspath(path) == os.path.abspath(src_path):
        fail("输出路径与输入文件相同（%s）——回写会不可逆覆盖原稿"
             % path,
             hint="换一个输出文件名；保留原稿才能按边界说明人工合并复杂格式")
    if src_path and src_path.lower().endswith(".docx") and os.path.exists(src_path):
        import zipfile as _zf
        try:
            _docx_rewrite_preserving(text, src_path, path)
            print("[docx] 布局保全回写完成（表格/图片/样式按原文档保留；行数守恒对齐）",
                  file=sys.stderr)
            return path
        except ValueError as e:
            print("[docx] %s——回退最小重建模式（表格/图片不保留，复杂格式请人工合并）"
                  % e, file=sys.stderr)
        except (_zf.BadZipFile, KeyError, RuntimeError, OSError) as e:
            print("[docx] 原文档无法作容器（%s）——回退最小重建模式" % e, file=sys.stderr)
    import zipfile
    body = (_DOCX_DOC_HEAD
            + "".join(_docx_paragraph(ln) for ln in text.splitlines())
            + _DOCX_DOC_TAIL)
    if len(body) > 18 * 1024 * 1024:
        print("[提示] .docx 正文解压后约 %dMB，超过读取端 20MB 守卫的余量——"
              "该产物可能无法用本工具回读；大稿件建议改用 .txt 输出"
              % (len(body) // (1024 * 1024)), file=sys.stderr)
    import zipfile
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml", _DOCX_CT)
        z.writestr("_rels/.rels", _DOCX_RELS)
        z.writestr("word/document.xml", body)
    return path


def write_output(text, path, src_path=None):
    """改稿落盘分发（v4.4.0）：路径以 .docx 结尾→write_docx；否则 UTF-8 文本。
    pipeline/transform/compare 的 -o 共用——Word 工作流闭环只需换输出后缀。"""
    if path.lower().endswith(".docx"):
        return write_docx(text, path, src_path=src_path)
    with open(path, "w", encoding="utf-8", newline="") as f:
        f.write(text)
    return path


# 修订建议工作单：把诊断升级为可执行的结构化建议（工具不代写，诚信位置不变）
_ADVICE = {
    "zh_jargon": ("黑话替换", "按词表建议替换；句子塌了就重写整句（指南第 2 步）"),
    "zh_eightleg": ("模板结构", "删仪式感开场/拆投票式列举（指南第 1 步）"),
    "zh_trans": ("翻译腔", "改为直接陈述（指南第 1/5 步）"),
    "zh_jargon_struct": ("空泛排比", "拆成散句或单点讲透；有信息增量的递进不必拆（指南第 3 步）"),
    "zh_punct": ("标点", "半角→全角（transform.py 可自动处理）"),
    "en_vocab": ("AI 高频词", "换更小的词；句子塌了就重写（EN 指南第 1 步）"),
    "en_inflation": ("意义拔高", "删除框架，直接说事实（EN 指南第 2 步）"),
    "en_copula": ("系动词回避", "改回 is/are 直接陈述（EN 指南第 1 步）"),
    "en_promo": ("宣传腔", "删营销形容词，给可核对的事实（EN 指南第 2 步）"),
    "en_vague": ("模糊归因", "给出处、引用或删除该说法（EN 指南第 5 步）"),
    "en_ing": ("-ing 尾挂", "改成独立句或删除（EN 指南第 4 步）"),
    "en_para": ("负向平行句", "拆成两个平铺陈述（EN 指南第 3 步）"),
    "en_chal": ("挑战/展望公式段", "删公式，写具体判断（EN 指南第 7 步）"),
    "en_filler": ("填充短语", "transform.py 可自动处理大部分"),
    "en_opening": ("套路开场", "删仪式感开场句，直接进入论点；万能框架换成具体陈述（EN 指南第 1/2 步）"),
    "en_hedge": ("结构性对冲", "删「It is important to note that」类框架，让主张自己站住；动词短语换直述动词（EN 指南第 2/5 步）"),
    "en_symmetry": ("三连同构", "三连并列拆成两点或换长度不一的散句；镜像收尾改为具体结论（EN 指南第 3 步）"),
    "en_dash": ("em-dash 过载", "大部分破折号改逗号/括号/分号；全文留一两处最有力的（transform -a 可降噪）"),
    "en_paraopen": ("段落开头均匀化", "框架化副词开头的段落过多——部分段落直接以内容起句，让节奏错落（EN 指南第 4 步）"),
    "zh_dash": ("「——」滥用", "句间连接改句号/分号；解释性插入全文留一两处最有力的即可"),
    "zh_paraopen": ("段落开头公式化", "「随着…的发展」类开场段落过多——部分段落直接以内容起句；段落衔接靠逻辑不靠套语（指南第 1/4 步）"),
    "markdown": ("Markdown 残留", "transform.py 可自动处理"),
}


def build_suggestions(orig, r, guide):
    """诊断 → 结构化修订工作单（markdown 字符串）。"""
    lines = ["# 修订建议工作单（paper-rewriter v%s）" % __version__, "",
             "> 本单只给建议、不代改原文；逐条采纳后务必跑 `verify.py` 守卫完整性，"
             "再跑 `compare.py` 复核。完整方法论见 `%s`。" % guide, ""]
    lines.append("模式: %s | 语言: %s | 特征分: %d [%s]%s" % (
        r.get("profile"), r.get("lang"), r["score"], r["level"],
        "  ⚠ 含模型残留，先跑 transform.py 清理" if r["critical_hit"] else ""))
    lines.append("")
    if not r["categories"]:
        lines.append("未发现明显特征。")
        lines.append("")
    idx = 0
    for cid, c in sorted(r["categories"].items(),
                         key=lambda kv: -kv[1]["count"] * kv[1]["weight"]):
        title, advice = _ADVICE.get(cid, (c["label"], "按指南相应章节处理"))
        idx += 1
        lines.append("## %d. %s（%d 处）" % (idx, title, c["count"]))
        lines.append("处理原则: %s" % advice)
        for smp in c["samples"][:5]:
            lines.append("- %s" % smp)
        lines.append("")
    st = r.get("stats") or {}
    cv = st.get("burstiness_cv")
    if cv is not None:
        lines.append("## 节奏提示")
        lines.append("- 句长变异系数 %.2f%s；连续长句后刻意插短句，段落长短错开。"
                     % (cv, "（偏均匀）" if cv < 0.45 else "（自然区间）"))
        lines.append("")
    lines.append("---")
    lines.append("诚实口径: 本工作单基于本地启发式风格诊断，不构成对任何外部评审结果的承诺。")
    return "\n".join(lines)


# v5.30.0 模块化一期：词表加载层拆至 patterns_loader（行为等价；api 契约不变）
import patterns_loader as _patterns_loader

_PATTERN_CACHE = _patterns_loader._PATTERN_CACHE  # 同一缓存对象（共享视图）


def _load_user_guards():
    return _patterns_loader.load_user_guards()


# ── 扫描引擎（v5.50.0 拆分一期：实现移 scanner.py，此处薄再导出——api 契约零变化）──
from scanner import (scan, scan_md, scan_sections, scan_chunked, _structural_stats,
                     split_sentences, count_units, cjk_ratio, detect_language,
                     guard_hit, detect_sections, chunk_text, strip_markdown,
                     verdict_exit_code, AUTO_FIXABLE, SCAN_TIME_BUDGET,
                     LEVEL_MID_THRESHOLD, LEVEL_HIGH_THRESHOLD, LEVEL_MAX_THRESHOLD,
                     VERDICT_WORK_THRESHOLD, _score, _LANG_K,
                     _chunk_spans, _merge_cat_counts)

def clear_pattern_cache():
    """清空模式缓存（learn_guards.py 同进程测试新守卫时用）。委托 loader 单例。"""
    _patterns_loader.clear_pattern_cache()


def load_patterns(lang, extra=None):
    """见 patterns_loader.load_patterns（行为等价薄包装——api.md 契约保持）。"""
    return _patterns_loader.load_patterns(lang, extra=extra)


# ── 密度信号阈值单一真源（v5.9.0 常量化：calibrate.py 与 scan 共用此表，
# 校准报告的阈值即运行时阈值——不存在第二处字面量）──
# v5.31.0 重构二期：密度阈值表拆至 density.py（纯数据单一真源；
# 本模块与 calibrate 共同 import 同一对象——口径与引用零变化）
from density import DENSITY_THRESHOLDS


def build_hints(text, r, profile="academic"):
    """处置建议引擎（v2.4.0，errorHandling 处方）：按本次扫描结果给 1-3 条
    「下一步怎么做」的具体建议（至多 4 条）——每条都指向本工具箱内的可执行命令。

    只做提示（报告尾部「处置提示」+ JSON hints 字段），不改变任何判定。"""
    hints = []
    if r.get("critical_hit"):
        hints.append("命中模型残留硬特征——先跑 transform.py <文件> -o 清理稿.txt，再复核清理稿")
    if (r.get("categories", {}).get("zh_eightleg", {}).get("count", 0) > 0
            and len(hints) < 4):
        hints.append("命中句首八股——加 --deep 可确定性删除句首套话/合并「不仅…而且」"
                     "（零信息损失，操作进 --track 可审计）")
    if r.get("score", 0) >= LEVEL_MID_THRESHOLD:
        hints.append("深改排序：python scripts/plan.py <文件> -o plan.md 生成句级优先级计划（先改贡献最大的句子）")
    guards = r.get("guards_applied") or []
    if guards:
        hints.append("守卫已豁免正当用法 %d 处；若仍有领域术语误报：learn_guards.py from-text 术语 样本.txt 固化守卫（升级不丢）" % len(guards))
    if profile == "academic" and not r.get("chunked") \
            and r.get("score", 0) >= LEVEL_MID_THRESHOLD:
        kinds = {k for k, _, _ in detect_sections(text)}
        soft = sum(c["count"] for cid, c in r.get("categories", {}).items()
                   if cid in ("zh_punct", "markdown", "zh_trans"))
        hard = sum(c["count"] for cid, c in r.get("categories", {}).items()
                   if cid in ("zh_eightleg", "zh_jargon", "zh_jargon_struct", "en_vocab"))
        if kinds == {"body"} and soft > hard:
            hints.append("未识别到论文章节且特征以标点/翻译腔为主——非论文文体（博客/公文/通知）可加 --profile general 降权八股/翻译腔信号（半角标点/排版残留请先 transform.py 清理）")
    return hints


class CliError(Exception):
    """CLI 用户错误（v2.5.0 集中异常层）：msg 主信息 + hint 处置建议。

    各 CLI 把「错误 + 怎么办」分两行用中文说清（面向非技术用户），
    由 cli_entry 统一输出并 exit 2。程序内部逻辑 bug 不用此类
    （让它带 traceback 冒出来，宁可吵不可吞）。"""

    def __init__(self, msg, hint=""):
        super().__init__(msg)
        self.hint = hint


def fail(msg, hint=""):
    """抛 CliError 的快捷方式：fail("输入为空", hint="请传入 .txt/.md/.docx 文件")"""
    raise CliError(msg, hint)


# ---------------------------------------------------------------------------
# 批量断点续传（v3.7.0，stability 处方——反馈缺口「缺少断点续传」）：
# --batch 每处理完一个文件就把该文件的结果原子落进 <目录>/.pr_batch_state.json，
# 中断（Ctrl+C/断电/超时）后用 --resume 重跑：已完成且文件未变的直接复用，
# 失败与变更过的自动重跑。detect/pipeline 两个 CLI 共用本节实现；
# 状态文件写失败只降级提示、绝不拖主流程（辅助产物纪律）。
# ---------------------------------------------------------------------------
BATCH_STATE_NAME = ".pr_batch_state.json"


def batch_state_path(root):
    return os.path.join(root, BATCH_STATE_NAME)


def batch_state_fingerprint(fp):
    """文件指纹 [size, mtime]：resume 时用它判断「文件是否还是上次那个」。
    拿不到 stat 返回 None（调用方视为未完成，重跑）。"""
    try:
        st = os.stat(fp)
        # mtime_ns（v3.7.0 审计 P1）：秒级 mtime + 同尺寸改写会误复用——
        # 纳秒粒度把同秒窗口关掉
        return [st.st_size, st.st_mtime_ns]
    except OSError:
        return None


def batch_state_load(root):
    """读状态文件。结构 = {"kinds": {kind: {"files": {fn: 记录}}}}——
    detect/pipeline 各占一个 kind 分区，互不覆盖（v3.7.0）。
    旧扁平结构或损坏文件一律按空白处理。"""
    try:
        with open(batch_state_path(root), "r", encoding="utf-8") as f:
            st = json.load(f)
        if isinstance(st, dict) and isinstance(st.get("kinds"), dict):
            return st
    except (OSError, ValueError):
        pass
    return {"kinds": {}}


def batch_state_save(root, state):
    tmp = batch_state_path(root) + ".tmp"
    try:
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(state, f, ensure_ascii=False)
        os.replace(tmp, batch_state_path(root))
        return True
    except OSError:
        return False


def batch_resume_prepare(root, resume, kind="", row_len=None):
    """进入批量循环前调用：返回 (done_map, state)。

    done_map = {fn: row}——仅当 resume=True 且本 kind 分区内记录为 done 且
    指纹与当前文件一致才收录。kind 分区（v3.7.0 机制）：detect 与 pipeline
    行结构不同（detect=[fn,int,str,bool,str] / pipeline=[fn,str×4]），共用
    单一分区会跨 CLI 复用错误 schema；分区后各 CLI 只重置/读写自己的分区，
    交叉运行互不覆盖进度。row_len 双保险校验行长度。"""
    state = batch_state_load(root)
    own = state["kinds"].get(kind)
    if not isinstance(own, dict) or not isinstance(own.get("files"), dict):
        own = {"files": {}}
    if not resume:
        own = {"files": {}}          # 非续传：只重置本 kind 分区，不动别的 CLI
    state["kinds"][kind] = own
    done = {}
    if resume:
        for fn, rec in own["files"].items():
            fp = os.path.join(root, fn)
            if (isinstance(rec, dict) and rec.get("status") == "done"
                    and isinstance(rec.get("row"), list)
                    and (row_len is None or len(rec["row"]) == row_len)
                    and os.path.isfile(fp)
                    and batch_state_fingerprint(fp) == rec.get("fp")):
                done[fn] = rec["row"]
    return done, state


def batch_state_store(state, root, fn, fp, status, row, kind=""):
    """把单文件结果写进本 kind 分区并整文件原子落盘——每文件一次，
    中断最多丢当前文件。返回落盘是否成功（失败仅提示，不抛异常）。

    并发隔离（v4.0.0：批量并发场景此前无隔离，本版起并发文件互不串写）：
    写入前在文件锁（.pr_batch_state.json.lock，flock 独占）内重读最新状态并
    合并本条记录——两个批处理进程跑同一目录不再互相覆盖对方的进度
    （先前是各自内存快照整文件回写，后写者抹掉先写者）。Windows 无
    fcntl 时退化为无锁（单用户场景可接受，行为同 v3.x）。"""
    try:
        import fcntl
    except ImportError:
        fcntl = None
    record = {
        "status": status,
        "fp": batch_state_fingerprint(fp),
        "row": list(row),
        "ts": int(time.time()),
        "tool": "paper-rewriter %s" % __version__}
    lock_path = batch_state_path(root) + ".lock"
    try:
        if fcntl is not None:
            lf = open(lock_path, "w")
            try:
                fcntl.flock(lf, fcntl.LOCK_EX)
                fresh = batch_state_load(root)
                fresh.setdefault("kinds", {}).setdefault(
                    kind, {"files": {}}).setdefault("files", {})[fn] = record
                ok = batch_state_save(root, fresh)
            finally:
                fcntl.flock(lf, fcntl.LOCK_UN)
                lf.close()
            return ok
    except OSError:
        pass  # 锁失败退化：无锁直写（同 v3.x 行为）
    own = state["kinds"].setdefault(kind, {"files": {}})
    own.setdefault("files", {})[fn] = record
    return batch_state_save(root, state)


# ---------------------------------------------------------------------------
# 风格画像（v2.6.0 stylecheck.py 的引擎）：style_guide 七步法的量化自查。
# 阈值用 dev 仓库四语料校准（AI 语料 vs 人写语料的实测分离度见 tests/v260）：
#   黑话密度（每千字）：人写 0.0 / AI 17-37 → <=0.5 自然，>3 偏机器
#   句长 CV：与 _score 的 burstiness 同源（<0.30 偏机器，>0.45 自然）
#   开场词占比/连续同开场：句数>=8 才判（短文本统计无意义）
# 阈值只做「观察提示」不改评分——分数仍归 scan，画像归指南执行验收。
# ---------------------------------------------------------------------------
STYLE_BANDS = {
    # 句长带集中度（v2.8.0 统计通道实验定案：373 文件实测分离度最强；
    # 规整文体——文献摘要等——也会偏高，文案必须带此限定）
    "band_conc": [(0.55, "自然"), (0.65, "观察")],   # >0.65 偏机器
    "jargon_1k": [(0.5, "自然"), (3.0, "观察")],      # >3.0 偏机器
    # sent_cv 是「越小越机器」的反向指标：<=0.30 偏机器，(0.30,0.45] 观察，>0.45 自然
    "sent_cv": [(0.30, "偏机器"), (0.45, "观察"), (float("inf"), "自然")],
    "opener_top": [(0.15, "自然"), (0.25, "观察")],   # >0.25 偏机器
    "opener_streak": [(2, "自然"), (3, "观察")],      # >=3 偏机器
}


def _band(name, value):
    for threshold, label in STYLE_BANDS[name]:
        if value <= threshold:
            return label
    return "偏机器"


def style_profile(text):
    """风格画像（v2.6.0）：段落级量化指标 + 逐项档位 + 指南锚点。

    返回 dict：
    {
      "n_paras", "n_sents",
      "global": {metric: {"value":…, "band":…}},
      "paras": [{"idx", "chars", "sents", "jargon_hits", "worst_sample"}…],
      "worst_paras": [段号…]  按黑话命中降序前 3，
      "advice": [指南锚点…]
    }
    口径：画像只做「验收放大镜」（哪个段落、哪类特征还剩多少），不改评分；
    阈值带出自 dev 仓库四语料校准，短文本（<8 句）的多样性指标不判档。
    """
    r = scan(text)
    jargon_ids = ("zh_jargon", "zh_eightleg", "zh_jargon_struct",
                  "en_vocab", "en_opening")
    jargon_total = sum(r["categories"].get(k, {}).get("count", 0) for k in jargon_ids)
    sents = [s for s in split_sentences(text) if len(s.strip()) >= 2]
    lens = [len(s) for s in sents]
    mean = sum(lens) / max(1, len(lens))
    var = sum((x - mean) ** 2 for x in lens) / max(1, len(lens))
    sent_cv = (var ** 0.5) / mean if mean else 0.0
    openers = [s.strip()[:2] for s in sents]
    from collections import Counter as _C
    c = _C(openers)
    top_ratio = (c.most_common(1)[0][1] / len(openers)) if openers else 0.0
    streak = best = 1 if openers else 0
    for i in range(1, len(openers)):
        streak = streak + 1 if openers[i] == openers[i - 1] else 1
        best = max(best, streak)
    enough = len(sents) >= 8

    # 段落级黑话定位（复用一次逐段 scan 的类别样本）
    paras_out = []
    paras = [p for p in re.split(r"\n\s*\n", text) if p.strip()]
    for i, para in enumerate(paras, 1):
        pr = scan(para)
        hits = sum(pr["categories"].get(k, {}).get("count", 0) for k in jargon_ids)
        worst = ""
        for k in jargon_ids:
            smp = pr["categories"].get(k, {}).get("samples") or []
            if smp:
                worst = smp[0]
                break
        paras_out.append({"idx": i, "chars": len(para.strip()),
                          "sents": len([s for s in split_sentences(para) if s.strip()]),
                          "jargon_hits": hits, "worst_sample": worst[:40]})

    band_med = sorted(lens)[len(lens) // 2] if lens else 0
    band_conc = ((sum(1 for x in lens if abs(x - band_med) <= 0.3 * band_med) / len(lens))
                 if (lens and band_med) else 0.0)

    def g(name, value, judge=True):
        return {"value": value, "band": _band(name, value) if judge else "—（样本不足）"}

    gp = {
        "jargon_1k": g("jargon_1k", round(jargon_total / max(1, len(text)) * 1000, 2)),
        # sent_cv 与 _structural_stats 同口径：n>=8 才判
        "sent_cv": g("sent_cv", round(sent_cv, 3), judge=enough),
        "band_conc": g("band_conc", round(band_conc, 3), judge=enough),
        "opener_top": g("opener_top", round(top_ratio, 3), judge=enough),
        "opener_streak": g("opener_streak", best, judge=enough),
    }
    worst_paras = [p["idx"] for p in sorted(paras_out, key=lambda x: -x["jargon_hits"])
                   if p["jargon_hits"] > 0][:3]
    advice = []
    if gp["jargon_1k"]["band"] != "自然":
        advice.append("黑话/八股残留：指南第 1-2 步（黑话替换 + 骨架模板删除）；"
                      "重点段落 %s" % (worst_paras or "—"))
    if gp["sent_cv"]["band"] == "偏机器":
        advice.append("句长过于均匀：指南第 4 步（节奏）——长句后刻意插短句")
    if enough and gp["opener_top"]["band"] == "偏机器":
        advice.append("句首开场词高度重复：指南第 1 步（拆仪式感开场/换开场方式）")
    advice.append("深改后验收闭环：stylecheck.py 改前 改后 --compare 看画像差值；"
                  "改稿过 verify.py 守卫后重跑本命令确认档位回落")
    # v3.1.0 统计面板（信息性扩展，不判档、不改评分、不进 advice）：
    # TTR/虚词比例/句长分位——把 v2.8.0 统计通道实验的口径开放给自查。
    zh_chars = re.findall(r"[\u4e00-\u9fff]", text)
    en_words = [w.lower() for w in re.findall(r"[A-Za-z]+", text)]
    _ZH_FUNC = set("的了着呢吗吧啊呀哦嘛么之乎者与其并且但是然而因为所以如果虽然"
                   "因此于是还也都就很便才又再通过进行对于作为由于")
    _EN_FUNC = set(("the of and to a in is are was were be been that this it as "
                    "for with on at by from not or an we their such can may").split())
    ttr_zh = (len(set(zh_chars)) / len(zh_chars)) if zh_chars else None
    ttr_en = (len(set(en_words)) / len(en_words)) if en_words else None
    func_zh = (sum(1 for c in zh_chars if c in _ZH_FUNC) / len(zh_chars)) if zh_chars else None
    func_en = (sum(1 for w in en_words if w in _EN_FUNC) / len(en_words)) if en_words else None
    qs = {}
    if lens:
        sl = sorted(lens)
        def _p(q):
            i = min(len(sl) - 1, max(0, int(round(q * (len(sl) - 1)))))
            return sl[i]
        qs = {"p25": _p(0.25), "p50": _p(0.50), "p75": _p(0.75), "p90": _p(0.90)}
    stats_panel = {
        "ttr_zh": round(ttr_zh, 3) if ttr_zh is not None else None,
        "ttr_en": round(ttr_en, 3) if ttr_en is not None else None,
        "func_ratio_zh": round(func_zh, 3) if func_zh is not None else None,
        "func_ratio_en": round(func_en, 3) if func_en is not None else None,
        "sent_len_quantiles": qs,
        "note": "统计面板为信息性口径（v2.8.0 统计通道实验延伸），不判档不改评分，"
                "更不是检测结论；TTR=字符/词汇丰富度；虚词比例为字符级近似口径"
                "（多字虚词按字计入，比例系统性偏高，只看前后趋势别看单值）；"
                "常见学术散文参考带：ttr_zh 约 0.35-0.65、func_ratio_zh 约 0.12-0.22；"
                "用 stylecheck --compare 看两侧差值最直观",
    }

    return {"n_paras": len(paras_out), "n_sents": len(sents),
            "global": gp, "paras": paras_out,
            "worst_paras": worst_paras, "advice": advice,
            "stats": stats_panel}


# 未受限贪婪量词构型（v2.6.0 audit_patterns 检测器；正负对照见 tests/v260）：
# 通配上的贪婪量词且未惰性化。[^^n^^r] 分支用双反斜杠匹配模式文本里的
# 字面 backslash-n/backslash-r 两字符序列（单反斜杠会编译成真实控制字符）。
_RISKY_QUANT = re.compile(r"(?:\.[*+]|\[\\s\\S\][*+]|\[\^\\n\\r\][*+])(?![?])")

def audit_patterns(verbose=False):
    r"""词表模式审计（v2.6.0，errorHandling 处方「灾难性回溯显式兜底」）。

    逐条检查 patterns_*.json 全部正则中的未受限量化符——`.*`/`.+`/`[\s\S]*`
    这类作用于通配的贪婪量词（无 `?` 惰性化）是灾难性回溯的典型构型；
    本词表的设计规范是有界量词（如 `.{0,200}?`），审计是防未来新增模式
    踩线的机制网。返回 (总数, 告警列表)；有告警即 stderr 提示，
    verbose=True 时逐条列出。供测试与发布链调用。"""
    total, warns = 0, []
    risky = _RISKY_QUANT
    for lang in ("zh", "en"):
        pats = load_patterns(lang)
        for key in ("model_artifacts", "chatbot_artifacts", "knowledge_cutoff",
                    "regex_signals"):
            for item in (pats.get(key) or []):
                total += 1
                pat = item.get("pattern", "")
                if risky.search(pat):
                    warns.append("%s/%s: %s" % (lang, key, pat[:60]))
        for entry in (pats.get("vocabulary") or []):
            total += 1  # 词表项是字面量+\b，无回溯面
    if warns:
        sys.stderr.write("警告: %d 条模式含未受限贪婪量词，存在回溯风险：\n" % len(warns))
        for w in (warns if verbose else warns[:3]):
            sys.stderr.write("  %s\n" % w)
    return total, warns


def cli_entry(main_fn):
    """集中式 CLI 入口（v2.5.0）：UTF-8 输出 + 统一异常 → 两行中文 + exit 2。

    SystemExit 原样穿透——各脚本语义化退出码（verify 0/1/2、--exit-verdict）
    不受影响。所有 scripts/*.py 的 __main__ 块统一为 hxt_core.cli_entry(main)。
    """
    import sys as _s
    try:
        try:
            _s.stdout.reconfigure(encoding="utf-8")
        except Exception:
            pass
        main_fn()
    except SystemExit:
        raise
    except CliError as e:
        print("错误: %s" % e, file=_s.stderr)
        if e.hint:
            print("处置建议: %s" % e.hint, file=_s.stderr)
        _s.exit(2)
    except ValueError as e:
        # 引擎层参数/编码类错误（消息本身已中文并多自带处置建议）
        print("错误: %s" % e, file=_s.stderr)
        _s.exit(2)
    except OSError as e:
        print("错误: 文件/系统操作失败——%s" % e, file=_s.stderr)
        print("处置建议: 检查文件路径与权限；路径含空格请加引号；"
              "Windows 路径分隔符用 \\ 或 /", file=_s.stderr)
        _s.exit(2)
    except KeyboardInterrupt:
        print("已中断（Ctrl+C）", file=_s.stderr)
        _s.exit(130)


def build_review_md(text, scan_result, verify_result=None, source=""):
    """转发到 reporter.build_review_md（审稿报告 markdown 生成器）。"""
    from reporter import build_review_md as _gen
    return _gen(text, scan_result, verify_result, source)
