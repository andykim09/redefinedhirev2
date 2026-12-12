"""RedefinedHire AI V2 - Milestone 3 prototype slice. SYNTHETIC DATA ONLY."""
import hmac
import os
import sqlite3
from datetime import datetime, timezone

import pandas as pd
import streamlit as st

st.set_page_config(page_title="RedefinedHire AI", page_icon=":material/fact_check:", layout="wide")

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

ROLE_LABELS = {"reviewer": "Reviewer", "auditor": "Auditor", "admin": "Administrator"}


def table(df, **kwargs):
    st.dataframe(df, hide_index=True, width="stretch", **kwargs)


def login():
    _, mid, _ = st.columns([1, 1.3, 1])
    with mid:
        st.write("")
        st.title("RedefinedHire AI")
        st.caption("Structured screening support · Prototype using synthetic data only")
        users = get_users()
        with st.form("login", border=True):
            u = st.text_input("Username", placeholder="e.g. reviewer1")
            p = st.text_input("Password", type="password")
            if st.form_submit_button("Sign in", type="primary", width="stretch"):
                rec = users.get(u)
                if rec and hmac.compare_digest(str(rec["password"]), p):
                    st.session_state.user, st.session_state.role = u, rec["role"]; log("login"); st.rerun()
                else:
                    st.error("Invalid username or password.")
        if not users:
            st.warning("Sign-in is not configured. An administrator must set the role passwords.")
        st.caption("Suggestions support human reviewers. Every final decision is made by a person.")


def review_page():
    st.header("Applicant review")
    st.caption("Inspect the structured evidence, then record your own decision.")
    ap = pd.read_sql("SELECT * FROM applicants", db())
    pick = st.selectbox("Applicant", ap["name"])
    row = ap[ap["name"] == pick].iloc[0]
    res, total, rec = evaluate(row)
    prior = db().execute("SELECT final, reviewer, ts FROM decisions WHERE applicant_id=?", (int(row["id"]),)).fetchone()

    m1, m2, m3 = st.columns(3)
    m1.metric("Rubric score", f"{total} / 10")
    m2.metric("System suggestion", rec)
    m3.metric("Recorded decision", prior[0] if prior else "None yet")
    if prior:
        st.caption(f"Last recorded by {prior[1]} on {prior[2].replace('T', ' ')[:16]} UTC. Saving again replaces it.")

    st.subheader("Evidence")
    cols = st.columns(len(res))
    for col, ((comp, (s, hits)), resp) in zip(cols, zip(res.items(), (row["resp_c"], row["resp_l"]))):
        with col.container(border=True):
            st.markdown(f"**{comp}**")
            st.progress(s / 5, text=f"Score {s} / 5")
            st.markdown(f"> {resp}")
            st.markdown("**Matched indicators:** " + (" ".join(f":blue-badge[{h}]" for h in hits) if hits else "_None_"))

    st.subheader("Your decision")
    with st.container(border=True):
        st.info(f"The system suggests **{rec}** (score {total}/10). This is decision support only; you make the final call.")
        final = st.radio("Decision", ["Advance", "Hold", "Decline"], horizontal=True)
        why = st.text_area("Rationale", placeholder="Required when your decision differs from the suggestion.")
        if st.button("Save decision", type="primary"):
            override = int(final != rec)
            if override and not why.strip():
                st.error("Please document a rationale when overriding the suggestion."); return
            db().execute("INSERT OR REPLACE INTO decisions VALUES(?,?,?,?,?,?,?)",
                         (int(row["id"]), rec, final, override, why, st.session_state.user, now())); db().commit()
            log("decision", f"{pick}: suggested={rec} final={final} override={override}")
            st.success("Decision saved and recorded in the audit log.")


