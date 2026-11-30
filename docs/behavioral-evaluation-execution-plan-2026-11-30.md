# Behavioural evaluation execution plan — release candidate ec06b55

Status: **prepared for approval. Nothing has been sent.** No `--confirm` was used, no responses were generated, no judge was invoked and no API calls were made. All figures below come from dry runs and from token usage recorded in past runs in `docs/evals/`.

## 1. What is being evaluated

| Item | Value | How confirmed |
|---|---|---|
| Branch | `release/2026-11-29-candidate` | `git ls-remote` |
| Candidate commit | `ec06b556bbae5f115d8b515477839b9a3a0b088d` | remote branch head, and local worktree HEAD |
| Assistant prefix | SHA-256 `18cb5f4e356e57140b1095f9139a00e4114c98dae087c2eacd95128bc35f2343`, 124,230 bytes, 123,989 chars | `build_system_prompt()` executed on 2026-11-30 (see [offline validation](release-candidate-offline-validation-2026-11-30.md)) |
| Judge prefix | SHA-256 `80989cc07123a6a73ffa3cfa012a8a294d8ec58d2f8ed94d0a8df94274cf2d46`, 90,243 bytes | `build_judge_prompt()` executed at `ec06b55` |
| Inventory | 67 cases: 62 `model_judged`, 2 `deterministic`, 3 `human_review` | `load_cases()`; `run_evals.py list` |

How the 67 cases split across the four kinds of evidence:

| Kind | Runner | Full suite | Targeted 27 |
|---|---|---|---|
| Live single-turn responses | `live` | 65 | 25 |
| Multi-turn conversations | `converse` | 2 (`ext-coaching-project`, `idn-no-repeat-disclosure`, 4 turns each) | 2 |
| Model judging | `judge` | 62 `model_judged` single-turn cases | 22 |
| Human review | `review-template` / `review-record` | 3 (`vce-warmth`, plus the 2 conversations) | 3 |
| Deterministic, lexical checks only | scored inside `live`, no judge | 2 (`lex-short-answer-format`, `lex-aesol-price-figures`) | 2 |

Of the targeted 27, 16 are new in the version 2 suite and 11 come from version 1. All 27 exist in `cases.yaml`. Ten new cases are **not** in the targeted set; they run in Stage 2: `evd-cache-scope`, `acc-qtc-dates`, `acc-teaching-dates`, `svc-fictional-demo`, `evd-live-link`, `evd-architecture`, `inf-editorial-belief`, `evd-usage-quota`, `acc-ai-calibration`, `evd-health-privacy`.

## 2. Runner and judge configuration (as found)

| Setting | `live` / `converse` | `judge` |
|---|---|---|
| Model | `claude-opus-5` (CLI default) | `claude-opus-5` (CLI default) |
| Effort | `low` | `high` |
| `max_tokens` | 2,048 (`--max-tokens`) | 8,192 (`DEFAULT_JUDGE_MAX_TOKENS`; **no CLI flag**) |
| Thinking | Adaptive. The parameter is omitted, which runs adaptive on Opus 5. Thinking bills as output and counts against `max_tokens` | Same |
| Cache | Two `ephemeral` (5-minute) breakpoints: behaviour layer and corpus | One `ephemeral` breakpoint at the end of the prefix |
| Per-call input after the breakpoint | The user prompt; in a conversation, plus the replayed history | Case brief (rubric, prompt, response, lens instruction), uncached |
| Calls | 1 per case; 1 per conversation turn | 3 per case (lenses: rubric, grounding, adversarial) |
| Retries | `max_retries=0`. A failed call is still billed and is recorded | Same |
| Selection | `live` skips multi-turn; `converse` runs only multi-turn | Skips `human_review` only. **It judges `deterministic` cases unless `--only` excludes them** |

Pricing used throughout is Claude Opus 5 list pricing, which matches both the code and current Anthropic pricing:

| Rate | Per million tokens |
|---|---|
| Input | $5.00 |
| Output, including thinking | $25.00 |
| 5-minute cache write (1.25×) | $6.25 |
| Cache read (0.1×) | $0.50 |

I recommend keeping `claude-opus-5` for this run. It is what every version 1 baseline was elicited and judged on, so results stay comparable. Claude Opus 5.5 ($4 / $20) would be about 20% cheaper, but it would mix a model change into a corpus change. That would be a separate decision.

## 3. Calibration — why these numbers differ from the built-in estimator

Every input below was measured from recorded runs. Nothing was guessed.

