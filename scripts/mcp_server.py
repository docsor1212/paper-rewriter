# -*- coding: utf-8 -*-
"""mcp_server — MCP 互操作服务器（v5.53.0，stdio JSON-RPC 2.0，纯标准库）。

把 paper-rewriter 的四件核心能力暴露为 MCP tools，供任意 MCP 客户端
（agent/IDE/流水线）进程内调用；与本包 CLI（cli_manifest.json）同一引擎、
同一口径——互操作清单的双入口。

协议形态：换行分隔 JSON-RPC 2.0（stdio transport）。
  initialize / notifications/initialized / tools/list / tools/call / ping
零网络零依赖：仅 stdio；工具入参全部走文本内联（无文件系统读写面）。

用法：
  echo '{"jsonrpc":"2.0","id":1,"method":"initialize","params":{}}' | \\
      python scripts/mcp_server.py
  # 常驻由 MCP 客户端拉起（stdio 双向），退出=stdin EOF
"""
import json
import os
import sys

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import hxt_core
import voice as _voice
import transform as _transform
import verify as _verify

PROTOCOL_VERSION = "2025-06-18"
SERVER_INFO = {"name": "paper-rewriter", "version": hxt_core.__version__}

# ── 工具实现（入参=文本内联；出参=结构化 JSON 串）──

def _tool_detect(text, lang=None, profile="academic"):
    hxt_core.clear_pattern_cache()
    r = hxt_core.scan(text, lang=lang, profile=profile, source_ext=".txt")
    cats = sorted(r["categories"].items(),
                  key=lambda kv: -kv[1]["count"] * kv[1]["weight"])
    return {
        "score": r["score"], "level": r["level"], "lang": r["lang"],
        "critical_hit": r.get("critical_hit", False),
        "categories": [{"id": k, "label": v["label"], "count": v["count"]}
                       for k, v in cats[:8]],
        "suggestions": r.get("suggestions", [])[:10],
        "notes": (r.get("stats") or {}).get("notes", [])[:5],
        "honest_note": "本地启发式风格诊断，非任何外部检测分数",
    }


def _tool_transform(text, deep=False, aggressive=False):
    fixes = _transform.load_fixes(None, aggressive)
    out, _applied = _transform.apply_auto_fixes(text, fixes)  # 返回 (text, applied)
    out, _q = _transform.normalize_quotes(out)  # 返回 (text, 引号改写数)
    out, _n = _transform.normalize_sentence_case(out)  # 返回 (text, 改写数)
    if deep:
        out, _ops, _cs = _transform.deep_polish_ex(out)  # 返回 (text, ops, changed_sents)
    hxt_core.clear_pattern_cache()
    r0 = hxt_core.scan(text, source_ext=".txt")
    r1 = hxt_core.scan(out, source_ext=".txt")
    return {"transformed": out,
            "score": "%d → %d" % (r0["score"], r1["score"]),
            "honest_note": "机械清理层产物；深度改写由 agent 按指南执行"}


def _tool_verify(original, revised):
    v = _verify.verify(original, revised)
    return {"ok": bool(v.get("ok")),
            "violations": v.get("violations", [])[:10],
            "warnings": v.get("warnings", [])[:10],
            "honest_note": "完整性守卫 FAIL 时修的是改稿不是守卫"}


def _tool_compare(original, revised):
    hxt_core.clear_pattern_cache()
    ro = hxt_core.scan(original, source_ext=".txt")
    rn = hxt_core.scan(revised, source_ext=".txt")
    vr = _verify.verify(original, revised)
    v = _voice.voice_retention(original, revised)
    return {"score": "%d → %d (%+d)" % (ro["score"], rn["score"],
                                        rn["score"] - ro["score"]),
            "integrity_ok": bool(vr.get("ok")),
            "voice_retention": {"grade": v.get("grade"), "note": v.get("note", "")},
            "honest_note": "分数降了声音也要还在——三指标判级见 stylecheck"}


