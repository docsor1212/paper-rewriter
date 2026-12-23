# -*- coding: utf-8 -*-
"""test_v61000 — v6.1.0 MCP 工具面扩展（7 工具：+check_stats/check_terms/plan）。"""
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
    return [json.loads(l) for l in p.stdout.strip().split("\n") if l.strip()]

def test_seven_tools():
    lines = _session([{"jsonrpc": "2.0", "id": 1, "method": "tools/list"}])
    tools = {t["name"]: t for t in lines[0]["result"]["tools"]}
    check("t.七工具", len(tools) == 7, str(sorted(tools)))
    for n in ("paper_detect", "paper_transform", "paper_verify", "paper_compare",
              "paper_check_stats", "paper_check_terms", "paper_plan"):
        check("t.%s 在位" % n, n in tools)
    check("t.schema 完整", all("inputSchema" in t and "required" in t["inputSchema"]
                               for t in tools.values()))

def test_new_tools_call():
    lines = _session([
        {"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": "paper_check_stats",
         "arguments": {"text": "共 120 例，其中 60 例（50%）与 60 例（45%）。"}}},
        {"jsonrpc": "2.0", "id": 2, "method": "tools/call", "params": {"name": "paper_check_terms",
         "arguments": {"text": "本研究纳入肾功能患者，另组为肾脏功能患者。"}}},
        {"jsonrpc": "2.0", "id": 3, "method": "tools/call", "params": {"name": "paper_check_terms",
         "arguments": {"text": "本研究纳入肾功能患者，另组为肾脏功能患者。", "pack": "消化"}}},
        {"jsonrpc": "2.0", "id": 4, "method": "tools/call", "params": {"name": "paper_plan",
         "arguments": {"text": "综上所述，本研究多措并举提质增效，值得注意的是该方法具有重要意义。" * 6}}},
        {"jsonrpc": "2.0", "id": 5, "method": "tools/call", "params": {"name": "paper_detect",
         "arguments": {"text": "这个方案为业务赋能，打法清晰。"}}}])
    byid = {r.get("id"): r for r in lines}
    s = json.loads(byid[1]["result"]["content"][0]["text"])
    check("c.check_stats 结构", {"percent_sums", "group_ns", "p_style"} <= set(s["issues"]))
    t = json.loads(byid[2]["result"]["content"][0]["text"])
    check("c.check_terms 全量命中", t["total"] >= 1, str(t))
    t2 = json.loads(byid[3]["result"]["content"][0]["text"])
    check("c.pack 域过滤", t2["total"] == 0)  # 肾功能对在通用组，消化组应空
    pl = json.loads(byid[4]["result"]["content"][0]["text"])
    check("c.plan 队列", pl["total"] > 0 and len(pl["queue"]) <= 15)
    d = json.loads(byid[5]["result"]["content"][0]["text"])
    check("c.detect 仍在位", d["score"] >= 0)

def test_error_surface():
    # 缺必选参数 → 工具层 KeyError → isError 结果（v6.1.0：工具异常不得崩服务器）
    lines = _session([
        {"jsonrpc": "2.0", "id": 1, "method": "tools/call",
         "params": {"name": "paper_plan", "arguments": {}}}])
    r = lines[0].get("result", {})
    check("e.缺参不崩服务器", r.get("isError") is True and "error" in r.get("content", [{}])[0].get("text", ""),
          json.dumps(lines[0], ensure_ascii=False)[:120])
    lines2 = _session([
        {"jsonrpc": "2.0", "id": 1, "method": "tools/call",
         "params": {"name": "no_such_tool", "arguments": {}}}])
    check("e.未知工具 -32602", lines2[0].get("error", {}).get("code") == -32602)


if __name__ == "__main__":
    test_seven_tools()
    test_new_tools_call()
    test_error_surface()
    print("\n== test_v61000: PASS=%d FAIL=%d" % (len(PASS), len(FAIL)))
    sys.exit(1 if FAIL else 0)
