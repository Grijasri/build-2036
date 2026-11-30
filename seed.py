"""Seed script (safe to re-run). ALL scheme details below are UNVERIFIED drafts:
check each against its official portal, then set verified=1 and last_checked."""
import json, os, sqlite3

SCHEMA = """
PRAGMA foreign_keys=ON;
CREATE TABLE IF NOT EXISTS schemes(id INTEGER PRIMARY KEY, name TEXT NOT NULL, category TEXT NOT NULL, benefit TEXT, overview TEXT, official_url TEXT, source_url TEXT, last_checked TEXT, verified INTEGER DEFAULT 0);
CREATE TABLE IF NOT EXISTS eligibility_rules(id INTEGER PRIMARY KEY, scheme_id INTEGER NOT NULL REFERENCES schemes(id) ON DELETE CASCADE, group_id INTEGER DEFAULT 0, group_logic TEXT DEFAULT 'AND', field TEXT NOT NULL, op TEXT NOT NULL, value TEXT NOT NULL, is_exclusion INTEGER DEFAULT 0, verified INTEGER DEFAULT 0, label TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS documents(id INTEGER PRIMARY KEY, scheme_id INTEGER NOT NULL REFERENCES schemes(id) ON DELETE CASCADE, name TEXT NOT NULL, verified INTEGER DEFAULT 0);
CREATE TABLE IF NOT EXISTS application_steps(id INTEGER PRIMARY KEY, scheme_id INTEGER NOT NULL REFERENCES schemes(id) ON DELETE CASCADE, step_no INTEGER NOT NULL, text TEXT NOT NULL, verified INTEGER DEFAULT 0);
CREATE TABLE IF NOT EXISTS user_profiles(user_id TEXT PRIMARY KEY, data TEXT NOT NULL DEFAULT '{}', created_at TEXT DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS saved_schemes(user_id TEXT NOT NULL REFERENCES user_profiles(user_id) ON DELETE CASCADE, scheme_id INTEGER NOT NULL REFERENCES schemes(id) ON DELETE CASCADE, PRIMARY KEY(user_id, scheme_id));
CREATE TABLE IF NOT EXISTS checklist_progress(user_id TEXT NOT NULL REFERENCES user_profiles(user_id) ON DELETE CASCADE, document_id INTEGER NOT NULL REFERENCES documents(id) ON DELETE CASCADE, done INTEGER DEFAULT 0, PRIMARY KEY(user_id, document_id));
CREATE TABLE IF NOT EXISTS admins(id INTEGER PRIMARY KEY, username TEXT UNIQUE NOT NULL, password_hash TEXT NOT NULL);
"""
STEPS = ["Open the official portal linked on this page.", "Read the eligibility and document sections on the portal.", "Follow the application instructions shown there and submit on the portal yourself."]
DOCS = ["Proof of identity (do not type ID numbers in this app)", "Proof of address"]
# name, category, rule (field, op, value, label), official portal
S = [
 ("PM-KISAN", "Farmers", ("occupation", "equals", "Farmer", "Occupation is farmer"), "https://pmkisan.gov.in"),
 ("Ayushman Bharat PM-JAY", "Health", None, "https://pmjay.gov.in"),
 ("Central Sector Scholarship", "Students", ("occupation", "equals", "Student", "Occupation is student"), "https://scholarships.gov.in"),
 ("PM Mudra Yojana", "Business", ("occupation", "in_list", ["Self-employed", "Street vendor"], "Occupation is self-employed or street vendor"), "https://www.mudra.org.in"),
 ("Atal Pension Yojana", "Senior Citizens", ("age", "min", 18, "Age is at least 18 (upper limit unverified)"), "https://www.jansuraksha.gov.in"),
 ("PM Ujjwala Yojana", "Women", ("gender", "equals", "Female", "Applicant is a woman"), "https://www.pmuy.gov.in"),
 ("Sukanya Samriddhi Yojana", "Women", ("age", "max", 10, "Girl child aged 10 or under (rule unverified)"), "https://www.indiapost.gov.in"),
 ("PM SVANidhi", "Business", ("occupation", "equals", "Street vendor", "Occupation is street vendor"), "https://pmsvanidhi.mohua.gov.in"),
]
def run():
    c = sqlite3.connect(os.environ.get("DB_PATH", "schemesaathi.db")); c.executescript(SCHEMA)
    for n, cat, rule, url in S:
        if c.execute("SELECT 1 FROM schemes WHERE name=?", (n,)).fetchone(): continue
        i = c.execute("INSERT INTO schemes(name,category,benefit,overview,official_url,source_url) VALUES(?,?,?,?,?,?)",
            (n, cat, "Unverified: see the official portal for current benefits.", "Unverified draft record. Confirm details on the official portal.", url, url)).lastrowid
        if rule: c.execute("INSERT INTO eligibility_rules(scheme_id,field,op,value,verified,label) VALUES(?,?,?,?,0,?)", (i, rule[0], rule[1], json.dumps(rule[2]), rule[3]))
        for d in DOCS: c.execute("INSERT INTO documents(scheme_id,name) VALUES(?,?)", (i, d))
        for k, t in enumerate(STEPS, 1): c.execute("INSERT INTO application_steps(scheme_id,step_no,text) VALUES(?,?,?)", (i, k, t))
    u, p = os.environ.get("ADMIN_USERNAME"), os.environ.get("ADMIN_PASSWORD")
    if u and p:
        from werkzeug.security import generate_password_hash
        c.execute("INSERT INTO admins(username,password_hash) VALUES(?,?) ON CONFLICT(username) DO UPDATE SET password_hash=excluded.password_hash", (u, generate_password_hash(p)))
    c.commit(); c.close()
if __name__ == "__main__":
    run(); print("Seeded")
