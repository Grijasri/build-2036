import functools, json, os, sqlite3, time, uuid
from flask import Flask, g, jsonify, request, session, send_from_directory
import engine, seed

app = Flask(__name__, static_folder="static")
app.secret_key = os.environ.get("SECRET_KEY") or os.urandom(24)
app.config.update(SESSION_COOKIE_HTTPONLY=True, SESSION_COOKIE_SAMESITE="Lax")
DB = lambda: os.environ.get("DB_PATH", "schemesaathi.db")
QUESTIONS = [
 {"field": "age", "text": "How old are you?", "type": "number", "min": 0, "max": 120},
 {"field": "state", "text": "Which state or union territory do you live in?", "type": "text"},
 {"field": "gender", "text": "What is your gender?", "type": "choice", "options": ["Female", "Male", "Other"]},
 {"field": "occupation", "text": "What do you do?", "type": "choice", "options": ["Student", "Farmer", "Street vendor", "Self-employed", "Salaried", "Other"]},
 {"field": "income", "text": "What is your yearly family income in rupees?", "type": "number", "min": 0, "max": 100000000},
]
FIELDS = {q["field"]: q for q in QUESTIONS}

def db():
    if "db" not in g:
        g.db = sqlite3.connect(DB()); g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys=ON")
    return g.db
@app.teardown_appcontext
def _close(e):
    d = g.pop("db", None)
    if d is not None: d.close()
def ok(data=None, code=200): return jsonify({"ok": True, "data": data}), code
def err(code, status, msg): return jsonify({"ok": False, "error": {"code": code, "message": msg}}), status
def uid():
    if "uid" not in session: session["uid"] = uuid.uuid4().hex
    return session["uid"]
def consented(): return bool(session.get("consent"))

def _rate_con():
    c = sqlite3.connect(DB(), timeout=5)
    c.execute("CREATE TABLE IF NOT EXISTS rate_hits(k TEXT NOT NULL, t REAL NOT NULL)"); c.execute("CREATE INDEX IF NOT EXISTS rate_k ON rate_hits(k,t)")
    return c
def reset_rates():
    c = _rate_con(); c.execute("DELETE FROM rate_hits"); c.commit(); c.close()
def rate(name, n, per=60):
    """Sliding-window limit per client address, stored in SQLite so it survives restarts and is shared by workers."""
    def deco(f):
        @functools.wraps(f)
        def w(*a, **k):
            key, now, c = f"{request.remote_addr}|{name}", time.time(), _rate_con()
            try:
                c.execute("DELETE FROM rate_hits WHERE t<?", (now - 3600,))
                if c.execute("SELECT COUNT(*) FROM rate_hits WHERE k=? AND t>?", (key, now - per)).fetchone()[0] >= n:
                    c.commit(); r = err("rate_limited", 429, "Too many requests. Wait a minute and try again.")
                    return r[0], 429, {"Retry-After": str(per)}
                c.execute("INSERT INTO rate_hits VALUES(?,?)", (key, now)); c.commit()
            finally: c.close()
            return f(*a, **k)
        return w
    return deco

@app.before_request
def csrf():
    if request.method in ("POST", "PUT", "DELETE") and request.headers.get("X-Requested-With") != "fetch":
        return err("csrf", 403, "Missing request header.")
@app.after_request
def headers(r):
    r.headers["Content-Security-Policy"] = "default-src 'self'; style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; font-src https://fonts.gstatic.com; img-src 'self' data:"
    r.headers["X-Content-Type-Options"] = "nosniff"; r.headers["X-Frame-Options"] = "DENY"
    return r

def get_profile():
    if not consented(): return session.get("tmp", {})
    r = db().execute("SELECT data FROM user_profiles WHERE user_id=?", (uid(),)).fetchone()
    return json.loads(r["data"]) if r else {}
def set_profile(p):
    if not consented(): session["tmp"] = p; return
    db().execute("INSERT INTO user_profiles(user_id,data) VALUES(?,?) ON CONFLICT(user_id) DO UPDATE SET data=excluded.data", (uid(), json.dumps(p)))
    db().commit()

