import os, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
import pytest, engine
H = {"X-Requested-With": "fetch"}
def R(f, op, v, ex=0, ver=1, g=0, logic="AND"): return {"field": f, "op": op, "value": v, "is_exclusion": ex, "verified": ver, "group_id": g, "group_logic": logic, "label": f}
def st(rules, p): return engine.check(rules, p)["status"]

def test_min_boundaries():
    r = [R("age", "min", 18)]
    assert st(r, {"age": 18}) == "Likely eligible" and st(r, {"age": 17}) == "Not eligible"
def test_max_boundaries():
    r = [R("income", "max", 100)]
    assert st(r, {"income": 100}) == "Likely eligible" and st(r, {"income": 101}) == "Not eligible"
def test_equals_in_list_boolean():
    assert st([R("g", "equals", "F")], {"g": "F"}) == "Likely eligible"
    assert st([R("s", "in_list", ["A", "B"])], {"s": "C"}) == "Not eligible"
    assert st([R("owns", "boolean", True)], {"owns": True}) == "Likely eligible"
def test_missing_never_likely():
    assert st([R("age", "min", 18)], {}) == "Need more information"
def test_unverified_never_likely():
    assert st([R("age", "min", 18, ver=0)], {"age": 30}) == "Need more information"
    assert st([], {"age": 30}) == "Need more information"
def test_exclusion():
    r = [R("occupation", "equals", "Salaried", ex=1)]
    assert st(r, {"occupation": "Salaried"}) == "Not eligible" and st(r, {"occupation": "Farmer"}) == "Likely eligible"
def test_or_group():
    r = [R("a", "equals", 1, g=1, logic="OR"), R("b", "equals", 1, g=1, logic="OR")]
    assert st(r, {"a": 1, "b": 0}) == "Likely eligible" and st(r, {"a": 0, "b": 0}) == "Not eligible" and st(r, {"a": 0}) == "Need more information"
def test_no_eval():
    assert st([R("x", "__import__('os')", 1)], {"x": 1}) == "Need more information"

@pytest.fixture
def client(monkeypatch):
    f = tempfile.NamedTemporaryFile(suffix=".db", delete=False); f.close()
    monkeypatch.setenv("DB_PATH", f.name)
    import seed, app as a; seed.run(); a.app.config["TESTING"] = True
    yield a.app.test_client(); os.unlink(f.name)
def test_csrf_header(client): assert client.put("/api/profile", json={"age": 20}).status_code == 403
def test_validation(client):
    assert client.put("/api/profile", json={"age": -1}, headers=H).status_code == 422
    assert client.put("/api/profile", json={"hack": 1}, headers=H).status_code == 422
    assert client.put("/api/profile", json={"state": "1234567890123"}, headers=H).status_code == 422
def test_guided_flow_without_ai(client):
    client.put("/api/profile", json={"occupation": "Farmer"}, headers=H)
    s = client.get("/api/schemes?q=KISAN").get_json()["data"][0]
    assert s["eligibility"]["status"] == "Need more information"  # rule is unverified
    assert client.get("/api/schemes/9999").status_code == 404
def test_save_needs_consent_then_works(client):
    assert client.post("/api/saved/1", headers=H).status_code == 409
    client.post("/api/consent", json={"consent": True}, headers=H)
    assert client.post("/api/saved/1", headers=H).status_code == 201
    assert len(client.get("/api/saved").get_json()["data"]) == 1
    assert client.post("/api/checklist", json={"document_id": 1, "done": True}, headers=H).status_code == 200
def test_isolation_and_delete(client):
    client.post("/api/consent", json={"consent": True}, headers=H); client.post("/api/saved/1", headers=H)
    other = client.application.test_client()
    other.post("/api/consent", json={"consent": True}, headers=H)
    assert other.get("/api/saved").get_json()["data"] == []
    assert client.delete("/api/data", headers=H).status_code == 200
    assert client.get("/api/profile").get_json()["data"]["profile"] == {}

