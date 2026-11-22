# ResumeIQ Build 3 security review

Beginner lane. AI web application with no application database. Optional Supabase Auth stores account identities. ResumeIQ has no resume tables or shared server-side file storage.

| Check | Evidence and status |
| --- | --- |
| Secrets in source and Git history | PASS for the local scan. Scanned tracked files, current additions, Git objects reachable from refs, and static frontend assets for the six requested credential prefixes and exact configured values from ignored environment files. Only known placeholder/test prefix hits were found. No exact configured value was found. Values were never printed. |
| Private files | PASS in simulated handler checks. Only allowlisted files are served. Environment files, source, and Git metadata return 404. Live HTTP confirmation is pending. |
| AI quota | PASS in mocked handler checks. Thirty requests from one identity yielded two provider calls and twenty-eight 429 responses with Retry-After. A separate clock-controlled test verifies the process-wide limit and expiry. Live audit pending approval. |
| Client identity | PASS for safe defaults by code review. Local mode uses the TCP peer, and Render defaults to one fixed shared bucket. Individual Render visitor quotas require verified edge identity and ingress isolation before enabling the opt-in. Proxy behavior is NOT YET VERIFIED. |
| JSON, limits and CORS | PASS in simulated handler checks. Malformed JSON and oversized analyze bodies are rejected, empty uploads return 413, and foreign origins are rejected. Account writes require the exact app origin. |
| Upload isolation | PASS for local extraction and HTTP tests using pypdf 7.1.1. Files stay in memory. Uploads use a 5 MiB cap, 20-page PDF cap, DOCX XML size cap, and text cap. DOCX parsing rejects document type declarations. PDF parser diagnostics are suppressed and unexpected parser errors use fixed user-facing text. |
| Prompt injection | Reviewed the existing system instruction and separate untrusted user payload. The model receives no credentials and has no tools. Output structure is validated and fields render as text. Resistance to misleading advice from a real model is NOT YET VERIFIED. |
| Privacy and PostHog | PASS in mocked SDK tests for the existing block selectors, input masking, and disabled request payload capture. Account pages load no PostHog and account endpoints return no email, code or token in their JSON responses. Browser-local saved resumes are visible to users sharing the same browser profile. Render telemetry and replay masking are NOT YET VERIFIED. |
| Supabase Auth | PASS for mocked link request, PKCE exchange, session status and sign-out. Sessions use a path-scoped HttpOnly, SameSite=Strict cookie, with Secure on Render. Real email delivery and session verification are NOT YET VERIFIED. |
| Dependency audit | PASS. The builder installed pypdf 7.1.1 under Python 3.13.17 and ran pip-audit 2.10.1 against requirements.txt. The audit reported no known vulnerabilities. The builder ran the full Python suite against the revised pin. All 29 tests passed, including the loopback HTTP tests. |
| Public Render app and asset scan | NOT YET VERIFIED. No deploy was performed. Check the allowlisted responses and private-file 404s on the approved deployment and scan served asset bytes locally with a value-redacting scanner. |

## Spending controls and limitations

AI requests have a rolling allowance of two attempts per ten minutes per limiter identity and twenty attempts per day per process. Admission happens before the model call. Failed provider attempts count. Non-AI comparisons make no provider call. Inputs and output tokens are bounded. Quotas live in memory and reset when a process restarts. Multiple workers or instances each have their own quota and a shared visitor IP can group several people. A timeout or provider error can still incur inference charges. The app quota counts attempts, not dollars.

In [OpenRouter API Keys](https://openrouter.ai/settings/keys), use a dedicated ResumeIQ key, set the approved USD credit limit and select a **monthly** reset. Check that the key's remaining limit and reset cadence are correct and review the [Activity page](https://openrouter.ai/activity). OpenRouter documents [per-key credit limits](https://openrouter.ai/docs/api/api-reference/api-keys/create-keys); a true account-wide monthly hard limit was not found in the public documentation. Review auto top-up separately if you want prepaid credits to bound spending across keys. No provider settings were changed.

After approved deployment and budget, run the 30-request audit from one client with a fresh quota and synthetic text. Reuse one request with two short, valid text fields and omit optional LinkedIn data. Make requests sequentially without retries. Expect at most two accepted AI requests followed by 429 responses with Retry-After. Stop if any request after the second is admitted or if the approved budget is reached. Verify accepted requests and actual usage cost from OpenRouter Activity, and report status counts and Retry-After without including request contents or credentials. A live end-to-end review can count as one of the two accepted calls.

## Classmate mobile test

On a phone, open the approved Render URL and continue as a guest. Tap **Load fictional example**, choose the mode agreed for the test, and tap **Analyze my resume**. Verify that all three improvements are visible and the page scrolls without horizontal overflow. If sign-in is approved for this test, open **Account**, complete the email-link flow using an authorized test account, check that the guest workflow is still available after signing out, and report the first point of confusion. Use fictional resume and job data throughout.

## Build 3 grading checklist

| Requirement | Status |
| --- | --- |
| Render configuration and health endpoint | PASS locally |
| Verified public URL and actual AI review | NOT YET VERIFIED |
| AI quota and Retry-After | PASS with mocked provider |
| Distinct trusted Render visitors and approved live 30-request audit | NOT YET VERIFIED |
| Repository and Git credential scan | PASS locally |
| Public asset, upload, and privacy verification | NOT YET VERIFIED |
| App-side spending controls and documented provider key cap | PASS locally |
| pip-audit against the new dependency pin | PASS from builder evidence |
| Full Python suite against the new dependency pin | PASS, 29 tests from builder evidence |
| Security review and runbook | PASS locally |
| PostHog events, replay, and privacy on Render | NOT YET VERIFIED |
| Optional account lifecycle | PASS with mocked Supabase |
| Supabase in a configured project | NOT YET VERIFIED |
| PRD v3 and Build 3 log | PASS for local drafts |
| Published log with actual costs, hours, and pod feedback | NOT YET VERIFIED |
| Two qualifying outside-class commit dates | NOT YET VERIFIED |
| Fictional mobile test instructions | PASS |
| Classmate mobile result | NOT YET VERIFIED |
