# -*- coding: utf-8 -*-
"""test_v71000 — v7.1.0 MCP resources + 工具结果分页（含 _tool_plan 元组解包修正）。"""
import json, os, subprocess, sys
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..")
SCRIPTS = os.path.join(ROOT, "scripts")
env = dict(os.environ, PYTHONIOENCODING="utf-8")
PASS, FAIL = [], []
def check(name, cond, detail=""):
    (PASS if cond else FAIL).append(name)
    print(("PASS  " if cond else "FAIL  ") + name + (("  " + detail) if detail and not cond else ""))
def _session(reqs):
    p = subprocess.run([sys.executable, SCRIPTS + "/mcp_server.py"],
                       input="\n".join(json.dumps(r) for r in reqs) + "\n",
                       capture_output=True, text=True, encoding="utf-8", env=env, timeout=180)
    return {r.get("id"): r for r in [json.loads(l) for l in p.stdout.strip().split("\n") if l.strip()]}

def test_resources():
    by = _session([
        {"jsonrpc": "2.0", "id": 1, "method": "resources/list"},
        {"jsonrpc": "2.0", "id": 2, "method": "resources/read",
         "params": {"uri": "paper://calibration"}},
        {"jsonrpc": "2.0", "id": 3, "method": "resources/read",
         "params": {"uri": "paper://nope"}}])
    rs = by[1]["result"]["resources"]
    check("r.四资源", len(rs) == 4 and all("uri" in x and "mimeType" in x for x in rs))
    check("r.读取内容", "阈值" in by[2]["result"]["contents"][0]["text"])
    check("r.未知资源 -32602", by[3]["error"]["code"] == -32602)

def test_pagination():
    text = "\n".join("第%d句：本研究采用系统方法分析该指标并给出结论，值得注意的是具有重要意义。"
                     % i for i in range(1, 35))
    by = _session([
        {"jsonrpc": "2.0", "id": 1, "method": "tools/call",
         "params": {"name": "paper_plan", "arguments": {"text": text, "top": 30}}},
        {"jsonrpc": "2.0", "id": 2, "method": "tools/call",
         "params": {"name": "paper_plan", "arguments": {"text": text, "top": 30, "cursor": 20}}}])
    a = json.loads(by[1]["result"]["content"][0]["text"])
    b = json.loads(by[2]["result"]["content"][0]["text"])
    check("p.第一页 20 项", len(a["queue"]) == 20 and a["page"]["total"] == 30)
    check("p.截断与游标", a["truncated"] is True and a["next_cursor"] == 20)
    check("p.第二页 10 项", len(b["queue"]) == 10 and b["truncated"] is False)
    check("p.行结构正确", isinstance(a["queue"][0], dict) and "sent" in a["queue"][0])

if __name__ == "__main__":
    test_resources()
    test_pagination()
    print("\n== test_v71000: PASS=%d FAIL=%d" % (len(PASS), len(FAIL)))
    sys.exit(1 if FAIL else 0)
