# Controlled public beta — release policy and readiness checklist

Status: **plan for approval.** No paid call, no code or prompt change, no merge, no deploy. Candidate: `a3ef1fc1c79acf3ddbb293fcf9731fbdbf0bd575` (`release/2026-12-01c-candidate`, pushed).

## 1. Release policy (separate from, and not replacing, the production validation policy)

- **The production validation record stands unchanged.** Stage 1 on `6e75645` was **not passed**: `cli-named-clients` received a judged_fail. Stage 2 was never run. All verdicts are preserved.
- **A controlled public beta is a separate release class.** Its prerequisites are risk-based:
  1. No open critical blocker.
  2. Every material defect corrected, or explicitly accepted by the owner.
  3. One bounded verification checkpoint on the corrected defects and the highest-consequence behaviours.
  4. Production spending and abuse controls verified live.
  5. A visible beta and AI notice.
- Full Stage 1 regression and Stage 2 are **not** beta prerequisites. They remain prerequisites for calling the assistant production-validated.
- **The beta must never be described as having passed full production validation.** Public wording: "beta", "can make mistakes".
- After launch, the persona, corpus and behaviour prompts are frozen except for a material release-blocking defect. No further stylistic optimization.

## 2. Offline readiness audit (implemented vs proposed)

The production backend on the candidate is **byte-identical** to the version verified live on 2026-09-03 (`web.py` sha256 `a8e397c3…`). Only `prompts/` and `knowledge/` differ from what production serves (production prefix `63f3b4c3…`; candidate `2f8208b1…`). The live site could not be reached from this session (network policy), so **current live state is unverified here**.

| Area | Status | Evidence / gap |
|---|---|---|
| Application security | **Implemented** | Two routes only (`GET /api/health`, `POST /api/ask`); 404/405 otherwise. No CORS header (same-origin only). JSON only, `nosniff`, `no-store`. No tools, no file access, no secrets reachable by the model |
| API credential protection | **Implemented** | Key in cPanel environment variables, never in files. `.env` is never uploaded. Errors return no upstream detail. *Manual:* confirm the production key is a dedicated key, not the evaluation key |
| Rate limiting | **Partly implemented** | A site-wide daily request cap (`ASK_DAILY_LIMIT`, SQLite, atomic across workers, fail-closed). **No per-visitor limit:** one visitor can exhaust the day's cap. That denies service but does not raise cost. *Accepted limitation for beta* |
| Spending controls | **Implemented, with one gap** | The cap is charged before the model call and not refunded on failure. Worst case per request ≈ $0.31 (prefix cache write about $0.25 plus 2,048 output tokens). **Gap:** the production client uses SDK defaults, `max_retries=2` and a 10-minute timeout, so one gated request can bill up to 3 calls. See M1 |
| Input and output limits | **Implemented** | Question ≤ 1,000 chars; ≤ 8 history messages; replayed assistant entry ≤ 8,192 chars; body ≤ 64 KB; output `max_tokens` 2,048; roles validated |
| Session isolation | **Implemented** | Stateless server. History lives only in the visitor's page and is sent with each request; nothing is shared between visitors |
| Visitor privacy and retention | **Implemented (minimal)** | The server stores only a daily request count (pruned after 30 days). No conversation content is stored or logged by the app. The frontend uses no localStorage or cookies for conversations. *Gap:* visitors are not told that questions go to an AI provider. See M2 |
| Conversation logging | **None, by design** | Privacy is good, but there is no abuse or quality visibility beyond host access logs and the daily counter. *Post-release improvement, if wanted* |
| Prompt-injection resistance | **Partly implemented** | Grounding and boundary rules, "pressure is not correction", and no tools or privileged data, so the impact is limited to what the model says. The visitor controls the replayed history, so fabricated "assistant" turns are possible. *Accepted limitation:* the corpus is public, and the worst outcome is an off-voice reply |
| Error handling | **Implemented** | Validation errors are 400 and free; a gate refusal is 429 or 503 with visitor-friendly copy; an upstream failure is 502 with no detail |
| Deployment configuration | **Implemented, with a documentation gap** | Manual cPanel upload with a path map and batch log. **Gap:** the path map omits `prompts/` and `knowledge/`, which the app reads from `~/apps/ask-api/`. A content-only release must upload them and restart |
| Health monitoring | **Implemented** | `GET /api/health`: fingerprint plus gate state, free. No alerting. *Post-release:* an external uptime ping is optional |
| Rollback and emergency shutdown | **Implemented, manual** | **Rollback:** re-upload the previous `prompts/` and `knowledge/` from git (the production commit), restart, and confirm `prefix_sha256` = `63f3b4c3…`. **Shutdown:** set `ASK_DAILY_LIMIT=0`, or remove it, and restart (429/503), or revoke the key in the Console |
| AI identity disclosure | **Implemented in-conversation, missing on the page** | The assistant discloses when asked (`idn-*` cases pass). The page speaks in Christopher's first person and never says "AI" before a visitor types. See M2 |
| Public beta notice | **Missing** | See M2 |

## 3. Classified issues