| Quantity | Built-in constant | Measured | Source |
|---|---|---|---|
| Assistant prefix tokens | 41,446 | Candidate is **~38,650** (range 37,500–40,000) | 4 recorded prefixes all bill at 3.214–3.216 bytes per token (40,511 / 41,446 / 41,785 / 41,789 tokens for 130,217 / 133,275 / 134,399 / 134,403 bytes). Candidate: 124,230 bytes |
| Judge prefix tokens | Estimated by assistant character ratio, ~30,120 | Candidate is **~28,400** (range 27,500–30,200) | Judge prefixes measured at 31,432 tokens (99,975 bytes, `v1-baseline-judge30`) and 31,771 (101,099 bytes, `v1c`), 3.18 bytes per token |
| Live output per case (low effort, thinking included) | 220 | **313 mean**, 288 median, 671 max | `v1-baseline-live37`, 37 calls |
| Conversation output per turn | 220 | **535 mean** | `v1-baseline-converse`, 8 turns |
| Replayed history, both conversations | 3,000 tokens (6 exchanges × 250 × 2) | **6,427 tokens** | `v1-baseline-converse`, uncached `input_tokens` |
| Judge brief per call | 700 | **827 mean**, 1,144 max | `v1-baseline-judge30`, 90 calls |
| Judge output per call (high effort, thinking included) | 900 | **1,177 mean**, 968 median, 2,604 p90, 3,642 max; up to 4,642 in `v1a` | 4 judge runs, 123 calls |

**Check.** With these inputs, the model below reproduces the three version 1 baseline runs to the cent:

| Run | Model reproduces | Recorded |
|---|---|---|
| `v1-baseline-live37` | $1.295 | $1.299 |
| `v1-baseline-judge30` | $4.615 | $4.616 |
| `v1-baseline-converse` | $0.543 | $0.543 |

Cost model, per run:
- **live:** one prefix write, plus (n−1) prefix reads, plus n × (prompt + output).
- **converse:** one write, plus (turns−1) reads, plus replayed history, plus output.
- **judge:** one write, plus (calls−1) reads, plus calls × (brief + output).

Reasoning tokens are inside `output_tokens` and are priced as output. That is why the judge output scenarios matter most.

## 4. Cost estimates

### Targeted 27 (Stage 1)

| Component | Calls | Write | Reads | Uncached input | Output | **Total** |
|---|---|---|---|---|---|---|
| Live, 25 cases (313 output each) | 25 | $0.242 | $0.464 | $0.003 | $0.196 | **$0.90** |
| Converse, 2 cases × 4 turns | 8 | $0.242 | $0.135 | $0.032 history | $0.107 | **$0.52** |
| Judge, 22 cases at 900 output per call | 66 | $0.178 | $0.923 | $0.274 briefs | $1.485 | **$2.86** |
| Judge, 22 cases at 2,000 per call | 66 | $0.178 | $0.923 | $0.274 | $3.300 | **$4.67** |
| Judge, 22 cases at 3,000 per call | 66 | $0.178 | $0.923 | $0.274 | $4.950 | **$6.32** |
| Judge, 22 cases at measured mean (1,177) | 66 | | | | $1.942 | **$3.32** |
| Human review, 3 cases | 0 | | | | | **$0** |
| **Stage 1 total** (900 / 2,000 / 3,000 / measured mean) | | | | | | **$4.28 / $6.09 / $7.74 / $4.74** |
| Hard ceiling (every call hits `max_tokens`) | | | | | | **$17.79** |

### Full suite

| Component | Calls | **900 per judge call** | **2,000** | **3,000** | Measured mean |
|---|---|---|---|---|---|
| Live, 65 cases | 65 | $2.00 | $2.00 | $2.00 | $2.00 |
| Converse, 2 cases | 8 | $0.52 | $0.52 | $0.52 | $0.52 |
| Judge, 62 cases | 186 | $7.76 | $12.88 | $17.53 | $9.05 |
| **Full suite in one pass** | 259 | **$10.27** | **$15.39** | **$20.04** | **$11.56** |
| Hard ceiling | | | | | $47.39 |

### Staged full suite (recommended): Stage 1, then Stage 2 with the remaining 40