# ---------- agent, rate limit, admin ----------
import agent
def test_sensitive_blocked_before_ai(client, monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "k"); monkeypatch.setenv("GEMINI_MODEL", "m")
    client.post("/api/consent", json={"consent": True}, headers=H)
    called = []; monkeypatch.setattr(agent, "run", lambda *a, **k: called.append(1))
    r = client.post("/api/chat", json={"message": "my aadhaar is 1234 5678 9012"}, headers=H).get_json()["data"]
    assert "do not share" in r["reply"].lower() and not called
def test_chat_guided_without_key_or_consent(client, monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    assert client.post("/api/chat", json={"message": "hi"}, headers=H).get_json()["data"]["mode"] == "guided"
    client.post("/api/consent", json={"consent": True}, headers=H)
    assert client.post("/api/chat", json={"message": "hi"}, headers=H).get_json()["data"]["mode"] == "guided"
def test_chat_falls_back_when_ai_fails(client, monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "k"); monkeypatch.setenv("GEMINI_MODEL", "m")
    client.post("/api/consent", json={"consent": True}, headers=H)
    def boom(*a, **k): raise RuntimeError("x")
    monkeypatch.setattr(agent, "run", boom)
    assert client.post("/api/chat", json={"message": "hi"}, headers=H).get_json()["data"]["mode"] == "guided"
def fake(script):
    it = iter(script); return lambda h, m, t: next(it)
def test_agent_loop_uses_tool_results_and_caps_calls(client):
    import app as a
    with a.app.test_request_context(headers=H):
        a.session["consent"] = True
        calls = [("check_eligibility", {"scheme_id": 1})] * 10
        script = [("", calls, "raw")] * 3 + [("done", [], "raw")]
        reply, steps = agent.run("hi", [], a.run_tool, step=fake(script))
        assert len(steps) == agent.MAX_CALLS
def test_agent_tools_are_safe(client):
    import app as a
    with a.app.test_request_context(headers=H):
        a.session["consent"] = True
        assert "error" in a.run_tool("save_scheme", {"scheme_id": 1, "user_requested": False})
        assert a.run_tool("save_scheme", {"scheme_id": 1, "user_requested": True, "user_id": "someone-else"}) == {"saved": True}
        assert "error" in a.run_tool("update_profile", {"age": 500})
        assert "error" in a.run_tool("drop_tables", {"scheme_id": 1})
        assert a.run_tool("check_eligibility", {"scheme_id": 1})["status"] == "Need more information"
def test_login_rate_limit(client):
    import app as a; a.reset_rates()
    codes = [client.post("/api/admin/login", json={"username": "x", "password": "y"}, headers=H).status_code for _ in range(6)]
    assert codes[:5] == [401] * 5 and codes[5] == 429
def test_admin_flow(client, monkeypatch):
    import app as a, seed; a.reset_rates()
    monkeypatch.setenv("ADMIN_USERNAME", "boss"); monkeypatch.setenv("ADMIN_PASSWORD", "s3cret-pass"); seed.run()
    assert client.get("/api/admin/schemes").status_code == 401
    assert client.post("/api/admin/login", json={"username": "boss", "password": "bad"}, headers=H).status_code == 401
    assert client.post("/api/admin/login", json={"username": "boss", "password": "s3cret-pass"}, headers=H).status_code == 200
    sid = client.post("/api/admin/schemes", json={"name": "T", "category": "Health", "official_url": "https://example.gov.in"}, headers=H).get_json()["data"]["id"]
    assert client.post("/api/admin/rules", json={"scheme_id": sid, "field": "age", "op": "eval", "value": 1, "label": "x"}, headers=H).status_code == 422
    assert client.post("/api/admin/rules", json={"scheme_id": sid, "field": "age", "op": "min", "value": 18, "verified": 1, "label": "Age 18+"}, headers=H).status_code == 201
    assert client.put(f"/api/admin/schemes/{sid}", json={"verified": 1}, headers=H).status_code == 200
    assert client.delete(f"/api/admin/schemes/{sid}", headers=H).status_code == 200
    assert client.get(f"/api/admin/rules?scheme_id={sid}").get_json()["data"] == []  # cascade
    assert client.post("/api/admin/schemes", json={"name": "X"}, headers={}).status_code == 403

def test_split_options():
    assert agent.split_options("Which one?\nOPTIONS: Farmer | Student") == ("Which one?", ["Farmer", "Student", "Prefer not to say"])
    assert agent.split_options("Your profile is saved.") == ("Your profile is saved.", [])
    assert agent.split_options("How old are you?")[1] == ["Prefer not to say"]
    assert len(agent.split_options("Q?\nOPTIONS: " + " | ".join("abcdefghij"))[1]) == 7
def test_chat_returns_quick_replies(client, monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "k"); monkeypatch.setenv("GEMINI_MODEL", "m")
    client.post("/api/consent", json={"consent": True}, headers=H)
    monkeypatch.setattr(agent, "run", lambda *a, **k: ("What do you do?\nOPTIONS: Student | Farmer", ["Searching schemes"]))
    d = client.post("/api/chat", json={"message": "hi"}, headers=H).get_json()["data"]
    assert d["reply"] == "What do you do?" and d["quick"] == ["Student", "Farmer", "Prefer not to say"]
def test_rate_limits_persist_and_send_retry_after(client):
    import app as a; a.reset_rates()
    for _ in range(60): assert client.put("/api/profile", json={"age": 30}, headers=H).status_code == 200
    r = client.put("/api/profile", json={"age": 30}, headers=H)
    assert r.status_code == 429 and r.headers["Retry-After"] == "60"
    assert a.app.test_client().put("/api/profile", json={"age": 30}, headers=H).status_code == 429  # new session, same address: stored in SQLite
    a.reset_rates(); assert client.put("/api/profile", json={"age": 30}, headers=H).status_code == 200
def test_delete_data_rate_limit(client):
    import app as a; a.reset_rates()
    codes = [client.delete("/api/data", headers=H).status_code for _ in range(6)]
    assert codes[:5] == [200] * 5 and codes[5] == 429
def test_admin_rules_documents_steps(client, monkeypatch):
    import app as a, seed; a.reset_rates()
    monkeypatch.setenv("ADMIN_USERNAME", "boss"); monkeypatch.setenv("ADMIN_PASSWORD", "s3cret-pass"); seed.run()
    client.post("/api/admin/login", json={"username": "boss", "password": "s3cret-pass"}, headers=H)
    P = lambda k, b: client.post(f"/api/admin/{k}", json=b, headers=H)
    assert P("rules", {"scheme_id": 1, "field": "salary", "op": "min", "value": 1, "label": "x"}).status_code == 422
    assert P("rules", {"scheme_id": 1, "field": "age", "op": "min", "value": "abc", "label": "x"}).status_code == 422
    assert P("rules", {"scheme_id": 1, "field": "age", "op": "in_list", "value": 5, "label": "x"}).status_code == 422
    rid = P("rules", {"scheme_id": 1, "field": "state", "op": "in_list", "value": ["Kerala", "Goa"], "group_id": 2, "group_logic": "OR", "verified": 1, "label": "State is Kerala or Goa"}).get_json()["data"]["id"]
    did = P("documents", {"scheme_id": 1, "name": "Land record", "verified": 0}).get_json()["data"]["id"]
    sid = P("steps", {"scheme_id": 1, "step_no": 9, "text": "Visit portal"}).get_json()["data"]["id"]
    assert P("documents", {"scheme_id": 9999, "name": "x"}).status_code == 409
    assert client.put(f"/api/admin/steps/{sid}", json={"text": "Visit the official portal"}, headers=H).status_code == 200
    assert any(r["id"] == rid for r in client.get("/api/admin/rules?scheme_id=1").get_json()["data"])
    for k, i in (("rules", rid), ("documents", did), ("steps", sid)): assert client.delete(f"/api/admin/{k}/{i}", headers=H).status_code == 200

def test_page_has_no_inline_script_blocked_by_csp(client):
    r = client.get("/"); html = r.get_data(as_text=True)
    assert "<script>" not in html and 'src="/static/app.js"' in html
    assert "script-src" in r.headers["Content-Security-Policy"] or "default-src 'self'" in r.headers["Content-Security-Policy"]
    assert client.get("/static/app.js").status_code == 200
