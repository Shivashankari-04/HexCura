"""End-to-end smoke test against a RUNNING stack (API + Supabase Postgres, seeded).

    python scripts/verify.py [http://localhost:8000]

Checks the four minimum-scope items plus the innovations and prints PASS/FAIL per check.
"""
import sys

import httpx

BASE = sys.argv[1] if len(sys.argv) > 1 else "http://localhost:8000"
results: list[tuple[str, bool, str]] = []


def check(name: str, fn):
    try:
        ok, detail = fn()
    except Exception as exc:  # noqa: BLE001
        ok, detail = False, f"{type(exc).__name__}: {exc}"
    results.append((name, ok, detail))
    print(("PASS" if ok else "FAIL"), "-", name, "-", detail)


def login(email: str) -> dict:
    r = httpx.post(f"{BASE}/auth/login", json={"email": email, "password": "demo1234"}, timeout=30)
    r.raise_for_status()
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


def get(path: str, h: dict, **kw):
    r = httpx.get(f"{BASE}{path}", headers=h, timeout=60, **kw)
    r.raise_for_status()
    return r.json()


def post(path: str, h: dict, body=None):
    r = httpx.post(f"{BASE}{path}", headers=h, json=body or {}, timeout=60)
    return r


coord, clin = login("coordinator@demo"), login("clinician@demo")
state: dict = {}

check("health (api + database + documents)", lambda: (
    (h := get("/health", coord)) and h["database"] == "ok" and h["documents"] == "ok", str(h)))


def c1():
    card = get("/model/card", coord)
    return card["metrics"]["auroc"] > 0.55, f"AUROC={card['metrics']['auroc']} PR-AUC={card['metrics']['pr_auc']} model={card['model']}"


check("1. model trained & scoring", c1)


def c2():
    wl = get("/worklist?limit=50", coord)
    state["wl"] = wl["items"]
    p = wl["items"][0]
    ex = get(f"/patients/{p['id']}/explanation", coord)
    state["pid"] = p["id"]
    return len(ex["drivers"]) >= 3, f"{p['name']}: {ex['summary'][:100]}"


check("2. per-patient drivers", c2)
check("3. prioritised worklist + interventions", lambda: (
    state["wl"] == sorted(state["wl"], key=lambda x: -x["priority"]) and any(i["interventions"] for i in state["wl"]),
    f"{len(state['wl'])} items, sorted by priority, top={state['wl'][0]['priority']}"))


def c4():
    q = get("/reviews/queue", clin)
    if not q:
        return False, "review queue empty (re-seed?)"
    pid = q[0]["patient_id"]
    ivs = get(f"/patients/{pid}/interventions", coord)
    blocked = httpx.patch(f"{BASE}/interventions/{ivs[0]['id']}", headers=coord, json={"status": "active"}, timeout=30)
    bad = post("/reviews", clin, {"patient_id": pid, "decision": "reject"})
    ok_r = post("/reviews", clin, {"patient_id": pid, "decision": "approve"})
    allowed = httpx.patch(f"{BASE}/interventions/{ivs[0]['id']}", headers=coord, json={"status": "active"}, timeout=30)
    fus = get("/followups", coord)
    ok = blocked.status_code == 409 and bad.status_code == 422 and ok_r.status_code == 200 and allowed.status_code == 200 and len(fus) > 0
    return ok, f"gate={blocked.status_code}->{allowed.status_code}, reject-no-comment={bad.status_code}, followups={len(fus)}"


check("4. clinician review gate + follow-up tracking", c4)


def c5():
    pid = state["pid"]
    ivs = get(f"/patients/{pid}/interventions", coord)
    w = post(f"/patients/{pid}/whatif", coord, {"catalog_ids": [i["catalog_id"] for i in ivs[:2]]}).json()
    o = post("/plan/optimize", coord).json()
    return w["absolute_drop"] > 0 and o["count"] > 0, f"what-if drop={w['absolute_drop']}, plan actions={o['count']}"


check("5. what-if + optimizer", c5)
check("6. discharge pack (hi/te/ta) + copilot", lambda: (
    all(post(f"/patients/{state['pid']}/discharge-summary", coord, {"language": l}).json()["sections"] for l in ("hi", "te", "ta"))
    and post("/copilot/chat", coord, {"patient_id": state["pid"], "question": "why high risk?"}).json()["grounded"],
    "ok"))
check("7. analytics (trends/capacity/equity/drivers/audit)", lambda: (
    all(get(p, coord) for p in ("/analytics/trends", "/analytics/capacity", "/analytics/equity", "/analytics/drivers", "/audit")), "ok"))

failed = [r for r in results if not r[1]]
print(f"\n{len(results) - len(failed)}/{len(results)} checks passed")
sys.exit(1 if failed else 0)