def analysis_page():
    st.header("Fairness and validity")
    st.caption("Group-level indicators computed from synthetic data and recorded decisions.")
    ap = pd.read_sql("SELECT * FROM applicants", db()); d = pd.read_sql("SELECT * FROM decisions", db())
    if d.empty:
        st.info("No decisions have been recorded yet. Results will appear once reviewers save decisions."); return
    m = ap.merge(d, left_on="id", right_on="applicant_id")
    m["total"] = [evaluate(r)[1] for _, r in m.iterrows()]
    m["adv"] = (m["final"] == "Advance").astype(int)
    t = m.groupby("grp").agg(n=("id", "count"), advanced=("final", lambda s: (s == "Advance").sum()))
    t["rate"] = t["advanced"] / t["n"]
    ir = t["rate"].min() / t["rate"].max() if len(t) > 1 and t["rate"].max() > 0 else None
    r = m["total"].corr(m["adv"]) if m["adv"].nunique() > 1 else None

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Decisions recorded", len(m))
    c2.metric("Impact ratio", f"{ir:.2f}" if ir is not None else "n/a")
    c3.metric("Override rate", f"{m['override'].mean():.0%}")
    c4.metric("Score–advance correlation", f"{r:.2f}" if r is not None else "n/a")

    st.subheader("Selection rates by synthetic group")
    table(t.reset_index().rename(columns={"grp": "Group", "n": "Decisions", "advanced": "Advanced", "rate": "Selection rate"}),
          column_config={"Selection rate": st.column_config.NumberColumn(format="percent")})
    if ir is not None:
        if ir < .8:
            st.warning(f"Impact ratio {ir:.2f} is below 0.80. Investigate further; this is an indicator, not proof.")
        else:
            st.success(f"Impact ratio {ir:.2f} is at or above 0.80.")
    st.caption("Limits: tiny synthetic sample; group labels are never used in scoring. "
               "The keyword rubric has content evidence only, with no job-performance criterion yet.")


def usability_page():
    st.header("Usability log")
    st.caption("Facilitator-entered session results. Use tester codes only; do not enter personal data.")
    with st.form("u", border=True, clear_on_submit=True):
        c1, c2 = st.columns(2)
        tester = c1.text_input("Tester code", placeholder="e.g. T01")
        task = c2.selectbox("Task", ["Find and open an applicant", "Save a decision with rationale", "Locate the evidence for a score"])
        c3, c4, c5 = st.columns(3)
        sec = c3.number_input("Time (seconds)", 0.0); err = c4.number_input("Errors", 0, step=1)
        c5.write(""); ok = c5.checkbox("Task completed")
        notes = st.text_area("Observations")
        if st.form_submit_button("Log result", type="primary"):
            db().execute("INSERT INTO usability VALUES(?,?,?,?,?,?,?)", (now(), tester, task, sec, int(ok), int(err), notes)); db().commit()
            log("usability_entry", f"{tester}/{task}"); st.success("Result logged.")
    st.subheader("Logged sessions")
    u = pd.read_sql("SELECT * FROM usability ORDER BY ts DESC", db())
    u["success"] = u["success"].astype(bool)
    table(u.rename(columns={"ts": "Time (UTC)", "tester": "Tester", "task": "Task", "seconds": "Seconds",
                            "success": "Completed", "errors": "Errors", "notes": "Observations"}))


def audit_page():
    st.header("Audit log")
    st.caption("Read-only record of sign-ins, decisions, overrides, and deletions.")
    a = pd.read_sql("SELECT * FROM audit ORDER BY ts DESC", db())
    table(a.rename(columns={"ts": "Time (UTC)", "user": "User", "action": "Action", "detail": "Detail"}))
    st.download_button("Export CSV", a.to_csv(index=False), "audit.csv", icon=":material/download:")
    if st.session_state.role == "admin":
        st.subheader("Data retention")
        with st.container(border=True):
            st.write("Permanently delete all recorded decisions and usability results. Audit entries are kept.")
            confirm = st.checkbox("I understand this cannot be undone.")
            if st.button("Delete test records", disabled=not confirm):
                db().execute("DELETE FROM decisions"); db().execute("DELETE FROM usability"); db().commit()
                log("deletion", "decisions+usability cleared"); st.success("Test records deleted.")


if "user" not in st.session_state:
    login(); st.stop()
role = st.session_state.role
pages = {"reviewer": {"Applicant review": review_page, "Usability log": usability_page, "Fairness & validity": analysis_page},
         "auditor": {"Fairness & validity": analysis_page, "Audit log": audit_page},
         "admin": {"Fairness & validity": analysis_page, "Audit log": audit_page, "Usability log": usability_page}}[role]
with st.sidebar:
    st.subheader("RedefinedHire AI")
    st.caption(f"Signed in as **{st.session_state.user}** · {ROLE_LABELS[role]}")
    choice = st.radio("Navigation", list(pages), label_visibility="collapsed")
    st.divider()
    st.caption("Decision support only; humans decide. Synthetic data only.")
    if st.button("Sign out", icon=":material/logout:", width="stretch"):
        log("logout"); st.session_state.clear(); st.rerun()
pages[choice]()
