"""Offline checks for radar/citations.py (no network): merge rule, per-day, failure handling, threshold.
Run: python3 tests/test_citations.py"""
import os, sys, datetime as dt
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from radar import citations as K

class R:
    def __init__(self, code, js): self.status_code, self._js, self.headers, self.text = code, js, {}, ""
    def json(self): return self._js

today = K.today_cn()
def paper(aid, days_ago):
    d = dt.datetime.combine(today - dt.timedelta(days=days_ago), dt.time(12), K.CN)
    return {"id": aid, "published": d.astimezone(dt.timezone.utc).isoformat().replace("+00:00", "Z")}

store = {"2611.00001": paper("2611.00001", 10), "2611.00002": paper("2611.00002", 0), "2611.00003": paper("2611.00003", 5)}
calls = []
def fake(method, url, log, **kw):
    calls.append(url)
    if "semanticscholar" in url:
        return R(200, [{"citationCount": 4}, None, {"citationCount": 2}])
    return R(200, {"results": [{"doi": "https://doi.org/10.1109/x", "ids": {"arxiv": "https://arxiv.org/abs/2611.00001"}, "cited_by_count": 9},
                               {"doi": "https://doi.org/10.48550/arxiv.2611.00003", "ids": {}, "cited_by_count": 1}]})
K._req, K.time.sleep = fake, lambda s: None
K.refresh(store, log=lambda *a: None)
c1, c2, c3 = (store[k]["cite"] for k in sorted(store))
ok = 0
def check(cond, msg):
    global ok
    assert cond, msg; ok += 1
check(c1["ss"] == 4 and c1["oa"] == 9 and c1["n"] == 9 and c1["pd"] == 0.9, f"max + per day: {c1}")
check(c2["n"] is None and c2["pd"] is None, f"unknown in both -> null: {c2}")
check(c3["n"] == 2 and c3["pd"] == 0.4, f"S2 larger: {c3}")
check(c1["at"] == today.isoformat() and c1["h"] == [[today.isoformat(), 9]], "date + history")
# already refreshed today -> no network
n = len(calls); K.refresh(store, log=lambda *a: None); check(len(calls) == n, "skip papers refreshed today")
# a failing source keeps the old value of that source
for p in store.values(): p["cite"]["at"] = "2000-01-01"
def fail_s2(method, url, log, **kw):
    return None if "semanticscholar" in url else R(200, {"results": []})
K._req = fail_s2
K.refresh(store, log=lambda *a: None)
check(store["2611.00001"]["cite"]["ss"] == 4 and store["2611.00001"]["cite"]["oa"] == 9, "failed batch / not found keeps old values")
# both sources fail -> untouched
for p in store.values(): p["cite"]["at"] = "2000-01-01"
K._req = lambda *a, **k: None
K.refresh(store, log=lambda *a: None)
check(store["2611.00001"]["cite"]["at"] == "2000-01-01", "both failed -> paper untouched")
# per day: at least 1 day
check(K.per_day(3, paper("x", 0)) == 3.0, "min 1 day")
# threshold / hot rule
s2 = {str(i): {"cite": {"n": 1, "pd": 0.05}} for i in range(18)}
s2["a"] = {"cite": {"n": 6, "pd": 0.6}}; s2["b"] = {"cite": {"n": 12, "pd": 0.01}}
cut = K.threshold(s2)
check(cut == 0.1 and K.is_hot(s2["a"], cut) and K.is_hot(s2["b"], cut) and not K.is_hot(s2["0"], cut), f"hot rule cut={cut}")
print(f"test_citations: all {ok} checks passed")
