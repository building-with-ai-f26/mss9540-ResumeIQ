# ResumeIQ Build 3 security review

**Lane** Beginner

**Audit category** AI app with no database for application data. Optional Supabase Auth handles account identities. The guest review is the core workflow, and ResumeIQ has no server-side resume tables or uploaded file storage. Users can explicitly save resume text in their own browser profile.

**Live service** [ResumeIQ on Render](https://mss9540-resumeiq.onrender.com/), deployed from commit `b7fa5af`. The builder verified `/health` and completed an AI review.

| Check | Evidence and status |
| --- | --- |
| Secrets in source and Git history | PASS for the local scan. Scanned tracked files, current additions, Git objects reachable from refs, and static frontend assets for the six requested credential prefixes and exact configured values from ignored environment files. Only known placeholder/test prefix hits were found. No exact configured value was found. Values were never printed. |
| Private files | PASS in simulated handler checks. Only allowlisted files are served. Environment files, source, and Git metadata return 404. On Render, five private paths returned HTTP 404 in the live scan. |
| AI quota | PASS in mocked handler checks. Thirty requests from one identity yielded two provider calls and twenty-eight 429 responses with Retry-After. A separate clock-controlled test verifies the process-wide limit and expiry. The builder approved up to $0.01 in OpenRouter usage. The initial live attempt produced one HTTP 200 and one HTTP 429 with Retry-After: 423 seconds. OpenRouter Logs showed three short GPT-4o-mini requests matching the audit inputs, totaling $0.000376 across the attempts. The full live audit passed with two HTTP 200 responses and 28 HTTP 429 responses. The final Retry-After was 592 seconds. The two successful requests in that run cost $0.000252 combined. |
| Client identity | PASS in the November 30 follow-up. Render uses the public edge's client address with the opt-in enabled. The audit hit the quota from one network, and the builder reported a successful fictional review over cellular with Wi-Fi off. Local mode uses the TCP peer. |
| JSON, limits and CORS | PASS in simulated handler checks. Malformed JSON and oversized analyze bodies are rejected, empty uploads return 413, and foreign origins are rejected. Account writes require the exact app origin. |
| Upload isolation | PASS for local extraction and HTTP tests using pypdf 7.1.1. Files stay in memory. Uploads use a 5 MiB cap, 20-page PDF cap, DOCX XML size cap, and text cap. DOCX parsing rejects document type declarations. PDF parser diagnostics are suppressed and unexpected parser errors use fixed user-facing text. |
| Prompt injection | Reviewed the existing system instruction and separate untrusted user payload. The model receives no credentials and has no tools. Output structure is validated and fields render as text. Resistance to misleading advice from a real model is NOT YET VERIFIED. |
| Privacy and PostHog | PASS in mocked SDK tests for the existing block selectors, input masking, and disabled request payload capture. Account pages load no PostHog and account endpoints return no email, code or token in their JSON responses. Browser-local saved resumes are visible to users sharing the same browser profile. The builder confirmed activity from the public Render hostname and verified that resume, job description, and results stayed hidden while the page and clicks were visible in a fictional replay. |
| Supabase Auth | PASS for mocked link request, PKCE exchange, session status and sign-out. Sessions use a path-scoped HttpOnly, SameSite=Strict cookie, with Secure on Render. Real email delivery and session verification are NOT YET VERIFIED. |
| Dependency audit | PASS. The builder installed pypdf 7.1.1 under Python 3.13.17 and ran pip-audit 2.10.1 against requirements.txt. The audit reported no known vulnerabilities. The builder ran the full Python suite against the revised pin. All 29 tests passed, including the loopback HTTP tests. |
| Public Render app and asset scan | Render showed commit b7fa5af live on November 22, 2026. The builder verified that /api/status reported AI configured and successfully ran an AI review on the public app using their own resume and a job description. OpenRouter Logs showed a charge of $0.000746 for the first deployed GPT-4o-mini review. No input or output content is included in this report. The builder ran `tests/live_secret_audit.py` against Render. Ten public responses passed scanning for all six requested prefixes and the exact locally configured OpenRouter key. Five private paths returned HTTP 404. The deployed key value was not retrieved. |

## Live rate-limit evidence

The builder reported this Terminal output for the completed audit on November 22, 2026:

```text
HTTP counts: {200: 2, 429: 28}
Last Retry-After: 592
PASS
```

[Original Terminal screenshot](docs/assets/build-3-rate-limit.png). Use this PNG for the Icerynk security-test attachment.

### Per-visitor quota follow-up

Render documents that its public edge overwrites incoming `CF-Connecting-IP` with the client address. The builder’s Render dashboard shows this service uses a Free instance, and Render documents that Free web services cannot receive private-network traffic. These platform properties support the existing opt-in on the public `onrender.com` deployment. [Render client identity guidance](https://render.com/articles/host-pocketbase-on-render) · [Free service ingress limits](https://render.com/docs/free#other-limitations).

A local check with mocked Render headers admitted two requests from visitor A, rejected the next 28 from A, and admitted a request from visitor B while A remained limited. A private address used the shared bucket.

On November 30, 2026, the builder deployed with `RESUMEIQ_TRUST_RENDER_EDGE=1` and approved an OpenRouter budget of $0.01 for the audit. The repeated live audit used fictional inputs and returned HTTP 200 twice and HTTP 429 twenty-eight times, with a final Retry-After of 590 seconds. During the follow-up, the builder reported a successful fictional AI review over cellular with Wi-Fi off. The actual OpenRouter charges for this follow-up are unverified.

## Fixes and remaining issues

- Added server-side admission before paid OpenRouter calls, a process-wide ceiling, and a `Retry-After` response. Enabled the documented public edge identity on Render on November 30 and checked quota behavior from two networks. Requests without a usable edge address use the shared bucket.
- Updated the PDF parser, stopped parser diagnostics from logging uploaded bytes, and made DOCX parsing reject document type declarations. The dependency audit and all 29 Python tests passed.
- Verified the deployed guest AI review and PostHog masking with builder evidence. The public asset scan passed. Live Supabase sign-in remains pending. Account A/Account B data isolation has no application records to test because accounts do not own any server-stored ResumeIQ data.
- The builder verified a $5 credit limit with no reset on the dedicated ResumeIQ key and chose to keep it non-renewing. The assignment’s monthly-reset setting and an account-wide monthly cap remain unverified.

## Spending controls and limitations

AI requests have a rolling allowance of two attempts per ten minutes per limiter identity and twenty attempts per day per process. Admission happens before the model call. Failed provider attempts count. Non-AI comparisons make no provider call. Inputs and output tokens are bounded. Quotas live in memory and reset when a process restarts. Multiple workers or instances each have their own quota and a shared visitor IP can group several people. A timeout or provider error can still incur inference charges. The app quota counts attempts, not dollars.

The dedicated ResumeIQ key shows a **$5 credit limit** and **Reset limit: N/A** in [OpenRouter API Keys](https://openrouter.ai/settings/keys). This is a non-renewing cap. It does not purchase credits or create a subscription. Review charges in [OpenRouter Activity](https://openrouter.ai/activity). OpenRouter documents [per-key credit limits](https://openrouter.ai/docs/api/api-reference/api-keys/create-keys); a true account-wide monthly hard limit was not found in the public documentation. Review auto top-up separately if you want prepaid credits to bound spending across keys. No provider settings were changed.

After approved deployment and budget, run `venv/bin/python tests/live_rate_audit.py` from one client after the ten-minute quota clears. The script uses synthetic text. Reuse one request with two short, valid text fields and omit optional LinkedIn data. Make requests sequentially without retries. Expect at most two accepted AI requests followed by 429 responses with Retry-After. Stop if any request after the second is admitted or if the approved budget is reached. Verify accepted requests and actual usage cost from OpenRouter Activity, and report status counts and Retry-After without including request contents or credentials. A live end-to-end review can count as one of the two accepted calls.

## Classmate mobile test

On a phone, open the approved Render URL and continue as a guest. Tap **Load fictional example**, choose the mode agreed for the test, and tap **Analyze my resume**. Verify that all three improvements are visible and the page scrolls without horizontal overflow. If sign-in is approved for this test, open **Account**, complete the email-link flow using an authorized test account, check that the guest workflow is still available after signing out, and report the first point of confusion. Use fictional resume and job data throughout.

## Build 3 grading checklist

| Requirement | Status |
| --- | --- |
| Render configuration and health endpoint | PASS from builder evidence |
| Verified public URL and actual AI review | PASS from builder evidence |
| AI quota and Retry-After | PASS with mocked provider |
| Live 30-request audit on Render | PASS from builder evidence |
| Distinct trusted Render visitor identities | NOT YET VERIFIED |
| Repository and Git credential scan | PASS locally |
| Public asset credential scan and private-file 404s | PASS from builder evidence |
| Local upload isolation and limits | PASS from builder evidence |
| App-side spending controls and dedicated provider key cap | PASS from live audit and builder dashboard evidence |
| Monthly provider spending cap | FAIL for monthly reset. Builder chose a non-renewing $5 key cap. |
| pip-audit against the new dependency pin | PASS from builder evidence |
| Full Python suite against the new dependency pin | PASS, 29 tests from builder evidence |
| Security review and runbook | PASS locally |
| PostHog events, replay, and privacy on Render | PASS from builder evidence |
| Optional account lifecycle | PASS with mocked Supabase |
| Supabase in a configured project | NOT YET VERIFIED |
| PRD v3 and Build 3 log | PASS for local drafts |
| Published Build 3 evidence update | NOT YET VERIFIED |
| Security screenshot ready for Icerynk | PASS |
| Two qualifying outside-class commit dates | NOT YET VERIFIED |
| Fictional mobile test instructions | PASS |
| Classmate mobile result | NOT YET VERIFIED |
