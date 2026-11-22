# AGENTS.md — Coding Agent Operating Manual

> Give this file to your coding agent and check that it is using these instructions. Keep the stack, commands, and ground rules current.

## 1. Project Overview
- **What this repo builds:** ResumeIQ compares a resume with a job description and returns strengths, missing evidence, and three improvements.
- **Primary user & core workflow:** NYU Stern MBA student recruiting for product management; upload PDF/.docx or paste resume text, paste a job description, and review advice. See `docs/index.html`.
- **Tech stack:** Python 3.10+ with pypdf for PDFs and standard-library DOCX extraction, plain HTML/CSS/JavaScript, server-side OpenRouter. No application database. Supabase Auth is optional. GitHub Pages showcase.

## 2. Commands
- **Install dependencies:** `python3 -m venv .venv` then `.venv/bin/python -m pip install -r requirements.txt`.
- **Run locally:** `.venv/bin/python server.py` → `http://127.0.0.1:8000`; stop with Ctrl+C.
- **Run deterministic tests:** `.venv/bin/python -m unittest discover -s tests -v`; `node --check app/app.js` (Node optional).
- **Analytics checks:** `node tests/test_app.js` (mocked browser/HTTP) and `node tests/test_analytics.js` (mocked SDK only); `node --check docs/assets/analytics.js`.
- **Run model evals:** Not implemented. Provider tests use mocks; live quality is unverified. Build 4 track undecided.

## 3. Non-Negotiable Engineering Rules
1. **Plan before coding:** Before touching multiple files, propose a brief plan and wait for approval.
2. **Small batches:** Make small, focused changes that can be reviewed and explained by a human in a single Pull Request.
3. **Explainability:** Avoid unnecessary abstractions or dependencies. Help the human builder understand the main components, what changed, why it matters, what could break, and how it was checked.
4. **Verify changes:** Run relevant checks. For a reproducible logic bug, use a failing test to demonstrate the fix when practical. Record manual checks and known limitations; follow the selected Build 4 evaluation track.
5. **Zero secrets in code:** Never hardcode API keys, tokens, or credentials. Always read from environment variables (`.env`) and update `.env.example` when new variables are needed.
6. **Stop when looping:** If a fix fails twice in a row, stop, summarize what failed, and ask the human before trying a third approach.

## Build 1 boundaries
- Load credentials privately from `.env` or environment variables; restart after changes.
- Keep explicit asset routes; never serve the repository root or `.env`.
- Never silently replace an AI failure with non-AI results. Render output with textContent.
- Keep resume content and credentials out of logs and screenshots. Use fictional screenshot inputs.
- Record only actual checks, hours, costs, and feedback; distinguish mocks from live model tests.
- Do not commit or push until the builder reviews and authorizes it.

## Project structure and Build 2 analytics
- `server.py`: local server and OpenRouter requests; `resume_files.py`: in-memory document extraction.
- `app/`: local HTML/CSS/JS. `docs/index.html`: GitHub Pages Product Page.
- `docs/assets/posthog-config.js`: public PostHog project token and ingestion host, shared by both pages. This browser project token is intentionally public; never use a personal API key or OpenRouter key here. Private credentials still belong only in `.env`.
- `docs/assets/analytics.js`: pageviews, predefined click events, and masked session replay. Served locally through two explicit asset routes, never by exposing the repository root.
- `tests/`: deterministic Python tests and mocked JavaScript analytics checks. `Plan.md` and the Product Page record verification limits.
- Keep resume/job inputs, file selection, dynamic status, and generated output blocked from replay. Never send document content, filenames, raw errors, or credentials as event properties. Keep network body/header capture off.
- Enable session recording in PostHog project settings and verify pageviews, clicks, and masked replay using fictional inputs. Mocked tests do not establish live ingestion.

## Optional LinkedIn comparison
- Users may upload a profile PDF or paste profile text (20,000 characters maximum). No URL fetching, LinkedIn OAuth, or third-party profile provider.
- Reuse `/api/extract`; never save uploads. AI sends profile text separately as untrusted data and validates an optional `linkedin_opportunities` array. Non-AI mode does not compare LinkedIn.
- Keep LinkedIn inputs, upload status, and results blocked from PostHog replay; never put their contents in events or logs. Live LinkedIn comparison quality remains unverified.

## Public job-link imports
- `job_links.py` implements `/api/job-description` using only standard-library HTTP, TLS, DNS validation, and HTML extraction. Imported text stays editable before analysis; failures preserve prior text.
- Validate every destination and redirect: public IPs only, no credentials or nonstandard ports. Pin connections to the vetted IP while verifying TLS against the original hostname. Never send resume/profile content, cookies, or OpenRouter credentials to job sites.
- Cap response bytes, extracted characters, redirects, and network timeouts. Do not execute page JavaScript or bypass login/bot protection; tell users to paste inaccessible descriptions.
- Block job URL/status from PostHog replay and never include URLs or page contents in custom event properties. Security and HTTP tests use mocked remote responses.

## Browser-local saved resumes
- `app/resumes.js` provides explicit name/text saves and open/rename/delete actions via local storage key `resumeiq.saved-resumes.v1`. No autosave or server persistence; do not store uploaded files, jobs, LinkedIn text, model results, or keys.
- Keep the whole library, dialogs, and save status blocked from replay. Never add resume names, IDs, text, or saved counts to custom event properties.
- Handle blocked/quota/corrupt storage without claiming success or overwriting unreadable data. Confirm before replacing different workspace text or deleting a save. Limit saves to 20 with names up to 80 characters and text of 30–20,000 characters.
- Run `node tests/test_resumes.js` for storage lifecycle/failure checks, plus existing UI/analytics checks. Restart the server after adding the explicit `/resumes.js` route.

## Build 3 shipping

1. Use Python 3.13 from `.python-version`. Create a venv and run `python -m pip install -r requirements.txt` in it. Run `python -m unittest discover -s tests -v`, then `node tests/test_app.js`, `node tests/test_analytics.js`, `node tests/test_resumes.js`, and `node --check app/sign-in.js`. Run `pip-audit -r requirements.txt` from a separate audit environment.
2. Start locally with `python server.py` and check `http://127.0.0.1:8000/health`, the fictional guest workflow, and Account. Keep the real `.env` ignored. In Build 2, an old process served updated HTML but returned 404 for the new analytics routes. After adding or changing Python routes, restart the server and exercise the routes before reporting the feature ready.
3. After approval, push the reviewed commit and create a single-instance Render Web Service using the Python runtime. Disable auto-deploy. Build command `python -m pip install -r requirements.txt`. Start command `python server.py`. Health check path `/health`. Render supplies `RENDER`, `PORT`, and `RENDER_EXTERNAL_URL`. Use the Render HTTPS URL for initial verification.
4. Enter `OPENROUTER_API_KEY` in Render's Environment settings with a dedicated key and approved cap. Pin `OPENROUTER_MODEL` to the reviewed model. Leave `RESUMEIQ_TRUST_RENDER_EDGE` unset until the public edge's client identity behavior and ingress isolation have been verified. Until then, public traffic shares one AI quota. Optional Supabase setup is in README.
5. On the public URL, check `/health`, the home page, relevant private-file 404s, document extraction, and the fictional review. Verify one real AI result and cost in OpenRouter Activity within the approved budget. Verify PostHog events and replay from the Render hostname, including hidden inputs and results. Check Account as a guest and with an approved Supabase test account. Keep public Product Page evidence separate from Render app evidence.

Ask the builder before destructive actions, deletion, database changes, handling secrets or credentials, permissions changes, any spending, billing changes, commits or pushes, and production changes including deployment.
