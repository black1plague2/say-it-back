# Security review before going public (9 Dec 2026)

This is a focused review in security-audit guidance mode, not a full audit. It's source-only: nothing was run against live services. Scope: `backend/app`, `frontend/src`, `Dockerfile`. The target is a public, unauthenticated Cloud Run service that calls Vertex AI on Garv's billing account. All data is synthetic.

## Findings

| # | Status | Severity | Finding | Fix |
|---|---|---|---|---|
| S1 | confirmed (source) | medium | **Unbounded model spend from anonymous callers.** `POST /api/extract` (6000 chars, one structured call) and `POST /api/sessions` (pre-generates every point's lines in parallel, about 10–15 calls, each possibly hedged) have no rate limit. The store cap of 200 only bounds sessions alive at once; extract has no bound at all. Anyone with the URL can loop these calls and spend Garv's GCP credits. Affected resource: the owner's billing account. | Per-client limits on extract and session-create, using the client IP from the last `X-Forwarded-For` hop that Google's front end appends. Add a process-wide circuit breaker on model calls per hour, which returns a friendly 503 while the replay and Evaluation pages keep working. Deploy with max-instances 2. Owner action: a GCP budget alert. |
| S2 | confirmed (source) | low | Pasted-plan sessions let a caller make the TTS voice speak text they chose: their own plan lines are validated against their own plan text. It's bounded by the per-session TTS limit, but repeatable across sessions. | Covered by the S1 limits and breaker. |
| S3 | informational | n/a | No security headers: no CSP, `X-Content-Type-Options`, `Referrer-Policy`, or `Permissions-Policy`. No injection sink was found (React escapes output; nothing uses `dangerouslySetInnerHTML`), so this is hardening only. | Middleware adding a CSP (self, plus Google Fonts), nosniff, `Referrer-Policy: no-referrer`, and `Permissions-Policy: microphone=(self)`. |
| S4 | informational | n/a | FastAPI `/docs` and `/openapi.json` are public. | Disable them when `ENV=prod`. |

## Checked and fine
- Session ids are 96-bit random (`secrets.token_urlsafe(12)`); sessions are in memory with a 30-minute TTL and a cap of 200; nothing is written to disk.
- No path traversal: plan ids are looked up in a fixed dict before any file path is built, and static serving is Starlette's.
- No SSRF: the server fetches no URLs.
- No CORS headers, so the API is same-origin only.
- No secrets in the repo or image: ADC from the Cloud Run service account; the image runs as non-root; `.dockerignore` excludes `.venv`, `node_modules` and `.git`.
- Prompt injection: patient text and pasted plans are delimited as data in the grader, speaker and extraction prompts. Code guards check numbers against the source, block forbidden phrases, verify the evidence quote is really in the patient's words, and the emergency message is a fixed script. Fixed in iteration 4.
- Uploads: type, magic bytes, a 2 MB cap and a WAV duration check; voice and TTS are rate-limited per session.

## Needs validation (owner side)
- A GCP budget and alert on the project. This can't be seen from source.
- The Cloud Run service account should have only `roles/aiplatform.user`, not Editor.

## 9 Dec follow-up (improvement loop, round 1)
- **I1-S1 (medium), fixed:** a rolling 24-hour cap on model calls now sits next to the hourly one (`MAX_MODEL_CALLS_PER_DAY`, default 4,000). Every Gemini and TTS call goes through `guard.record_model_call()`, which refuses and counts nothing once either cap is used up. Live settings: 600 an hour and 3,000 a day. A ₹1,700 billing budget alert backs this up, but it only warns.
- Cloud Run setup was checked: the runtime service account has only `roles/aiplatform.user` and no keys, scaling is capped at 2 instances, and there are no secrets in the env.
