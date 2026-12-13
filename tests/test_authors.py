"""Offline checks for radar/authors.py (清北作者榜 data).  Run: python3 tests/test_authors.py"""
import os, sys, json, re, tempfile
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from radar import authors as A

def paper(i, fa=False, schools=()):
    return {"id": f"2612.{i:05d}", "title": f"Paper {i}", "published": f"2026-12-{(i % 28) + 1:02d}", "url": "x", "is_first_author": fa, "schools": list(schools), "topics": []}

raw = {"generated": "2026-12-13", "authors": [
    {"name": "A One", "thu_pku_affiliated": True, "schools": ["清华大学"], "total_papers": 2, "first_author_papers": 1, "thu_pku_papers": 1,
     "topics": ["具身智能"], "tags": ["VLA 模型"], "latest_published": "2026-12-02",
     "github": ["https://github.com/aone", "https://x" + "@" + "example.org", "mail" + "to:" + "a" + "@" + "b.cd"], "homepage": ["https://www.tsinghua.edu.cn/", "aone.github.io", "https://aone" + "@" + "gmail.com"],
     "scholar": ["https://scholar.google.com/citations?user=abc", "https://evil.example/scholar"],
     "papers": [paper(1, True, ["清华大学"]), paper(2)]},
    {"name": "B Two", "thu_pku_affiliated": False, "schools": [], "total_papers": 1, "first_author_papers": 0, "thu_pku_papers": 0, "topics": [], "tags": [],
     "latest_published": "", "github": [], "homepage": [], "scholar": [], "papers": [paper(1)]},
    {"name": "C Three", "thu_pku_affiliated": True, "schools": ["清华大学", "北京大学"], "total_papers": 1, "first_author_papers": 0, "thu_pku_papers": 1,
     "topics": [], "tags": [], "latest_published": "2026-12-01", "github": [], "homepage": [], "scholar": [], "papers": [paper(1, False, ["北京大学"])]},
]}
ok = 0
def check(c, m):
    global ok
    assert c, m; ok += 1

out, st = A.transform(raw)
check(out["n"] == 2 and [a["n"] for a in out["authors"]] == ["A One", "C Three"], "only affiliated authors, sorted by total desc")
check(st["non_affiliated_skipped"] == 1, "non-affiliated counted")
a = out["authors"][0]
check(a["gh"] == ["https://github.com/aone"], "github: bad hosts / e-mail / mailto dropped: %r" % a["gh"])
check(a["hp"] == ["https://aone.github.io"], "homepage: generic university page + e-mail dropped, scheme added: %r" % a["hp"])
check(a["gs"] == ["https://scholar.google.com/citations?user=abc"], "scholar host enforced")
check(a["tot"] == 2 and a["fa"] == 1 and a["p"][0][0] == "2612.00002", "counts / papers newest first")
check(out["authors"][1]["sc"] == ["thu", "pku"], "both schools kept")
check(not A.EMAIL.search(json.dumps(out, ensure_ascii=False)), "no e-mail address in output")
bad = json.loads(json.dumps(raw)); bad["authors"][0]["tags"] = ["contact: x" + "@" + "y.org"]
try:
    A.transform(bad); check(False, "e-mail in a free-text field must abort the build")
except ValueError:
    ok += 1
with tempfile.TemporaryDirectory() as d:
    src = os.path.join(d, "src.json"); json.dump(raw, open(src, "w", encoding="utf-8"), ensure_ascii=False)
    site = os.path.join(d, "site"); dst = os.path.join(site, "data", "authors.json")
    A.build(site, src=src, log=lambda *x: None)
    check(json.load(open(dst, encoding="utf-8"))["n"] == 2, "authors.json written")
    before = open(dst, "rb").read()
    check(A.build(site, src=os.path.join(d, "missing.json"), log=lambda *x: None) is None and open(dst, "rb").read() == before, "missing source keeps the published file")
    A.build(site, src=src, log=lambda *x: None)
    check(open(dst, "rb").read() == before, "rebuild is idempotent")
print(f"authors: {ok} checks passed")
