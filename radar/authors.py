"""「清北作者榜」data: sanitise the public author list and write site/data/authors.json.

Source (tracked in git, never touched by the daily job): data/qingbei_authors.json
  {"generated": "YYYY-MM-DD", "authors": [{name, schools, school_label, total_papers, first_author_papers, thu_pku_papers,
                                           topics, tags, latest_published, github[], homepage[], scholar[], papers[]}]}
  papers[] items: {id, title, published, is_first_author, schools, topics, tags?}
Output (committed by the workflow together with the rest of site/): site/data/authors.json

Rules applied on every build (defence in depth, idempotent):
  * ONLY papers whose schools include 清华大学 or 北京大学 are counted and listed; every other paper is dropped
  * schools, topics, tags, counts and latest date are recomputed from those Tsinghua/PKU papers only
  * authors left with 0 Tsinghua/PKU papers are dropped (as are authors never marked as Tsinghua/PKU-affiliated)
  * links must be plain http(s) URLs; e-mail addresses / mailto: links are dropped; bare university front pages are dropped
  * no e-mail address may remain anywhere in the output
If the source file is missing the previous site/data/authors.json is left untouched (never deleted).
"""
import os, re, json

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(os.path.dirname(HERE), "data", "qingbei_authors.json")
EMAIL = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
GENERIC_HOSTS = {"www.pku.edu.cn", "pku.edu.cn", "www.tsinghua.edu.cn", "tsinghua.edu.cn", "english.pku.edu.cn", "www.tsinghua.edu.cn."}
KINDS = {"github": "github.com", "scholar": "scholar.google.com"}
SCHOOL = {"清华大学": "thu", "北京大学": "pku"}
TOPIC_ORDER = ["具身智能", "智能座舱", "端侧/边缘AI", "垂直应用"]

def clean_link(kind, url, stats):
    u = (url or "").strip()
    if not u:
        return None
    if re.match(r"^mailto:", u, re.I) or EMAIL.search(u):
        stats["emails_dropped"] += 1
        return None
    if not re.match(r"^https?://", u, re.I):
        if re.match(r"^[\w.-]+\.[A-Za-z]{2,}(/|$)", u):
            u = "https://" + u
            stats["links_scheme_added"] += 1
        else:
            stats["links_dropped"] += 1
            return None
    host = re.sub(r"^https?://([^/?#]+).*$", r"\1", u, flags=re.I).lower()
    path = re.sub(r"^https?://[^/?#]+", "", u).strip("/")
    if host in GENERIC_HOSTS and not path:
        stats["links_generic_dropped"] += 1
        return None
    if kind in KINDS and KINDS[kind] not in host:
        stats["links_dropped"] += 1
        return None
    return u

def is_qingbei(p):
    return any(s in SCHOOL for s in p.get("schools", []))

def transform(raw):
    stats = {k: 0 for k in ("emails_dropped", "links_scheme_added", "links_dropped", "links_generic_dropped",
                            "non_affiliated_skipped", "no_qingbei_paper_dropped", "papers_dropped_not_qingbei")}
    papers, authors = {}, []
    for a in raw.get("authors", []):
        if not a.get("thu_pku_affiliated", bool(a.get("schools"))):
            stats["non_affiliated_skipped"] += 1
            continue
        kept = [p for p in a.get("papers", []) if is_qingbei(p)]
        stats["papers_dropped_not_qingbei"] += len(a.get("papers", [])) - len(kept)
        if not kept:
            stats["no_qingbei_paper_dropped"] += 1
            continue
        kept.sort(key=lambda p: (p["published"], p["id"]), reverse=True)
        links = {}
        for kind in ("github", "homepage", "scholar"):
            seen = []
            for u in a.get(kind, []):
                c = clean_link(kind, u, stats)
                if c and c not in seen:
                    seen.append(c)
            links[kind] = seen
        ps, schools, topics, tags = [], set(), [], []
        for p in kept:
            schools |= {SCHOOL[s] for s in p["schools"] if s in SCHOOL}
            for t in p.get("topics", []):
                if t not in topics:
                    topics.append(t)
            for t in p.get("tags", []):
                if t not in tags:
                    tags.append(t)
            papers.setdefault(p["id"], {"t": p["title"], "d": p["published"]})
            ps.append([p["id"], int(bool(p.get("is_first_author")))])
        topics.sort(key=lambda t: TOPIC_ORDER.index(t) if t in TOPIC_ORDER else len(TOPIC_ORDER))
        tags.sort()
        authors.append({"n": a["name"], "sc": [s for s in ("thu", "pku") if s in schools],
                        "tot": len(ps), "fa": sum(x[1] for x in ps),
                        "tp": topics, "tg": tags, "lp": max(p["published"] for p in kept),
                        "gh": links["github"], "hp": links["homepage"], "gs": links["scholar"], "p": ps})
    authors.sort(key=lambda x: (-x["tot"], -x["fa"], x["n"].lower()))
    out = {"generated": raw.get("generated", ""), "n": len(authors), "papers": papers, "authors": authors}
    blob = json.dumps(out, ensure_ascii=False)
    if EMAIL.search(blob) or "mailto:" in blob.lower():
        raise ValueError("authors: e-mail address left in output; refusing to write")
    return out, stats

def build(out_dir, src=SRC, log=print):
    dst = os.path.join(out_dir, "data", "authors.json")
    if not os.path.exists(src):
        log(f"Authors: source {os.path.basename(src)} not found; keeping existing {'authors.json' if os.path.exists(dst) else '(none)'}")
        return None
    raw = json.load(open(src, encoding="utf-8"))
    out, stats = transform(raw)
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    tmp = dst + ".tmp"
    json.dump(out, open(tmp, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    os.replace(tmp, dst)
    log(f"Authors: {out['n']} listed, {len(out['papers'])} Tsinghua/PKU papers -> data/authors.json ({stats})")
    return out
