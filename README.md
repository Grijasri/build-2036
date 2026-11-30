# SchemeSaathi
Guidance tool for Indian government schemes. Independent hackathon project. Not an official government website.

## Run
    pip install -r requirements.txt
    python seed.py
    python app.py        # http://localhost:5000
    python -m pytest -q

## Architecture
```mermaid
flowchart LR
  B[Browser: HTML/CSS/JS] -->|JSON + X-Requested-With| F[Flask app.py]
  F --> E[engine.py rule engine]
  F --> D[(SQLite)]
  E --> D
```
Rules are rows in `eligibility_rules` and interpreted by `engine.py` (no eval). Missing data, unverified rules or schemes with no rules never give "Likely eligible".

## Scheme data: UNVERIFIED
`seed.py` holds 8 draft records (PM-KISAN, PM-JAY, Central Sector Scholarship, PM SVANidhi, PM Mudra, Atal Pension, PM Ujjwala, Sukanya Samriddhi) with portal URLs only. Benefits, rules, documents and steps are generic placeholders marked unverified and `last_checked` is empty. Read each official portal, update `seed.py`, set `verified=1` and `last_checked`. Until then results show "Need more information".

## AI mode
Set `GEMINI_API_KEY` and `GEMINI_MODEL` in `.env` (export them or use your shell). With consent ticked, the assistant uses Gemini function calling with 7 tools (max 6 per message). The rule engine decides eligibility. Without a key, without consent, or if the API fails, the app shows guided mode.

## Admin
Set `ADMIN_USERNAME` and `ADMIN_PASSWORD`, run `python seed.py`, then open `#/admin`. The panel edits schemes and, under each scheme, its rules, documents and steps (rule values are typed as JSON).

## Limitations
Gemini mode was run only against a scripted stand-in, not the live API. No browser test run. Rate limits are per client address (SQLite-backed), so users behind one shared address share a limit. Scheme details are unverified drafts.

## Future scope
Voice, regional languages, retrieval over official documents, more states.

## 2-minute demo
1. Home: click Find My Schemes. 2. Tick consent, answer Farmer, skip income. 3. See results with reasons and status icons. 4. Open PM-KISAN, note the unverified banner, save it. 5. My checklist: tick a document. 6. Privacy: Delete my data.