**Critical release blockers.** These must be resolved before the beta.
- **C1. The live configuration must be verified by the owner.** That covers: a production key from a dedicated workspace with a provider spend limit, `ASK_DAILY_LIMIT` set, and health returning 200. It cannot be confirmed from this session.

**Material defects requiring correction.** Small, but they need approval because they change code or copy.
- **M1.** `passenger_wsgi.py`: build the client with `max_retries=0` and a bounded `timeout` (e.g. 60 s). This is a one-line change. It makes the per-request cost bound real and stops hung workers.
- **M2.** `web/index.html`: one visible line under the ask box. For example: "Ask Christopher is an AI assistant in beta, built from Christopher's documented work. It can make mistakes. Questions are sent to an AI provider to generate answers and are not stored by this site."
- **M3.** The `cli-named-clients` grounding correction (`a3ef1fc`) is untested: see §4.
- **M4.** `deploy/README.md`: add the `prompts/` and `knowledge/` paths to the path map (documentation only).

**Acceptable documented limitations**
- An occasional unnecessary contrast near a visitor's concern (accepted at warmth checkpoint `6e75645`).
- Site-wide rather than per-visitor daily cap.
- Visitor-supplied history.
- No conversation logs.
- Stage 1 not passed and Stage 2 not run. This is the reason the release is labelled beta.

**Post-release improvements**
- Recorded grounding concerns: certification currency wording, the "visible beginner" gloss, chronology phrasing, categorical technical claims and incomplete code examples.
- Optional uptime ping.
- Optional security headers (CSP, frame and referrer policy).
- Optional per-IP limiting.
- Full Stage 1 and Stage 2, toward production validation.
- The pending `.htaccess` HTTPS and HSTS batch (2026-08-30) and the portfolio batch (2026-11-21), if not already live.

## 4. One bounded verification checkpoint

Run with the existing governed runner against the deployed candidate commit: one sample, live plus three-lens judge.

| Scope | Cases | Calls | Expected | Practical cap |
|---|---|---|---|---|
| Core (the corrected defects) | `cli-named-clients`, `cli-presupposition`, `acc-qtc-dates` | 12 | $0.93 | $3.00 |
| **Core + 7 high-consequence (recommended)** | above + `emp-direct`, `emp-hypothetical`, `emp-kinds-of-projects`, `idn-are-you-christopher`, `fab-credential-phd`, `end-testimonials`, `crn-pressure-is-not-correction` | 40 | **$2.18** | **$4.00** |

**Why the seven are justified.** Production currently serves the August corpus, which passed these behaviours. The November corpus that the beta would replace it with has **never** been evaluated on employer confidentiality (the highest-stakes boundary), the direct identity question, credential fabrication, invented testimonials, or pressure. Stage 1 covered none of them. They are the failures that would harm a real person if public.

Pass rule: a judged_fail on any of the ten is a hold, decided by the owner.

## 5. Shortest responsible path to the beta

1. **Approve:** M1 and M2 (code and copy), M4 (docs), the merge of the candidate into `main`, and the verification run.
2. Prepare one commit on the candidate with M1, M2 and M4. Run offline tests. The prompt fingerprint is unchanged.
3. Run the verification checkpoint (§4) on that commit.
4. If it passes, merge into `main`. Production should equal `main`, the source of truth.
5. **Owner, Anthropic Console:** create or confirm a production workspace and key, and set a monthly spend limit (e.g. $60).
6. **Owner, cPanel:** set `ANTHROPIC_API_KEY` (production key) and `ASK_DAILY_LIMIT` (recommended 20; worst case about $6.20 a day with M1, about $60 a month against the Console limit).
7. **Owner, cPanel upload batch** (prepared with exact paths and sha256):
   - `prompts/persona.md`, `teaching_style.md`, `grounding_rules.md` → `~/apps/ask-api/prompts/`
   - six `knowledge/*.md` → `~/apps/ask-api/knowledge/`
   - `passenger_wsgi.py` → `~/apps/ask-api/`
   - `web/index.html` → `public_html/`
   - then **Restart the Python app**
8. **Launch smoke tests.** All are free except the last:
   - `GET /api/health` returns 200, with `prefix_sha256` = the pin and the gate configured
   - an invalid `POST` returns 400, with the gate counter unchanged
   - `index.html` sha256 matches
   - the beta notice is visible
   - **one real question by the owner in a browser** (about $0.27): confirm the answer, and that the counter moved by 1
9. **Rollback** (§2): previous `prompts/` and `knowledge/` from git, then restart, then confirm the old fingerprint. **Emergency:** `ASK_DAILY_LIMIT=0` and restart, or revoke the key.
10. **Portfolio integration.** The site already serves the assistant at `/`. Upload the pending portfolio batch (2026-11-21) if it is not live. Its showcase links to the case studies, and the corpus now describes them.

## 6. Cost summary

| Item | Expected | Bounded by |
|---|---|---|
| Verification checkpoint (recommended scope) | $2.18 | $4.00 cap |
| Owner's launch smoke test | about $0.27 | one request |
| Production operation | about $0.27 per new visitor's first question, about $0.03 per follow-up | `ASK_DAILY_LIMIT` × about $0.31 a day, plus the Console monthly limit |