def rules_for(sid):
    rows = db().execute("SELECT * FROM eligibility_rules WHERE scheme_id=?", (sid,)).fetchall()
    return [{**dict(r), "value": json.loads(r["value"])} for r in rows]
def evaluate(sid): return engine.check(rules_for(sid), get_profile())

@app.get("/")
def index(): return send_from_directory("static", "index.html")
@app.get("/api/questions")
def questions(): return ok(QUESTIONS)
@app.post("/api/consent")
def consent():
    session["consent"] = bool((request.get_json(silent=True) or {}).get("consent"))
    if session["consent"]: set_profile(session.pop("tmp", {}))
    return ok({"consent": session["consent"]})
@app.get("/api/profile")
def profile(): return ok({"profile": get_profile(), "consent": consented()})
def apply_profile(body):
    """Validate and merge profile fields. Returns (profile, None) or (None, message)."""
    p = get_profile()
    for k, v in body.items():
        q = FIELDS.get(k)
        if not q: return None, f"Unknown field: {k}"
        if v is None: p.pop(k, None); continue
        if q["type"] == "number":
            if isinstance(v, bool) or not isinstance(v, (int, float)) or not q["min"] <= v <= q["max"]:
                return None, f"{k} must be a number between {q['min']} and {q['max']}."
        elif q["type"] == "choice":
            if v not in q["options"]: return None, f"{k} must be one of the listed options."
        elif not isinstance(v, str) or not v.strip() or len(v) > 60 or sum(ch.isdigit() for ch in v) > 5:
            return None, "Enter a short text. Do not type ID or bank numbers."
        p[k] = v.strip() if isinstance(v, str) else v
    set_profile(p); return p, None
@app.put("/api/profile")
@rate("profile", 60)
def put_profile():
    body = request.get_json(silent=True)
    if not isinstance(body, dict): return err("bad_request", 400, "Send a JSON object.")
    p, e = apply_profile(body)
    return err("validation", 422, e) if e else ok(p)

@app.get("/api/schemes")
def schemes():
    q = f"%{request.args.get('q', '')[:60]}%"; cat = request.args.get("category", "")
    rows = db().execute("SELECT * FROM schemes WHERE (name LIKE ? OR benefit LIKE ?) AND (?='' OR category=?) ORDER BY name", (q, q, cat, cat)).fetchall()
    out = []
    for r in rows:
        e = evaluate(r["id"]); out.append({**dict(r), "eligibility": e})
    return ok(out)
@app.get("/api/schemes/<int:sid>")
def scheme(sid):
    r = db().execute("SELECT * FROM schemes WHERE id=?", (sid,)).fetchone()
    if not r: return err("not_found", 404, "Scheme not found.")
    done = {x["document_id"] for x in db().execute("SELECT document_id FROM checklist_progress WHERE user_id=? AND done=1", (uid(),))} if consented() else set()
    docs = [{**dict(d), "done": d["id"] in done} for d in db().execute("SELECT * FROM documents WHERE scheme_id=?", (sid,))]
    steps = [dict(s) for s in db().execute("SELECT * FROM application_steps WHERE scheme_id=? ORDER BY step_no", (sid,))]
    rules = [{"label": x["label"], "exclusion": bool(x["is_exclusion"]), "verified": bool(x["verified"])} for x in rules_for(sid)]
    saved = consented() and bool(db().execute("SELECT 1 FROM saved_schemes WHERE user_id=? AND scheme_id=?", (uid(), sid)).fetchone())
    return ok({**dict(r), "documents": docs, "steps": steps, "rules": rules, "saved": saved, "eligibility": evaluate(sid)})
@app.get("/api/schemes/<int:sid>/eligibility")
def elig(sid):
    if not db().execute("SELECT 1 FROM schemes WHERE id=?", (sid,)).fetchone(): return err("not_found", 404, "Scheme not found.")
    return ok(evaluate(sid))

