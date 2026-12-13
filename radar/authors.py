"""「清北作者榜」data: sanitise the public author list and write site/data/authors.json.

Source (tracked in git, never touched by the daily job): data/qingbei_authors.json
  {"generated": "YYYY-MM-DD", "authors": [{name, schools, school_label, total_papers, first_author_papers, thu_pku_papers,
                                           topics, tags, latest_published, github[], homepage[], scholar[], papers[]}]}
Output (committed by the workflow together with the rest of site/): site/data/authors.json

Rules applied on every build (defence in depth, idempotent):
  * only authors with a Tsinghua / Peking University signature on at least one paper are listed
  * links must be plain http(s) URLs; e-mail addresses / mailto: links are dropped; bare university front pages are dropped
  * no e-mail address may remain anywhere in the output
If the source file is missing the previous site/data/authors.json is left untouched (never deleted).
"""
import os, re, json, hashlib

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(os.path.dirname(HERE), "data", "qingbei_authors.json")
EMAIL = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
GENERIC_HOSTS = {"www.pku.edu.cn", "pku.edu.cn", "www.tsinghua.edu.cn", "tsinghua.edu.cn", "english.pku.edu.cn", "www.tsinghua.edu.cn."}
KINDS = {"github": "github.com", "scholar": "scholar.google.com"}
SCHOOL = {"清华大学": "thu", "北京大学": "pku"}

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

def transform(raw):
    stats = {k: 0 for k in ("emails_dropped", "links_scheme_added", "links_dropped", "links_generic_dropped", "non_affiliated_skipped")}
    papers, authors = {}, []
    for a in raw.get("authors", []):
        sc = [SCHOOL[s] for s in a.get("schools", []) if s in SCHOOL]
        if not a.get("thu_pku_affiliated", bool(sc)) or not sc:
            stats["non_affiliated_skipped"] += 1
            continue
        links = {}
        for kind in ("github", "homepage", "scholar"):
            seen = []
            for u in a.get(kind, []):
                c = clean_link(kind, u, stats)
                if c and c not in seen:
                    seen.append(c)
            links[kind] = seen
        ps = []
        for p in sorted(a.get("papers", []), key=lambda p: p["published"], reverse=True):
            papers.setdefault(p["id"], {"t": p["title"], "d": p["published"]})
            ps.append([p["id"], int(bool(p.get("is_first_author")))])
        authors.append({"n": a["name"], "sc": sc, "tot": len(ps), "fa": sum(x[1] for x in ps), "cs": a.get("thu_pku_papers", 0),
                        "tp": a.get("topics", []), "tg": a.get("tags", []), "lp": a.get("latest_published", ""),
                        "gh": links["github"], "hp": links["homepage"], "gs": links["scholar"], "p": ps})
    authors.sort(key=lambda x: (-x["tot"], -x["fa"], x["n"].lower()))
    out = {"generated": raw.get("generated", ""), "n": len(authors), "papers": papers, "authors": authors}
    if EMAIL.search(json.dumps(out, ensure_ascii=False)) or "mailto:" in json.dumps(out).lower():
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
    log(f"Authors: {out['n']} listed, {len(out['papers'])} papers -> data/authors.json ({stats})")
    return out
