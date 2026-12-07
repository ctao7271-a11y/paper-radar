"""Citation counts for stored papers (Semantic Scholar + OpenAlex).

Per paper, ``p["cite"]`` (all keys short; absent until first refresh):
  ss  Semantic Scholar citationCount (None = not found / not fetched)
  oa  OpenAlex cited_by_count (None = not found / not fetched)
  n   citations used = max(ss, oa) of the available ones; None if neither source has the paper
  pd  citations per day = n / max(1, days since arXiv v1), 2 decimals (None when n is None)
  at  date (Asia/Shanghai, YYYY-MM-DD) of the last successful lookup
  h   [[date, n], ...] last HIST daily snapshots (for "recent growth")
A failed request (whole batch) keeps the previous values for that source untouched; one bad batch never
aborts the run. Papers already refreshed today are skipped, so the GitHub Action and the box routine
don't query twice. Optional env: S2_API_KEY (x-api-key header), OPENALEX_API_KEY (api_key param);
without keys both APIs are used anonymously (shared, rate-limited pools).
"""
import os, time, datetime as dt
import requests

CN = dt.timezone(dt.timedelta(hours=8))
S2_URL = "https://api.semanticscholar.org/graph/v1/paper/batch"
OA_URL = "https://api.openalex.org/works"
S2_BATCH, OA_BATCH = 500, 50
HIST = 10
TRIES = 5

def today_cn():
    return dt.datetime.now(CN).date()

def first_version_date(p):
    """arXiv v1 date: the stored `published` field (arXiv API/RSS), as a Beijing-time date."""
    s = p.get("published") or p.get("first_seen") or ""
    try:
        return dt.datetime.fromisoformat(s.replace("Z", "+00:00")).astimezone(CN).date()
    except Exception:
        return None

def per_day(n, p, today=None):
    if n is None:
        return None
    d0 = first_version_date(p)
    days = max(1, ((today or today_cn()) - d0).days) if d0 else 1
    return round(n / days, 2)

def _req(method, url, log, **kw):
    """HTTP with exponential backoff on 429/5xx/network errors. Returns Response or None."""
    wait = 2.0
    for i in range(TRIES):
        try:
            r = requests.request(method, url, timeout=60, **kw)
            if r.status_code == 200:
                return r
            if r.status_code not in (429, 500, 502, 503, 504):
                log(f"  citations: HTTP {r.status_code} from {url.split('/')[2]} ({r.text[:120]!r})")
                return None
            ra = r.headers.get("Retry-After")
            delay = float(ra) if ra and ra.isdigit() else wait
        except requests.RequestException as e:
            delay = wait
            log(f"  citations: {url.split('/')[2]} error {type(e).__name__} (try {i + 1})")
        time.sleep(min(delay, 60))
        wait *= 2
    log(f"  citations: giving up on a batch from {url.split('/')[2]} after {TRIES} tries")
    return None

def fetch_s2(ids, log, ua):
    """{arxiv_id: citationCount} for ids Semantic Scholar knows; ids of failed batches are absent from `ok`."""
    out, ok = {}, set()
    h = {"User-Agent": ua}
    if os.environ.get("S2_API_KEY"):
        h["x-api-key"] = os.environ["S2_API_KEY"]
    for i in range(0, len(ids), S2_BATCH):
        chunk = ids[i:i + S2_BATCH]
        r = _req("POST", S2_URL, log, params={"fields": "citationCount"}, json={"ids": ["ARXIV:" + x for x in chunk]}, headers=h)
        if r is None:
            continue
        try:
            rows = r.json()
        except ValueError:
            continue
        ok.update(chunk)
        for aid, row in zip(chunk, rows):   # response is positional; null for unknown ids
            if row and isinstance(row.get("citationCount"), int):
                out[aid] = row["citationCount"]
        time.sleep(1.1)   # anonymous pool: ~1 request/second
    return out, ok

def fetch_oa(ids, log, ua):
    """{arxiv_id: cited_by_count} via arXiv DOIs 10.48550/arXiv.<id>. OpenAlex often merges the arXiv
    preprint into the published version (different DOI), so results are matched back via ids.arxiv first."""
    out, ok = {}, set()
    for i in range(0, len(ids), OA_BATCH):
        chunk = ids[i:i + OA_BATCH]
        params = {"filter": "doi:" + "|".join("10.48550/arxiv." + x for x in chunk),
                  "select": "doi,ids,cited_by_count", "per-page": 200}
        if os.environ.get("OPENALEX_API_KEY"):
            params["api_key"] = os.environ["OPENALEX_API_KEY"]
        r = _req("GET", OA_URL, log, params=params, headers={"User-Agent": ua})
        if r is None:
            continue
        try:
            res = r.json().get("results", [])
        except ValueError:
            continue
        ok.update(chunk)
        want = set(chunk)
        for w in res:
            aid = None
            ax = ((w.get("ids") or {}).get("arxiv") or "").rsplit("/", 1)[-1]
            ax = ax.split("v")[0] if ax else ""
            doi = (w.get("doi") or "").lower()
            if ax in want:
                aid = ax
            elif "10.48550/arxiv." in doi:
                aid = doi.split("10.48550/arxiv.")[-1]
            if aid in want and isinstance(w.get("cited_by_count"), int):
                out[aid] = max(out.get(aid, 0), w["cited_by_count"])
        time.sleep(0.2)
    return out, ok