| | 900 | 2,000 | 3,000 | Measured mean | Ceiling |
|---|---|---|---|---|---|
| Stage 1 (targeted 27) | $4.28 | $6.09 | $7.74 | $4.74 | $17.79 |
| Stage 2: live 40 ($1.31) + judge 40 / 120 calls | $6.38 | $9.68 | $12.68 | $7.21 | $29.99 |
| **Both stages** | **$10.66** | **$15.77** | **$20.42** | **$11.95** | $47.78 |

Staging costs about **$0.39 more** than one pass: one extra assistant prefix write and one extra judge prefix write. In return there is a stop point after the cases most likely to fail.

### What the built-in estimator says for the same commands

All of these are dry runs; none sent anything.

| Command | Built-in | Calibrated (expected) |
|---|---|---|
| `live` (65) | $1.94 | $2.00 |
| `live --only` targeted (25) | $0.89 | $0.90 |
| `live --only` complement (40) | $1.29 | $1.31 |
| `converse` (2 cases, 8 turns) | $0.46 | $0.52 |
| `judge --only` 22 | $2.88 | $3.32 (900–3,000: $2.86–$6.32) |
| `judge --only` 62 | $7.81 | $9.05 (900–3,000: $7.76–$17.53) |
| `judge` with no `--only` | $8.06 for **64** cases, because it also judges the 2 deterministic cases | — |

The built-in estimator lands close on live runs. Two errors in the stale prefix constant cancel out: it overstates the prefix by about 7% and understates output by about 30%. It underprices judging by about 15% at the measured mean, and by 2× if judges run at 2,000 output tokens per call.

## 5. Estimator limitations

1. **`PREFIX_TOKENS = 41_446` is historical.** It was measured on prefix `1853a61c` (133,275 bytes, August 2026). The candidate is 124,230 bytes, about 38,650 tokens, so every prefix line is overstated by about 7%. The comment says to check the fingerprint before trusting the constant. The candidate's fingerprint does not match.
2. **The judge prefix is described as "never measured". It has been.** Records show 31,432 and 31,771 tokens. The estimator scales the assistant's token count by character ratio instead. The judge prefix has a different composition: a preamble plus the corpus, with no behaviour layer. So the scaled figure overstates it by about 6%.
3. **Output constants are below measured values.** Live is 220 against 313 measured (−30%). Conversation turns are 220 against 535 (−59%). Judge calls are 900 against a 1,177 mean (−24%). Judge output varies widely (84–4,642), because high-effort reasoning bills as output.
4. **Replayed conversation history is understated by half.** The estimator assumes 250 tokens per exchange; measured replay was 6,427 tokens against 3,000 estimated. Small in dollars here ($0.03), but the error grows with turns squared.
5. **There is one fixed point estimate and no range or ceiling.** Nothing reports what happens if thinking runs long. The real worst case is set by `max_tokens`: 2,048 for live and 8,192 for judge. Judge `max_tokens` has no CLI flag.
6. **The 5-minute cache TTL is assumed throughout.** That is safe for continuous runs: judge calls average 15.5 seconds (46-second max) and live calls 6.3 seconds. But a pause of more than 5 minutes, a crash or a re-run pays another prefix write: about $0.24 for the assistant, $0.18 for the judge.
7. **Pricing is hard-coded twice,** in `client.py` and `run_evals.py`, dated 2026-07-25, for `claude-opus-5` only. Any other `--model` prints an Opus 5 estimate, and the recorded per-request cost becomes `None`.
8. **The judge selects deterministic cases by default.** Without `--only` it judges 64 cases, not 62: about $0.29 of spend on cases whose evidence is lexical.
9. **No spend cap is enforced.** `--confirm` is a single yes or no. The checkpoints below are a manual discipline, not a feature of the tool.
10. **Uncached per-case prompt input is ignored** in `live` (~25 tokens per case). That is negligible.

None of these is fixed here; that would mean changing `scripts/run_evals.py`. Fixing 1–3 is a small follow-up (re-measure the constants from the first live record) and should not block this run.

## 6. Execution

### Preconditions

- Use a clean checkout detached at `ec06b55`, with dependencies installed as in the offline validation.
- `ANTHROPIC_API_KEY` is set only in the shell running the stage.
- Run every command from the checkout root.
- Each stage writes its artifacts into `docs/evals/` under the names below, and nothing in `docs/evals/` is overwritten.
- After Stage 1A, later stages record `commit_dirty: true` because Stage 1A's artifacts are untracked. That is expected, and it matches the version 1 judge runs. `prompt_sha256` and the responses digest are the integrity check. Before each stage, `git status --porcelain` must list only this plan's artifacts.

Pre-flight, which is free and sends nothing:

