# RedefinedHire AI V2

Imported Python/Streamlit prototype. Keep the existing single-app structure and SQLite storage. Use synthetic data only; humans make all screening decisions.

## Run on Replit

- Python 3.11; dependencies are in `requirements.txt`.
- Use the **Start application** workflow / Run button.
- Command: `python -m streamlit run app.py --server.port 5000 --server.address 0.0.0.0 --server.headless true --browser.serverAddress "$REPLIT_DEV_DOMAIN" --browser.serverPort 443`.
- Keep the browser address flags: they allow the Replit preview origin without disabling Streamlit's security protections.
- Open Preview to use the app.
- Set passwords in Replit Secrets: `REVIEWER_PW` for `reviewer1`, `AUDITOR_PW` for `auditor1`, and `ADMIN_PW` for `admin1`. Do not commit passwords or invent default credentials.
- Theme and toolbar settings are in `.streamlit/config.toml`.
- Optional local Streamlit secrets override environment-based users; see `.streamlit/secrets.toml.example`.

## Storage and limits

The app creates `redefinedhire.db` in the working directory on its first database operation and seeds 12 synthetic applicants. The database and local secrets are ignored by Git. Keep existing records when making setup changes.

This setup runs the workspace preview; it does not publish the app. Review persistent storage requirements before publishing: the existing SQLite file should not be assumed to survive cloud deployment restarts.