def apply(p, ss, oa, today):
    """Merge fresh source values into p['cite'] (None for a source = keep old value of that source)."""
    c = dict(p.get("cite") or {})
    if ss is not None:
        c["ss"] = ss
    if oa is not None:
        c["oa"] = oa
    c.setdefault("ss", None); c.setdefault("oa", None)
    vals = [v for v in (c["ss"], c["oa"]) if isinstance(v, int)]
    c["n"] = max(vals) if vals else None
    c["pd"] = per_day(c["n"], p, today)
    c["at"] = today.isoformat()
    if c["n"] is not None:
        h = [x for x in c.get("h", []) if x[0] != c["at"]] + [[c["at"], c["n"]]]
        c["h"] = h[-HIST:]
    p["cite"] = c

def refresh(store, log=print, ua="paper-radar", force=False):
    today = today_cn()
    todo = sorted(aid for aid, p in store.items() if force or (p.get("cite") or {}).get("at") != today.isoformat())
    if not todo:
        log("Citations: all papers already refreshed today")
        return {"n": 0}
    t0 = time.time()
    s2, s2ok = fetch_s2(todo, log, ua)
    oa, oaok = fetch_oa(todo, log, ua)
    upd = 0
    for aid in todo:
        if aid not in s2ok and aid not in oaok:
            continue           # both lookups failed for this paper: keep everything as it was
        # found -> value; looked up but not found -> keep previous value of that source (None if never had one)
        prev = store[aid].get("cite") or {}
        ss = s2.get(aid) if aid in s2ok and aid in s2 else (prev.get("ss") if aid in s2ok else None)
        o = oa.get(aid) if aid in oaok and aid in oa else (prev.get("oa") if aid in oaok else None)
        apply(store[aid], ss, o, today)
        upd += 1
    log(f"Citations: {len(todo)} papers queried in {time.time() - t0:.0f}s · S2 ok {len(s2ok)} (found {len(s2)}) · "
        f"OpenAlex ok {len(oaok)} (found {len(oa)}) · updated {upd}")
    return {"n": upd}

def recompute_per_day(store):
    """Days-since-v1 grows every day: refresh pd for all papers at build time (no network)."""
    today = today_cn()
    for p in store.values():
        c = p.get("cite")
        if c:
            c["pd"] = per_day(c.get("n"), p, today)

HOT_Q, HOT_N, HOT_PD_FLOOR, HOT_N_ANY = 0.9, 5, 0.1, 10

def threshold(store, q=HOT_Q, floor_pd=HOT_PD_FLOOR):
    """Per-day cut for the 'high citation' mark: the q-quantile (P90) of citations/day among papers that
    have >= 1 citation (most new arXiv papers have 0, so quantiles over all papers would be 0), floored at
    floor_pd. Returns the cut (None if no paper has a citation yet)."""
    pds = sorted(c["pd"] for c in (p.get("cite") or {} for p in store.values()) if c.get("n"))
    if not pds:
        return None
    return round(max(floor_pd, pds[min(len(pds) - 1, int(q * len(pds)))]), 2)

def is_hot(p, cut):
    """High citation = total >= HOT_N_ANY, or (total >= HOT_N and per-day >= cut)."""
    c = p.get("cite") or {}
    n, pd = c.get("n") or 0, c.get("pd") or 0
    return n >= HOT_N_ANY or (cut is not None and n >= HOT_N and pd >= cut)

def hot_rule(cut):
    return {"pd": cut, "n": HOT_N, "n_any": HOT_N_ANY, "q": HOT_Q}

def growth(p, days=7):
    """Citations gained over the last `days` days from the snapshot history (None if no older snapshot)."""
    c = p.get("cite") or {}
    h = c.get("h") or []
    if len(h) < 2 or c.get("n") is None:
        return None
    cutoff = (today_cn() - dt.timedelta(days=days)).isoformat()
    base = [x for x in h if x[0] >= cutoff] or h
    base = base[0] if base[0][0] != c["at"] else (h[-2] if len(h) >= 2 else None)
    return None if base is None else c["n"] - base[1]
