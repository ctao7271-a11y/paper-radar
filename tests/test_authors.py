"""Offline checks for radar/authors.py (清北作者榜 data).  Run: python3 tests/test_authors.py"""
import os, sys, json, tempfile
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from radar import authors as A

def paper(i, fa=False, schools=(), topics=(), tags=(), day=None):
    return {"id": f"2612.{i:05d}", "title": f"Paper {i}", "published": f"2026-12-{(day if day is not None else (i % 28) + 1):02d}",
            "url": "x", "is_first_author": fa, "schools": list(schools), "topics": list(topics), "tags": list(tags)}

raw = {"generated": "2026-12-13", "authors": [
    # A One: 3 papers, only 2 are Tsinghua/PKU papers; the newest paper (2) is not, and A is first author only on it
    {"name": "A One", "thu_pku_affiliated": True, "schools": ["清华大学"], "total_papers": 3, "first_author_papers": 1, "thu_pku_papers": 2,
     "topics": ["具身智能"], "tags": ["VLA 模型"], "latest_published": "2026-12-03",
     "github": ["https://github.com/aone", "https://x" + "@" + "example.org", "mail" + "to:" + "a" + "@" + "b.cd"], "homepage": ["https://www.tsinghua.edu.cn/", "aone.github.io", "https://aone" + "@" + "gmail.com"],
     "scholar": ["https://scholar.google.com/citations?user=abc", "https://evil.example/scholar"],
     "papers": [paper(1, False, ["清华大学"], ["具身智能"], ["机器人操作"], day=1),
                paper(2, True, [], ["智能座舱"], ["语音"], day=3),
                paper(3, False, ["北京大学"], ["端侧/边缘AI"], ["VLA 模型"], day=2)]},
    {"name": "B Two", "thu_pku_affiliated": False, "schools": [], "total_papers": 1, "first_author_papers": 0, "thu_pku_papers": 0, "topics": [], "tags": [],
     "latest_published": "", "github": [], "homepage": [], "scholar": [], "papers": [paper(1, False, ["清华大学"])]},
    {"name": "C Three", "thu_pku_affiliated": True, "schools": ["清华大学", "北京大学"], "total_papers": 1, "first_author_papers": 0, "thu_pku_papers": 1,
     "topics": [], "tags": [], "latest_published": "2026-12-02", "github": [], "homepage": [], "scholar": [], "papers": [paper(1, False, ["北京大学"])]},
    # D Four is marked affiliated but none of the papers carries a Tsinghua/PKU signature -> dropped
    {"name": "D Four", "thu_pku_affiliated": True, "schools": ["清华大学"], "total_papers": 1, "first_author_papers": 0, "thu_pku_papers": 0,
     "topics": [], "tags": [], "latest_published": "", "github": [], "homepage": [], "scholar": [], "papers": [paper(4)]},
]}
ok = 0
def check(c, m):
    global ok
    assert c, m; ok += 1

out, st = A.transform(raw)
by = {a["n"]: a for a in out["authors"]}
check(out["n"] == 2 and [a["n"] for a in out["authors"]] == ["A One", "C Three"], "affiliated authors with >=1 Tsinghua/PKU paper, sorted by count desc")
check(st["non_affiliated_skipped"] == 1 and st["no_qingbei_paper_dropped"] == 1, "non-affiliated and paper-less authors counted")
a = by["A One"]
check(a["gh"] == ["https://github.com/aone"], "github: bad hosts / e-mail / mailto dropped: %r" % a["gh"])
check(a["hp"] == ["https://aone.github.io"], "homepage: generic university page + e-mail dropped, scheme added: %r" % a["hp"])
check(a["gs"] == ["https://scholar.google.com/citations?user=abc"], "scholar host enforced")
check(a["tot"] == 2 and [x[0] for x in a["p"]] == ["2612.00003", "2612.00001"], "only Tsinghua/PKU papers kept, newest first: %r" % a["p"])
check(a["fa"] == 0, "first-author count only among Tsinghua/PKU papers")
check(a["sc"] == ["thu", "pku"], "schools recomputed from the kept papers: %r" % a["sc"])
check(a["tp"] == ["具身智能", "端侧/边缘AI"] and a["tg"] == ["VLA 模型", "机器人操作"], "topics/tags recomputed from kept papers: %r %r" % (a["tp"], a["tg"]))
check(a["lp"] == "2026-12-02", "latest date from kept papers only: %r" % a["lp"])
check("cs" not in a, "no separate 清北署名论文 field any more")
check(set(out["papers"]) == {"2612.00001", "2612.00003"}, "paper table holds only Tsinghua/PKU papers: %r" % sorted(out["papers"]))
check(by["C Three"]["sc"] == ["pku"], "single school from kept papers")
check(not A.EMAIL.search(json.dumps(out, ensure_ascii=False)), "no e-mail address in output")
bad = json.loads(json.dumps(raw)); bad["authors"][0]["papers"][0]["title"] = "contact: x" + "@" + "y.org"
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
