# RedefinedHire AI V2 (Milestone 3 prototype slice)
Human-centered structured screening support. **Synthetic data only.** The tool never hires or rejects; a human reviewer decides.

## Run locally
    pip install -r requirements.txt
    cp .streamlit/secrets.toml.example .streamlit/secrets.toml   # set your own passwords
    streamlit run app.py

## Features
1. Role-based login (reviewer / auditor / admin) via Streamlit secrets
2. Transparent rubric scoring with matched-evidence display
3. Human accept/modify decision with required override rationale
4. Audit log (logins, decisions, overrides, deletions) with CSV export
5. Fairness (impact ratio) and validity (score vs. decision, override rate) checks

## End-to-end path
Sign in as reviewer -> open applicant -> inspect evidence -> save decision -> auditor views log and fairness check.

## Data and privacy
- Tables: applicants (synthetic), decisions, audit, usability (tester codes only, no names).
- Aggregation: fairness output shows group-level counts/rates only.
- Access: role-based; auditors read-only; admin can delete.
- Retention/deletion: test records deleted within 30 days of project end (admin delete button + remove redefinedhire.db).
- Secrets: in `.streamlit/secrets.toml` / host secrets manager; git-ignored.

## Limits
Keyword rubric = content evidence only; no criterion validity; tiny synthetic sample; accessibility not yet audited.

Live app: [ADD VERIFIED LINK OR "unavailable"]  |  Repo: [ADD VERIFIED LINK]

## Replit setup
Add Secrets (lock icon): REVIEWER_PW, AUDITOR_PW, ADMIN_PW. Usernames: reviewer1, auditor1, admin1.
Run command: streamlit run app.py --server.port 8080 --server.address 0.0.0.0
