# -*- coding: utf-8 -*-
"""test_v69000 — v6.9.0 SPEAR span 级证据定位（sentence_attrib[].spans + CSV 列）。"""
import csv, json, os, subprocess, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..")
SCRIPTS = os.path.join(ROOT, "scripts")
env = dict(os.environ, PYTHONIOENCODING="utf-8")
PASS, FAIL = [], []
def check(name, cond, detail=""):
    (PASS if cond else FAIL).append(name)
    print(("PASS  " if cond else "FAIL  ") + name + (("  " + detail) if detail and not cond else ""))

def test_spans_json():
    text = "综上所述，本研究多措并举提质增效，值得注意的是该方向具有重要意义。"
    r = subprocess.run([sys.executable, SCRIPTS + "/detect.py", "-j", "--sentences"],
                       input=text, capture_output=True, text=True, encoding="utf-8",
                       env=env, timeout=90)
    d = json.loads(r.stdout)
    sa = d["sentence_attrib"]
    check("s.逐句存在", len(sa) == 1 and "spans" in sa[0])
    spans = sa[0]["spans"]
    check("s.span 命中", len(spans) >= 3, str(spans[:3]))
    check("s.跨度合法", all(0 <= x["start"] < x["end"] <= len(text)
                             and text[x["start"]:x["end"]] == x["w"] for x in spans),
          str(spans[:3]))
    check("s.类别透出", all("cat" in x for x in spans))
    check("s.默认契约不变", "spans" not in json.loads(subprocess.run(
        [sys.executable, SCRIPTS + "/detect.py", "-j"], input=text,
        capture_output=True, text=True, env=env, timeout=90).stdout))

def test_spans_csv():
    td = tempfile.mkdtemp()
    fp = os.path.join(td, "s.csv")
    text = "综上所述，本研究多措并举提质增效。"
    subprocess.run([sys.executable, SCRIPTS + "/detect.py", "--sentences", "--csv", fp],
                   input=text, capture_output=True, text=True, env=env, timeout=90)
    rows = list(csv.reader(open(fp, encoding="utf-8-sig")))
    check("c.表头含 spans", rows[0] == ["i", "score", "level", "top", "hits", "text", "spans"])
    check("c.跨度列有值", "@" in rows[1][-1], str(rows[1][-1]))

def test_spans_en():
    text = "This study delves into a myriad of aspects and underscores the transformative paradigm."
    r = subprocess.run([sys.executable, SCRIPTS + "/detect.py", "-j", "--sentences"],
                       input=text, capture_output=True, text=True, encoding="utf-8",
                       env=env, timeout=90)
    spans = json.loads(r.stdout)["sentence_attrib"][0]["spans"]
    check("e.EN span 命中", len(spans) >= 2, str(spans[:3]))

if __name__ == "__main__":
    test_spans_json()
    test_spans_csv()
    test_spans_en()
    print("\n== test_v69000: PASS=%d FAIL=%d" % (len(PASS), len(FAIL)))
    sys.exit(1 if FAIL else 0)