TOOLS = [
    {"name": "paper_detect",
     "description": "风格自查诊断：返回风格特征分/档位/命中类别/改写建议（本地启发式，非任何官方检测分数）",
     "inputSchema": {"type": "object", "properties": {
         "text": {"type": "string", "description": "待诊断文本（内联，≤2MB）"},
         "lang": {"type": "string", "enum": ["zh", "en", "auto"], "description": "缺省 auto"},
         "profile": {"type": "string", "enum": ["academic", "general"], "description": "缺省 academic"}},
         "required": ["text"]}},
    {"name": "paper_transform",
     "description": "确定性机械清洗：自动修复+引号/句首归一（deep=句式层深改），返回改写后全文与前后分",
     "inputSchema": {"type": "object", "properties": {
         "text": {"type": "string"},
         "deep": {"type": "boolean", "description": "句式层深改（缺省 false）"},
         "aggressive": {"type": "boolean", "description": "激进档（缺省 false）"}},
         "required": ["text"]}},
    {"name": "paper_verify",
     "description": "完整性守卫：数字/DOI/PMID/术语/比较方向核对（改稿交付前必过）",
     "inputSchema": {"type": "object", "properties": {
         "original": {"type": "string"}, "revised": {"type": "string"}},
         "required": ["original", "revised"]}},
    {"name": "paper_compare",
     "description": "前后对比：分数变化+完整性判定+作者声音保持度三指标判级",
     "inputSchema": {"type": "object", "properties": {
         "original": {"type": "string"}, "revised": {"type": "string"}},
         "required": ["original", "revised"]}},
]

_DISPATCH = {
    "paper_detect": lambda a: _tool_detect(
        a["text"], lang=a.get("lang") or None, profile=a.get("profile", "academic")),
    "paper_transform": lambda a: _tool_transform(
        a["text"], deep=bool(a.get("deep")), aggressive=bool(a.get("aggressive"))),
    "paper_verify": lambda a: _tool_verify(a["original"], a["revised"]),
    "paper_compare": lambda a: _tool_compare(a["original"], a["revised"]),
}

MAX_TEXT = 2 * 1024 * 1024


def _handle(req):
    """单条 JSON-RPC 处理；通知返回 None。"""
    method = req.get("method", "")
    rid = req.get("id")
    if method == "initialize":
        return {"jsonrpc": "2.0", "id": rid, "result": {
            "protocolVersion": PROTOCOL_VERSION,
            "capabilities": {"tools": {}},
            "serverInfo": SERVER_INFO}}
    if method.startswith("notifications/"):
        return None
    if method == "ping":
        return {"jsonrpc": "2.0", "id": rid, "result": {}}
    if method == "tools/list":
        return {"jsonrpc": "2.0", "id": rid, "result": {"tools": TOOLS}}
    if method == "tools/call":
        params = req.get("params") or {}
        name = params.get("name", "")
        args = params.get("arguments") or {}
        if name not in _DISPATCH:
            return {"jsonrpc": "2.0", "id": rid, "error": {
                "code": -32602, "message": "未知工具: %s" % name}}
        for k in ("text", "original", "revised"):
            if isinstance(args.get(k), str) and len(args[k]) > MAX_TEXT:
                return {"jsonrpc": "2.0", "id": rid, "error": {
                    "code": -32602, "message": "%s 超上限（2MB）——请拆分后调用" % k}}
        try:
            out = _DISPATCH[name](args)
            return {"jsonrpc": "2.0", "id": rid, "result": {
                "content": [{"type": "text", "text": json.dumps(out, ensure_ascii=False)}]}}
        except hxt_core.CliError as e:
            return {"jsonrpc": "2.0", "id": rid, "result": {
                "content": [{"type": "text", "text": json.dumps(
                    {"error": str(e)}, ensure_ascii=False)}], "isError": True}}
        except ValueError as e:
            return {"jsonrpc": "2.0", "id": rid, "result": {
                "content": [{"type": "text", "text": json.dumps(
                    {"error": str(e)}, ensure_ascii=False)}], "isError": True}}
    return {"jsonrpc": "2.0", "id": rid, "error": {"code": -32601,
            "message": "方法不存在: %s" % method}}


def main():
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            req = json.loads(line)
        except ValueError:
            sys.stdout.write(json.dumps({"jsonrpc": "2.0", "id": None, "error": {
                "code": -32700, "message": "JSON 解析失败"}}) + "\n")
            sys.stdout.flush()
            continue
        resp = _handle(req)
        if resp is not None:
            sys.stdout.write(json.dumps(resp, ensure_ascii=False) + "\n")
            sys.stdout.flush()


if __name__ == "__main__":
    main()