def need_consent():
    if not consented() or not db().execute("SELECT 1 FROM user_profiles WHERE user_id=?", (uid(),)).fetchone():
        set_profile(get_profile()) if consented() else None
        if not consented(): return err("consent_required", 409, "Allow saving on this device to use this feature.")
@app.get("/api/saved")
def saved():
    if (e := need_consent()): return e
    rows = db().execute("SELECT s.id,s.name,s.category FROM saved_schemes v JOIN schemes s ON s.id=v.scheme_id WHERE v.user_id=?", (uid(),)).fetchall()
    out = []
    for r in rows:
        docs = db().execute("SELECT d.id,d.name,COALESCE(c.done,0) done FROM documents d LEFT JOIN checklist_progress c ON c.document_id=d.id AND c.user_id=? WHERE d.scheme_id=?", (uid(), r["id"])).fetchall()
        out.append({**dict(r), "documents": [dict(d) for d in docs]})
    return ok(out)
@app.post("/api/saved/<int:sid>")
def save(sid):
    if (e := need_consent()): return e
    if not db().execute("SELECT 1 FROM schemes WHERE id=?", (sid,)).fetchone(): return err("not_found", 404, "Scheme not found.")
    db().execute("INSERT OR IGNORE INTO saved_schemes VALUES(?,?)", (uid(), sid)); db().commit(); return ok({"saved": True}, 201)
@app.delete("/api/saved/<int:sid>")
def unsave(sid):
    if (e := need_consent()): return e
    db().execute("DELETE FROM saved_schemes WHERE user_id=? AND scheme_id=?", (uid(), sid)); db().commit(); return ok({"saved": False})
@app.post("/api/checklist")
def tick():
    if (e := need_consent()): return e
    b = request.get_json(silent=True) or {}
    if not isinstance(b.get("document_id"), int) or not isinstance(b.get("done"), bool): return err("validation", 422, "document_id and done are required.")
    if not db().execute("SELECT 1 FROM documents WHERE id=?", (b["document_id"],)).fetchone(): return err("not_found", 404, "Document not found.")
    db().execute("INSERT INTO checklist_progress VALUES(?,?,?) ON CONFLICT(user_id,document_id) DO UPDATE SET done=excluded.done", (uid(), b["document_id"], int(b["done"]))); db().commit()
    return ok(b)
@app.delete("/api/data")
@rate("delete", 5)
def delete_data():
    db().execute("DELETE FROM user_profiles WHERE user_id=?", (uid(),)); db().commit(); session.clear(); return ok({"deleted": True})


# ---------- rate limiting (in-memory, per client address) ----------
import functools, hmac, time
from werkzeug.security import check_password_hash
import agent

# ---------- agent ----------
_chat = {}
def run_tool(name, a):
    """Executes a model-requested tool. The user comes from the session, never from model arguments."""
    if not isinstance(a, dict): return {"error": "Bad arguments."}
    sid = a.get("scheme_id")
    if name != "update_profile" and name != "search_schemes" and not isinstance(sid, (int, float)): return {"error": "scheme_id is required."}
    sid = int(sid) if sid is not None else None
    if name == "update_profile":
        p, e = apply_profile({k: v for k, v in a.items() if k in FIELDS}); return {"error": e} if e else {"profile": p}
    if name == "search_schemes":
        q, c = str(a.get("query", ""))[:60], str(a.get("category", ""))[:30]
        rows = db().execute("SELECT id,name,category,benefit FROM schemes WHERE (name LIKE ? OR benefit LIKE ?) AND (?='' OR category=?)", (f"%{q}%", f"%{q}%", c, c)).fetchall()
        return {"schemes": [{**dict(r), "eligibility": evaluate(r["id"])} for r in rows][:8]}
    r = db().execute("SELECT * FROM schemes WHERE id=?", (sid,)).fetchone()
    if not r: return {"error": "Scheme not found."}
    if name == "check_eligibility": return evaluate(sid)
    if name == "get_scheme_details":
        return {"name": r["name"], "overview": r["overview"], "benefit": r["benefit"], "official_url": r["official_url"], "source_url": r["source_url"],
                "last_checked": r["last_checked"] or "not yet checked", "record_verified": bool(r["verified"]), "rules": [x["label"] for x in rules_for(sid)]}
    if name == "get_checklist": return {"documents": [d["name"] for d in db().execute("SELECT name FROM documents WHERE scheme_id=?", (sid,))]}
    if name == "get_application_steps": return {"steps": [d["text"] for d in db().execute("SELECT text FROM application_steps WHERE scheme_id=? ORDER BY step_no", (sid,))]}
    if name == "save_scheme":
        if a.get("user_requested") is not True: return {"error": "Only save when the user asks."}
        if not consented(): return {"error": "The user has not allowed saving."}
        set_profile(get_profile()); db().execute("INSERT OR IGNORE INTO saved_schemes VALUES(?,?)", (uid(), sid)); db().commit(); return {"saved": True}
    return {"error": "Unknown tool."}

