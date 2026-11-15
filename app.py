"""RedefinedHire AI V2 - Milestone 3 prototype slice. SYNTHETIC DATA ONLY."""
import hmac
import os
import sqlite3
from datetime import datetime, timezone

import pandas as pd
import streamlit as st

DB = "redefinedhire.db"
RUBRIC = {  # transparent, job-related behavioral indicators (not personality inference)
    "Conscientiousness": ["prioritized", "checklist", "schedule", "deadline",
                          "double-checked", "followed up", "organized", "planned", "on time"],
    "Learning goal orientation": ["asked for feedback", "learned", "practiced", "new skill",
                                  "trained", "adapted", "mentor", "different approach", "course"],
}
SEED = [  # (name, synthetic group label, conscientiousness answer, learning answer)
 ("Applicant 01", "A", "I prioritized tasks, made a checklist, and double-checked everything before the deadline.", "I asked for feedback, practiced the new skill, and adapted my approach."),
 ("Applicant 02", "A", "I planned my shift, followed up with coworkers, and finished on time.", "I learned the new system from a mentor and practiced daily."),
 ("Applicant 03", "A", "I just did what I could.", "I figured it out eventually."),
 ("Applicant 04", "A", "I made a schedule and stayed organized during a busy holiday rush.", "I took a course and learned new skills."),
 ("Applicant 05", "A", "I helped out where needed.", "I asked for feedback once and adapted."),
 ("Applicant 06", "A", "I prioritized urgent orders and followed up with the manager.", "I trained a coworker and learned a different approach."),
 ("Applicant 07", "B", "I planned ahead, used a checklist, and met every deadline.", "I asked for feedback and practiced until I improved."),
 ("Applicant 08", "B", "I organized my tasks and finished on time.", "I learned from a mentor and adapted."),
 ("Applicant 09", "B", "Things usually work out.", "I do not really need training."),
 ("Applicant 10", "B", "I made a schedule and double-checked the supply order.", "I took a course and practiced the new skill."),
 ("Applicant 11", "B", "I tried my best.", "I asked for feedback and learned a different approach."),
 ("Applicant 12", "B", "I prioritized patient intake tasks and followed up on missing forms.", "I learned a new skill from a mentor."),
]

def now(): return datetime.now(timezone.utc).isoformat(timespec="seconds")

@st.cache_resource
def db():
    c = sqlite3.connect(DB, check_same_thread=False)
    c.executescript("""
    CREATE TABLE IF NOT EXISTS applicants(id INTEGER PRIMARY KEY, name TEXT, grp TEXT, resp_c TEXT, resp_l TEXT);
    CREATE TABLE IF NOT EXISTS decisions(applicant_id INTEGER PRIMARY KEY, ai_rec TEXT, final TEXT,
        override INTEGER, rationale TEXT, reviewer TEXT, ts TEXT);
    CREATE TABLE IF NOT EXISTS audit(ts TEXT, user TEXT, action TEXT, detail TEXT);
    CREATE TABLE IF NOT EXISTS usability(ts TEXT, tester TEXT, task TEXT, seconds REAL, success INTEGER, errors INTEGER, notes TEXT);
    """)
    if c.execute("SELECT COUNT(*) FROM applicants").fetchone()[0] == 0:
        c.executemany("INSERT INTO applicants(name,grp,resp_c,resp_l) VALUES(?,?,?,?)", SEED)
    c.commit()
    return c

def log(action, detail=""):
    db().execute("INSERT INTO audit VALUES(?,?,?,?)", (now(), st.session_state.user, action, detail)); db().commit()

def score(text, words):
    t = text.lower(); hits = [w for w in words if w in t]
    return min(5, 1 + len(hits)), hits

def evaluate(row):
    out, total = {}, 0
    for (comp, words), resp in zip(RUBRIC.items(), (row["resp_c"], row["resp_l"])):
        s, hits = score(resp, words); out[comp] = (s, hits); total += s
    return out, total, ("Advance" if total >= 7 else "Hold")

def get_users():
    """Users from Streamlit secrets, else from environment variables (Replit Secrets)."""
    try:
        u = st.secrets.get("users", None)
        if u:
            return {k: dict(v) for k, v in u.items()}
    except Exception:
        pass
    return {n: {"password": os.environ[e], "role": r} for n, e, r in
            [("reviewer1", "REVIEWER_PW", "reviewer"), ("auditor1", "AUDITOR_PW", "auditor"),
             ("admin1", "ADMIN_PW", "admin")] if os.environ.get(e)}

def login():
    st.title("RedefinedHire AI V2 (synthetic data only)")
    with st.form("login"):
        u = st.text_input("Username"); p = st.text_input("Password", type="password")
        if st.form_submit_button("Sign in"):
            rec = get_users().get(u)
            if rec and hmac.compare_digest(str(rec["password"]), p):
                st.session_state.user, st.session_state.role = u, rec["role"]; log("login"); st.rerun()
            else:
                st.error("Invalid credentials.")

