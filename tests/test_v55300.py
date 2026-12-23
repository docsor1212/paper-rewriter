# -*- coding: utf-8 -*-
"""test_v55300 — v5.53.0 MCP 互操作（stdio JSON-RPC 服务器/四工具/零依赖）。"""
import json, os, subprocess, sys
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..")
SCRIPTS = os.path.join(ROOT, "scripts")
PASS, FAIL = [], []
def check(name, cond, detail=""):
    (PASS if cond else FAIL).append(name)
    print(("PASS  " if cond else "FAIL  ") + name + (("  " + detail) if detail and not cond else ""))

def _session(reqs):
    env = dict(os.environ, PYTHONIOENCODING="utf-8")
    p = subprocess.run([sys.executable, SCRIPTS + "/mcp_server.py"],
                       input="\n".join(json.dumps(r) for r in reqs) + "\n",
                       capture_output=True, text=True, encoding="utf-8", env=env, timeout=180)
    return [json.loads(l) for l in p.stdout.strip().split("\n") if l.strip()], p

def test_protocol():
    lines, _ = _session([
        {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}},
        {"jsonrpc": "2.0", "method": "notifications/initialized"},
        {"jsonrpc": "2.0", "id": 2, "method": "ping"},
        {"jsonrpc": "2.0", "id": 3, "method": "tools/list"}])
    byid = {r.get("id"): r for r in lines}
    check("p.响应数=3（通知静默）", len(lines) == 3, str(len(lines)))
    check("p.initialize serverInfo", byid[1]["result"]["serverInfo"]["name"] == "paper-rewriter")
    check("p.协议版本", byid[1]["result"]["protocolVersion"] == "2025-06-18")
    check("p.ping", byid[2]["result"] == {})
    names = [t["name"] for t in byid[3]["result"]["tools"]]
    check("p.七工具清单", names == ["paper_detect", "paper_transform", "paper_verify", "paper_compare",
                                   "paper_check_stats", "paper_check_terms", "paper_plan"])  # v6.1 扩展
    sch = byid[3]["result"]["tools"][0]["inputSchema"]
    check("p.入参 schema", sch.get("required") == ["text"])

def test_tools_call():
    lines, _ = _session([
        {"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": "paper_detect",
         "arguments": {"text": "综上所述，本研究多措并举提质增效，值得注意的是意义深远。" * 8}}},
        {"jsonrpc": "2.0", "id": 2, "method": "tools/call", "params": {"name": "paper_transform",
         "arguments": {"text": "此外，值得深入探讨的是这一问题。"}}},
        {"jsonrpc": "2.0", "id": 3, "method": "tools/call", "params": {"name": "paper_verify",
         "arguments": {"original": "共 120 例，p<0.05。", "revised": "共 118 例，p<0.05。"}}},
        {"jsonrpc": "2.0", "id": 4, "method": "tools/call", "params": {"name": "paper_compare",
         "arguments": {"original": "此外，本研究深入探讨了重要意义，赋能全链路。",
                       "revised": "本研究还讨论了这些结果对临床操作的具体影响。"}}}])
    byid = {r.get("id"): r for r in lines}
    d = json.loads(byid[1]["result"]["content"][0]["text"])
    check("c.detect", d["score"] > 0 and d["categories"] and "honest_note" in d)
    t = json.loads(byid[2]["result"]["content"][0]["text"])
    check("c.transform", "transformed" in t and "→" in t["score"])
    v = json.loads(byid[3]["result"]["content"][0]["text"])
    check("c.verify 抓数字漂移", v["ok"] is False and v["violations"])
    c = json.loads(byid[4]["result"]["content"][0]["text"])
    check("c.compare voice", "voice_retention" in c and "grade" in c["voice_retention"])

def test_errors_and_guards():
    lines, _ = _session([
        {"jsonrpc": "2.0", "id": 1, "method": "bogus/method"},
        {"jsonrpc": "2.0", "id": 2, "method": "tools/call", "params": {"name": "nope", "arguments": {}}},
        {"jsonrpc": "2.0", "id": 3, "method": "tools/call", "params": {"name": "paper_detect",
         "arguments": {"text": "字" * (2 * 1024 * 1024 + 10)}}},
        {"jsonrpc": "2.0", "id": 4},
    ])
    byid = {r.get("id"): r for r in lines}
    check("x.未知方法 -32601", byid[1]["error"]["code"] == -32601)
    check("x.未知工具 -32602", byid[2]["error"]["code"] == -32602)
    check("x.超限 -32602", byid[3]["error"]["code"] == -32602)
    bad = [l for l in lines if l.get("id") is None and l.get("error")]
    # 空行/坏 JSON 静默或 -32700；这里第 4 条缺 method → 未知方法错误（id=None）
    check("x.缺 method 有错响应", byid.get(4, {}).get("error", {}).get("code") == -32601)

def test_zero_dependency():
    src = open(SCRIPTS + "/mcp_server.py", encoding="utf-8").read()
    import ast
    tree = ast.parse(src)
    mods = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            mods.update(a.name for a in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            mods.add(node.module)
    check("z.仅标准库+包内模块", mods <= {"json", "os", "sys", "hxt_core", "voice", "transform", "verify",
                                   "check_stats", "check_terms", "plan"}, str(sorted(mods)))  # v6.1 三工具模块


if __name__ == "__main__":
    test_protocol()
    test_tools_call()
    test_errors_and_guards()
    test_zero_dependency()
    print("\n== test_v55300: PASS=%d FAIL=%d" % (len(PASS), len(FAIL)))
    sys.exit(1 if FAIL else 0)