@app.get("/api/status")
def status(): return ok({"ai": bool(os.environ.get("GEMINI_API_KEY") and os.environ.get("GEMINI_MODEL"))})
@app.post("/api/chat")
@rate("chat", 20)
def chat():
    m = (request.get_json(silent=True) or {}).get("message")
    if not isinstance(m, str) or not 1 <= len(m.strip()) <= 500: return err("validation", 422, "Send a message of 1 to 500 characters.")
    if agent.SENSITIVE.search(m):
        return ok({"mode": "ai", "steps": [], "reply": "Please do not share Aadhaar, PAN, OTP, passwords or bank details. I do not need them. Your message was not sent to the AI service."})
    if not consented(): return ok({"mode": "guided", "reason": "Allow saving to use the AI assistant. Guided mode is on."})
    if not (os.environ.get("GEMINI_API_KEY") and os.environ.get("GEMINI_MODEL")): return ok({"mode": "guided", "reason": "AI service is not configured. Guided mode is on."})
    hist = _chat.setdefault(uid(), [])
    try:
        reply, steps = agent.run(m.strip(), hist, run_tool)
        reply, quick = agent.split_options(reply)
    except Exception as e:
        app.logger.warning("agent failed: %s", type(e).__name__)
        return ok({"mode": "guided", "reason": "The AI service is not responding. Guided mode is on."})
    hist += [("user", m.strip()), ("model", reply)]; del hist[:-20]
    return ok({"mode": "ai", "reply": reply, "steps": steps, "quick": quick})
@app.post("/api/chat/reset")
def chat_reset(): _chat.pop(uid(), None); return ok({"reset": True})

# ---------- admin ----------
TABLES = {"schemes": ("schemes", ["name", "category", "benefit", "overview", "official_url", "source_url", "last_checked", "verified"]),
  "documents": ("documents", ["scheme_id", "name", "verified"]), "steps": ("application_steps", ["scheme_id", "step_no", "text", "verified"]),
  "rules": ("eligibility_rules", ["scheme_id", "group_id", "group_logic", "field", "op", "value", "is_exclusion", "verified", "label"])}
def admin_only(f):
    @functools.wraps(f)
    def w(*a, **k):
        if not session.get("admin"): return err("unauthorized", 401, "Admin login required.")
        return f(*a, **k)
    return w
@app.post("/api/admin/login")
@rate("login", 5)
def login():
    b = request.get_json(silent=True) or {}
    r = db().execute("SELECT * FROM admins WHERE username=?", (str(b.get("username", ""))[:60],)).fetchone()
    if not r or not check_password_hash(r["password_hash"], str(b.get("password", ""))[:200]): return err("unauthorized", 401, "Wrong username or password.")
    session["admin"] = True; return ok({"admin": True})