def review_page():
    st.header("Review applicants")
    ap = pd.read_sql("SELECT * FROM applicants", db())
    pick = st.selectbox("Applicant", ap["name"])
    row = ap[ap["name"] == pick].iloc[0]
    res, total, rec = evaluate(row)
    st.subheader("Structured responses and evidence")
    for (comp, (s, hits)), resp in zip(res.items(), (row["resp_c"], row["resp_l"])):
        st.markdown(f"**{comp}** — rule score {s}/5")
        st.write(f"Response: {resp}")
        st.caption("Matched indicators: " + (", ".join(hits) if hits else "none"))
    st.info(f"Decision-support suggestion: **{rec}** (total {total}/10). You make the final decision.")
    final = st.radio("Your decision", ["Advance", "Hold", "Decline"], horizontal=True)
    why = st.text_area("Rationale (required if you differ from the suggestion)")
    if st.button("Save decision"):
        override = int(final != rec)
        if override and not why.strip():
            st.error("Please document a rationale for the override."); return
        db().execute("INSERT OR REPLACE INTO decisions VALUES(?,?,?,?,?,?,?)",
                     (int(row["id"]), rec, final, override, why, st.session_state.user, now())); db().commit()
        log("decision", f"{pick}: suggested={rec} final={final} override={override}"); st.success("Saved and logged.")

def analysis_page():
    st.header("Fairness and validity checks (synthetic data)")
    ap = pd.read_sql("SELECT * FROM applicants", db()); d = pd.read_sql("SELECT * FROM decisions", db())
    if d.empty: st.warning("No decisions saved yet."); return
    m = ap.merge(d, left_on="id", right_on="applicant_id")
    m["total"] = [evaluate(r)[1] for _, r in m.iterrows()]
    st.subheader("Fairness: selection rates by synthetic group")
    t = m.groupby("grp").agg(n=("id", "count"), advanced=("final", lambda s: (s == "Advance").sum()))
    t["rate"] = t["advanced"] / t["n"]; st.dataframe(t)
    if len(t) > 1 and t["rate"].max() > 0:
        ir = t["rate"].min() / t["rate"].max()
        st.write(f"Impact ratio: **{ir:.2f}** " + ("— below .80, investigate further (indicator only, not proof)." if ir < .8 else "— at or above .80."))
    st.caption("Limit: tiny synthetic sample; group labels are never used in scoring.")
    st.subheader("Validity/measurement: system score vs. human decision")
    m["adv"] = (m["final"] == "Advance").astype(int)
    if m["adv"].nunique() > 1: st.write(f"Point-biserial r (score vs. advance): **{m['total'].corr(m['adv']):.2f}**")
    st.write(f"Override rate: **{m['override'].mean():.0%}**")
    st.caption("Limit: keyword rubric has content evidence only; no job-performance criterion yet.")

def usability_page():
    st.header("Usability log (facilitator enters; no personal data)")
    with st.form("u"):
        tester = st.text_input("Tester code (e.g., T01, not a name)")
        task = st.selectbox("Task", ["Find and open an applicant", "Save a decision with rationale", "Locate the evidence for a score"])
        sec = st.number_input("Seconds", 0.0); ok = st.checkbox("Succeeded"); err = st.number_input("Errors", 0, step=1)
        notes = st.text_area("Observations")
        if st.form_submit_button("Log result"):
            db().execute("INSERT INTO usability VALUES(?,?,?,?,?,?,?)", (now(), tester, task, sec, int(ok), int(err), notes)); db().commit()
            log("usability_entry", f"{tester}/{task}"); st.success("Logged.")
    st.dataframe(pd.read_sql("SELECT * FROM usability", db()))

def audit_page():
    st.header("Audit log (read-only)")
    a = pd.read_sql("SELECT * FROM audit ORDER BY ts DESC", db()); st.dataframe(a)
    st.download_button("Export audit CSV", a.to_csv(index=False), "audit.csv")
    if st.session_state.role == "admin":
        st.subheader("Retention / deletion")
        if st.button("Delete all test decisions and usability records"):
            db().execute("DELETE FROM decisions"); db().execute("DELETE FROM usability"); db().commit()
            log("deletion", "decisions+usability cleared"); st.success("Deleted.")

if "user" not in st.session_state:
    login(); st.stop()
role = st.session_state.role
pages = {"reviewer": {"Review": review_page, "Usability log": usability_page, "Fairness & validity": analysis_page},
         "auditor": {"Fairness & validity": analysis_page, "Audit log": audit_page},
         "admin": {"Fairness & validity": analysis_page, "Audit log": audit_page, "Usability log": usability_page}}[role]
st.sidebar.write(f"Signed in as **{st.session_state.user}** ({role})")
st.sidebar.caption("AI/rules support decisions; humans decide. Synthetic data only.")
choice = st.sidebar.radio("Page", list(pages))
pages[choice]()
if st.sidebar.button("Sign out"):
    log("logout"); st.session_state.clear(); st.rerun()
