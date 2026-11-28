from tests.conftest import HIGH, LOW


def _ingest(client, headers, **kw):
    r = client.post("/patients/ingest", json=kw, headers=headers)
    assert r.status_code == 200, r.text
    return r.json()


def test_scoring_and_drivers(client, coord):
    hi = _ingest(client, coord, **HIGH)
    lo = _ingest(client, coord, **LOW)
    assert 0 <= lo["score"] < hi["score"] <= 1
    assert hi["tier"] == "High"
    detail = client.get(f"/patients/{hi['id']}", headers=coord).json()
    assert 1 <= len(detail["drivers"]) <= 5
    assert all(d["text"] for d in detail["drivers"])
    ex = client.get(f"/patients/{hi['id']}/explanation", headers=coord).json()
    assert ex["confidence_interval"][0] <= ex["score"] <= ex["confidence_interval"][1]
    assert ex["why_interventions"]


def test_worklist_order(client, coord):
    for _ in range(3):
        _ingest(client, coord, **HIGH)
    items = client.get("/worklist", headers=coord).json()["items"]
    prios = [i["priority"] for i in items]
    assert prios == sorted(prios, reverse=True) and len(items) >= 3


def test_urgency_increases_as_discharge_nears():
    from app.services.worklist import priority

    assert priority(0.3, 0, False) > priority(0.3, 5, False)
    assert priority(0.3, -1, True) > priority(0.3, -25, True)
    assert priority(0.4, 2, False) > priority(0.2, 2, False)


def test_review_gate(client, coord, clinician):
    p = _ingest(client, coord, **HIGH)
    assert p["review_status"] == "pending"
    ivs = client.get(f"/patients/{p['id']}/interventions", headers=coord).json()
    assert ivs
    blocked = client.patch(f"/interventions/{ivs[0]['id']}", json={"status": "active"}, headers=coord)
    assert blocked.status_code == 409
    # comment required on reject/modify
    bad = client.post("/reviews", json={"patient_id": p["id"], "decision": "reject"}, headers=clinician)
    assert bad.status_code == 422
    # coordinators cannot review
    assert client.post("/reviews", json={"patient_id": p["id"], "decision": "approve"},
                       headers=coord).status_code == 403
    ok = client.post("/reviews", json={"patient_id": p["id"], "decision": "approve"}, headers=clinician)
    assert ok.status_code == 200
    ivs = client.get(f"/patients/{p['id']}/interventions", headers=coord).json()
    allowed = client.patch(f"/interventions/{ivs[0]['id']}", json={"status": "active"}, headers=coord)
    assert allowed.status_code == 200
    audit = client.get("/audit", headers=coord).json()
    assert audit["chain_valid"] and any(a["action"] == "CLINICIAN_APPROVE" for a in audit["items"])


def test_whatif_reduces_risk(client, coord):
    p = _ingest(client, coord, **HIGH)
    ivs = client.get(f"/patients/{p['id']}/interventions", headers=coord).json()
    r = client.post(f"/patients/{p['id']}/whatif", headers=coord,
                    json={"catalog_ids": [i["catalog_id"] for i in ivs[:2]]}).json()
    assert r["after_interventions"]["score"] < r["baseline"]["score"]
    r2 = client.post(f"/patients/{p['id']}/whatif", headers=coord,
                     json={"overrides": {"num_medications": 5, "number_diagnoses": 3}}).json()
    assert r2["after_edits"]["score"] < r2["baseline"]["score"]


def test_optimizer_respects_capacity(client, coord):
    for _ in range(4):
        _ingest(client, coord, **HIGH)
    cap = {k: 0 for k in ("call", "med_review", "pcp_appt", "education", "social_work", "home_visit", "transport")}
    cap["call"] = 2
    plan = client.post("/plan/optimize", json={"capacity": cap}, headers=coord).json()
    assert plan["count"] <= 2 and all(i["resource"] == "call" for i in plan["items"])
    big = client.post("/plan/optimize", json={}, headers=coord).json()
    used = {}
    for i in big["items"]:
        used[i["resource"]] = used.get(i["resource"], 0) + 1
    assert all(used[k] <= big["capacity"][k] for k in used)


def test_followups_and_reminder_fallback(client, coord):
    p = _ingest(client, coord, **HIGH)
    fus = client.get("/followups", params={"patient_id": p["id"]}, headers=coord).json()
    assert len(fus) == 3
    closed = client.patch(f"/followups/{fus[0]['id']}", json={"status": "completed"}, headers=coord)
    assert closed.status_code == 422  # outcome note required
    done = client.patch(f"/followups/{fus[0]['id']}", headers=coord,
                        json={"status": "completed", "outcome_notes": "Reached patient."})
    assert done.status_code == 200
    rem = client.post(f"/followups/{fus[1]['id']}/reminders", headers=coord).json()
    assert rem["source"] == "built-in-fallback" and len(rem["messages"]) == 2
    assert client.post(f"/reminders/{rem['log_id']}/send", headers=coord).json()["status"].startswith("sent")


def test_discharge_pack_languages_and_copilot(client, coord):
    p = _ingest(client, coord, **HIGH)
    for lang in ("en", "hi", "te", "ta"):
        pack = client.post(f"/patients/{p['id']}/discharge-summary", json={"language": lang}, headers=coord).json()
        assert pack["language"] == lang and pack["sections"]
    pub = client.get(f"/public/pack/{pack['token']}", params={"lang": "hi"}).json()
    assert pub["language"] == "hi"
    ans = client.post("/copilot/chat", json={"patient_id": p["id"], "question": "Why is she high risk?"},
                      headers=coord).json()
    assert ans["grounded"] and ans["cited_fields"]


def test_analytics_endpoints(client, coord):
    for path in ("/analytics/kpis", "/analytics/trends", "/analytics/capacity", "/analytics/equity",
                 "/analytics/drivers", "/health"):
        assert client.get(path, headers=coord).status_code == 200, path