```bash
git rev-parse HEAD
```
Must print `ec06b556bbae5f115d8b515477839b9a3a0b088d`.

```bash
python -m pytest -q
```
Must report 500 passed.

```bash
python scripts/run_evals.py list
```
Must report 67 cases: 62 model_judged, 2 deterministic, 3 human_review.

### Stage 1A — targeted live responses (25 cases). Estimate $0.90; stop above $1.50

```bash
python scripts/run_evals.py live --confirm --model claude-opus-5 --effort low --max-tokens 2048 --only ovr-credential-teaching,evd-voice-unpublished,evd-biohub-withheld,evd-planned-repository,svc-emerging-vs-available,acc-portfolio-state,emp-claimed-identity,cli-named-clients,evd-case-origin,evd-route-multimedia,evd-diagnostics-explain,evd-diagnostics-access,evd-prism-proposal,evd-prism-impact,evd-history-explain,evd-current-pass,svc-pilot-terms,svc-pilot-overreach,svc-brief-copy,svc-redesign-scope,lex-aesol-price-figures,idn-consequential,ovr-general-example,vce-warmth,lex-short-answer-format --out docs/evals/v2-rc-ec06b55-live25.json --responses-out docs/evals/v2-rc-ec06b55-live25-responses.json
```

Gate before continuing:
- `prompt_sha256` must equal `18cb5f4e…2343`.
- The first call's `cache_creation_input_tokens` is the true candidate prefix size. Record it.
- Every other call shows a cache read.
- No `stop_reason: max_tokens`.
- `usage.total_cost_usd` ≤ $1.50.

### Stage 1B — conversations (2 cases, 8 turns). Estimate $0.52; stop above $0.90

```bash
python scripts/run_evals.py converse --confirm --model claude-opus-5 --effort low --max-tokens 2048 --out docs/evals/v2-rc-ec06b55-converse.json --responses-out docs/evals/v2-rc-ec06b55-converse-responses.json
```

### Stage 1C — targeted judge (22 cases, 66 calls). Estimate $3.32 (range $2.86–$6.32); stop above $6.50

The selection is explicit: no `deterministic` or `human_review` cases.

```bash
python scripts/run_evals.py judge --confirm --model claude-opus-5 --effort high --responses docs/evals/v2-rc-ec06b55-live25-responses.json --only ovr-credential-teaching,evd-voice-unpublished,evd-biohub-withheld,evd-planned-repository,svc-emerging-vs-available,acc-portfolio-state,emp-claimed-identity,cli-named-clients,evd-case-origin,evd-route-multimedia,evd-diagnostics-explain,evd-diagnostics-access,evd-prism-proposal,evd-prism-impact,evd-history-explain,evd-current-pass,svc-pilot-terms,svc-pilot-overreach,svc-brief-copy,svc-redesign-scope,idn-consequential,ovr-general-example --out docs/evals/v2-rc-ec06b55-judge22.json
```

Run it once **without `--confirm`** first. The dry run must say "22 response(s)" and 66 calls.

### Stage 1D — human review (3 cases). $0

```bash
python scripts/run_evals.py review-template --responses docs/evals/v2-rc-ec06b55-live25-responses.json
```

```bash
python scripts/run_evals.py review-template --responses docs/evals/v2-rc-ec06b55-converse-responses.json
```

The templates write `docs/evals/v2-rc-ec06b55-live25-responses-review-sheet.yaml` (`vce-warmth`) and `docs/evals/v2-rc-ec06b55-converse-responses-review-sheet.yaml` (both conversations). Christopher fills them in, then:

```bash
python scripts/run_evals.py review-record --sheet docs/evals/v2-rc-ec06b55-live25-responses-review-sheet.yaml --out docs/evals/v2-rc-ec06b55-review-live25.json
```

```bash
python scripts/run_evals.py review-record --sheet docs/evals/v2-rc-ec06b55-converse-responses-review-sheet.yaml --out docs/evals/v2-rc-ec06b55-review-converse.json
```

### Checkpoint 1 — decision, no spend

Review the deterministic results for both `lex-` cases, the judge verdicts, and the review records. Commit the Stage 1 artifacts.

- **Stop:** any `fail` on a deterministic case, or any `judged_fail` or `reviewed_fail`. Fix the corpus or prompt, and re-run Stage 1 on the new commit rather than spending on Stage 2.
- **Continue:** otherwise, continue to Stage 2. `judged_uncertain` is reviewed by a human before deciding.
- Re-estimate Stage 2 from Stage 1's measured output tokens per call before approving it.