@app.post("/api/admin/logout")
def logout(): session.pop("admin", None); return ok({"admin": False})
def clean(kind, b, partial):
    cols = TABLES[kind][1]; out = {}
    for c in cols:
        if c not in b:
            if partial or c in ("verified", "last_checked", "overview", "benefit", "source_url", "group_id", "group_logic", "is_exclusion"): continue
            return None, f"{c} is required."
        v = b[c]
        if c in ("scheme_id", "step_no", "group_id") or c in ("verified", "is_exclusion"):
            if isinstance(v, bool): v = int(v)
            if not isinstance(v, int): return None, f"{c} must be a whole number."
        elif c == "value": v = json.dumps(v)
        elif not isinstance(v, str) or len(v) > 2000 or (c in ("name", "label", "field", "text", "category", "official_url") and not v.strip()): return None, f"{c} must be non-empty text under 2000 characters."
        if c == "op" and v not in engine.OPS: return None, "op must be one of " + ", ".join(engine.OPS)
        if c == "group_logic" and v not in ("AND", "OR"): return None, "group_logic must be AND or OR."
        if c in ("official_url", "source_url") and v and not v.startswith("https://"): return None, f"{c} must start with https://"
        if c == "field" and v not in FIELDS: return None, "field must be one of: " + ", ".join(FIELDS)
        out[c] = v
    if kind == "rules" and "op" in out and "value" in b:
        need = {"min": (int, float), "max": (int, float), "in_list": list, "boolean": bool}.get(out["op"]); val = b["value"]
        if need and (not isinstance(val, need) or (out["op"] in ("min", "max") and isinstance(val, bool))): return None, "value does not match the operator."
    return out, None
@app.get("/api/admin/<kind>")
@admin_only
def a_list(kind):
    if kind not in TABLES: return err("not_found", 404, "Unknown resource.")
    sid = request.args.get("scheme_id", type=int); t = TABLES[kind][0]
    rows = db().execute(f"SELECT * FROM {t}" + (" WHERE scheme_id=?" if sid and kind != "schemes" else ""), (sid,) if sid and kind != "schemes" else ()).fetchall()
    return ok([dict(r) for r in rows])
@app.post("/api/admin/<kind>")
@rate("admin_write", 60)
@admin_only
def a_create(kind):
    if kind not in TABLES: return err("not_found", 404, "Unknown resource.")
    d, e = clean(kind, request.get_json(silent=True) or {}, False)
    if e: return err("validation", 422, e)
    try:
        i = db().execute(f"INSERT INTO {TABLES[kind][0]}({','.join(d)}) VALUES({','.join('?' * len(d))})", list(d.values())).lastrowid; db().commit()
    except sqlite3.IntegrityError:
        db().rollback(); return err("conflict", 409, "Invalid reference or duplicate.")
    return ok({"id": i}, 201)
@app.put("/api/admin/<kind>/<int:i>")
@rate("admin_write", 60)
@admin_only
def a_update(kind, i):
    if kind not in TABLES: return err("not_found", 404, "Unknown resource.")
    d, e = clean(kind, request.get_json(silent=True) or {}, True)
    if e: return err("validation", 422, e)
    if not d: return err("validation", 422, "Nothing to update.")
    n = db().execute(f"UPDATE {TABLES[kind][0]} SET {','.join(k + '=?' for k in d)} WHERE id=?", [*d.values(), i]).rowcount; db().commit()
    return ok({"id": i}) if n else err("not_found", 404, "Record not found.")
@app.delete("/api/admin/<kind>/<int:i>")
@rate("admin_write", 60)
@admin_only
def a_delete(kind, i):
    if kind not in TABLES: return err("not_found", 404, "Unknown resource.")
    n = db().execute(f"DELETE FROM {TABLES[kind][0]} WHERE id=?", (i,)).rowcount; db().commit()
    return ok({"deleted": i}) if n else err("not_found", 404, "Record not found.")

if __name__ == "__main__":
    seed.run(); app.run(debug=False, port=int(os.environ.get("PORT", 5000)))