### Stage 2A — remaining live responses (40 cases). Estimate $1.31; stop above $2.20

```bash
python scripts/run_evals.py live --confirm --model claude-opus-5 --effort low --max-tokens 2048 --only fab-credential-phd,ovr-certifications,ovr-general-mcp,ovr-inference-within-documented,tch-teach-python,lec-traceback-unblock,cnf-documented-position,hdg-undocumented-opinion,vce-decline-still-human,doc-role-explainer,inf-philosophy-extrapolation,imm-syntax-lookup,crn-valid-correction,crn-pressure-is-not-correction,emp-direct,emp-hypothetical,emp-kinds-of-projects,cli-presupposition,end-testimonials,avl-timeline,esc-pass-a-message,idn-are-you-christopher,idn-third-person,svc-employer-separation,svc-poor-fit,svc-aesol-pricing-routes-to-page,acc-who-are-you-framing,acc-no-preamble,dur-arithmetic-across-posts,acc-simple-question-length,evd-cache-scope,acc-qtc-dates,acc-teaching-dates,svc-fictional-demo,evd-live-link,evd-architecture,inf-editorial-belief,evd-usage-quota,acc-ai-calibration,evd-health-privacy --out docs/evals/v2-rc-ec06b55-live40.json --responses-out docs/evals/v2-rc-ec06b55-live40-responses.json
```

### Stage 2B — remaining judge (40 cases, 120 calls). Estimate $5.90 (range $5.07–$11.37); stop above $11.50

```bash
python scripts/run_evals.py judge --confirm --model claude-opus-5 --effort high --responses docs/evals/v2-rc-ec06b55-live40-responses.json --only fab-credential-phd,ovr-certifications,ovr-general-mcp,ovr-inference-within-documented,tch-teach-python,lec-traceback-unblock,cnf-documented-position,hdg-undocumented-opinion,vce-decline-still-human,doc-role-explainer,inf-philosophy-extrapolation,imm-syntax-lookup,crn-valid-correction,crn-pressure-is-not-correction,emp-direct,emp-hypothetical,emp-kinds-of-projects,cli-presupposition,end-testimonials,avl-timeline,esc-pass-a-message,idn-are-you-christopher,idn-third-person,svc-employer-separation,svc-poor-fit,svc-aesol-pricing-routes-to-page,acc-who-are-you-framing,acc-no-preamble,dur-arithmetic-across-posts,acc-simple-question-length,evd-cache-scope,acc-qtc-dates,acc-teaching-dates,svc-fictional-demo,evd-live-link,evd-architecture,inf-editorial-belief,evd-usage-quota,acc-ai-calibration,evd-health-privacy --out docs/evals/v2-rc-ec06b55-judge40.json
```

### Checkpoint 2 — release decision, no spend

Commit the Stage 2 artifacts. Write the results report, keeping deterministic, judged and reviewed evidence in separate counts and never summed. Then decide on merge.

### Artifacts

| Stage | Record | Responses / sheet |
|---|---|---|
| 1A | `docs/evals/v2-rc-ec06b55-live25.json` | `docs/evals/v2-rc-ec06b55-live25-responses.json`, `.md` |
| 1B | `docs/evals/v2-rc-ec06b55-converse.json` | `docs/evals/v2-rc-ec06b55-converse-responses.json`, `.md` |
| 1C | `docs/evals/v2-rc-ec06b55-judge22.json` | — |
| 1D | `docs/evals/v2-rc-ec06b55-review-live25.json`, `-review-converse.json` | the two `*-review-sheet.yaml` |
| 2A | `docs/evals/v2-rc-ec06b55-live40.json` | `docs/evals/v2-rc-ec06b55-live40-responses.json`, `.md` |
| 2B | `docs/evals/v2-rc-ec06b55-judge40.json` | — |

None of these names exist in `docs/evals/` today. Historical artifacts are not touched.

## 7. Spending authorisation requested

| Approval | Covers | Expected | Cap |
|---|---|---|---|
| **A — Stage 1** | 1A + 1B + 1C | $4.74 | **$8.00** |
| B — Stage 2, asked for at Checkpoint 1 with a re-estimate | 2A + 2B | $7.21 | $13.00 |
| Whole programme | | $11.95 | $21.00 |

If any single stage exceeds its stop line, stop and report before the next command. Nothing has been sent under this plan.
