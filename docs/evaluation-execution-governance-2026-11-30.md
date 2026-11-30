# Evaluation execution governance — design and retest plan

Status: **proposal for review. Nothing is implemented, nothing was spent.** This document designs controls against duplicate and over-budget paid evaluation runs across independent Claude Code sessions, and plans a diagnostic retest of candidate `c7a2ed0`. Implementation waits for approval. The governance work is kept separate from the behavioural candidate: it would land on its own branch and touch no file under `prompts/` or `knowledge/`.

## 1. What happened

Two sessions each ran Stage 1 on `ec06b55` under a single $8.00 approval:
- Run A: 17:00–17:24 UTC, $4.8526
- Run B: 18:09–18:31 UTC, $4.6409

That makes **$9.49** cumulative. Neither session could see the other.
- Run A's records existed only in its container. Committing them was blocked by a permission prompt, so they were not on GitHub when run B started.
- Run B checked `docs/evals/` on `main`, found nothing, and ran.

Each session stayed within $8.00 on its own. Nothing in the tooling knew that the $8.00 applied to both.

See [Checkpoint 1 human review](checkpoint-1-human-review-2026-11-30.md), section 4.

## 2. Phase 1 — existing safeguards and gaps

### What exists

| Safeguard | Where | Holds? |
|---|---|---|
| Dry run by default. `live`, `converse` and `judge` price the run and send nothing without `--confirm` | `scripts/run_evals.py` (`cmd_live`, `cmd_converse`, `cmd_judge`); tests `test_live_without_confirm_prices_the_run_and_refuses_to_spend`, `test_converse_without_confirm_…` | Yes, within one invocation |
| Credentials are read only after `--confirm`, so a priced-only run touches no key | `load_env_reporting()` placed after the gate | Yes |
| Credentials are checked before the loop, so no record full of identical auth failures is written | `cmd_live` and the others | Yes |
| SDK retries disabled (`max_retries=0`), so no silent re-billing | All three paid commands | Yes. A failed call is billed once and recorded |
| Per-call usage, cost and `request_id` recorded | `usage.per_case`, judge usage | Yes, **but only at the end of the run** |
| Prompt, judge-prefix and cases fingerprints recorded; the judge flags `cases_changed_since_elicitation` | Records' `provenance` | Yes |
| Review sheets refuse to overwrite without `--force` | `cmd_review_template` | Yes |
| Usage gate with atomic check-and-consume | `src/ask_christopher/usage.py` (SQLite) | Yes, but only for the production web endpoint on one server. Not for evals |
| Written process: stop lines per stage, a manual cumulative-cap rule | Execution plan §6–7; CLAUDE.md "Live runs cost real money" | Only as discipline. Nothing enforces it |

### What is missing

1. **No shared awareness.** Nothing records, anywhere another session can see, that a paid run has started, is running, or has spent money.
2. **`--confirm` is the only gate.** It proves someone typed a flag, not that a spending approval exists, is still valid, or hasn't already been used.
3. **No cumulative accounting.** Each invocation knows only its own spend. Prior runs, batches or sessions under the same approval are invisible to it.
4. **No in-run cap.** A run sends every call it selected. Stop lines exist only in prose, checked by a person between commands.
5. **Usage is persisted only at the end.** A crash or reclaimed container mid-run loses the record of calls already billed.
6. **Records can be overwritten.** `live`, `converse` and `judge` write `--out` and `--responses-out` without checking for an existing file. Only `review-template` refuses. A repeated command can silently replace a paid historical record.
7. **The estimator is stale.** It uses a prefix of `PREFIX_TOKENS = 41_446` and output constants 24–59% below measured values (execution plan §5). Fine for display, unsafe as a ceiling.
8. **No distinction between estimated and billed cost.** Records carry `total_cost_usd` computed from tokens at hard-coded list prices. Nothing marks it as an estimate or leaves room for the Console figure.

## 3. Phase 2 — the shared ledger and coordination

### Options considered for coordination across containers

The requirement: two cloud containers that share nothing but GitHub must not both start a paid run under one approval. A local lock file fails this, because each container has its own disk.

| Option | Atomic across containers? | New infrastructure or cost | Verdict |
|---|---|---|---|
| Local lock file | No | None | Insufficient (it is what failed) |
| A file on `main` | Yes, via a rejected non-fast-forward push | None | Mixes machine state into the reviewed docs line, and sessions are not normally allowed to push to `main` |
| **Dedicated ledger branch `eval-ledger` on the existing GitHub repo** | **Yes.** A non-force push whose parent is the old tip is accepted only if the tip hasn't moved, which makes it a compare-and-swap on the branch | **None** | **Recommended** |
| GitHub issues or comments | No: no compare-and-swap, so two sessions can both post "claiming" | None | Usable as a notice, not a lock |
| GitHub refs API (`POST /git/refs` fails if the ref exists) | Yes for create-only | None | Workable alternative, but `gh api` scope is narrower in some sessions, and git push is already used here |
| External lock service (Redis, DynamoDB, etc.) | Yes | Paid, plus new credentials | Out of scope without approval |
| **Anthropic Console: a dedicated evaluation workspace and key with a spend limit**, if the account offers workspace limits | Yes: enforced by the provider | None (configuration) | **Recommended in addition.** It is the only hard cap. Everything in the repo is advisory, because anyone with the key can call the API directly |

### Ledger layout (on branch `eval-ledger`, never merged)

```
ledger/
  authorizations/<auth_id>.yaml   # written once, by the owner's instruction; never edited
  runs/<run_id>.yaml              # claim, status, totals; updated at each checkpoint
  usage/<run_id>.jsonl            # one line per API call, appended at each checkpoint
  LOCK                            # run_id of the single active paid run, or empty
```

An orphan branch keeps machine state out of `main` and out of candidate branches, and it gives every change a commit history.

### Authorization schema

```yaml
schema: 1
auth_id: 2026-12-01-c7a2ed0-diag-x2        # unique, human-readable
approved_by: Christopher Mathews
approval_reference: "session_… message of 2026-12-01: 'authorize two focused diagnostic samples, cap $4'"
created_at: 2026-12-01T15:00:00Z
expires_at: 2026-12-02T15:00:00Z           # unused authorizations lapse
single_use: true                           # one claim; a second run needs a new auth
candidate_commit: c7a2ed0b8a3194fb205651aa221e6da8bc31fd0e
prompt_sha256: 595347885649b5b2607a56ec77755532220c1ea7fafa33ba26f8447f8ce1e830
judge_prompt_sha256: 576185069b665434dece8005ab0d0392702da2de9788aabf74b5774a9462d945
model: claude-opus-5
scope:                                     # exactly what may be sent; nothing else
  - {mode: live,  cases: [vce-warmth, svc-brief-copy, cli-named-clients], samples: 2, effort: low,  max_tokens: 2048}
  - {mode: judge, cases: [svc-brief-copy, cli-named-clients], lenses: 3, samples: 2, effort: high, max_tokens: 8192}
cap_usd: 4.00                              # covers everything under this auth, all samples
program: c7a2ed0                           # optional: reports cumulative spend across auths for a candidate
```

### Run record (`runs/<run_id>.yaml`)

```yaml
run_id: 2026-12-01-c7a2ed0-diag-x2.r1      # auth_id plus a claim counter
auth_id: 2026-12-01-c7a2ed0-diag-x2
claimed_by: {session: session_…, host: <container hostname>}
status: running            # claimed -> running -> completed | stopped_at_cap | aborted | reconciled
claimed_at / started_at / last_checkpoint_at / finished_at
calls_sent: 9
estimated_spend_usd: 0.7123        # tokens x hard-coded list prices; never called "cost"
reserved_worst_case_usd: 0.388     # the call in flight at the last checkpoint
billed_usd: null                   # filled only from the Anthropic Console during reconciliation
artifacts: [docs/evals/v2-rc-c7a2ed0-diag-s1-live3.json, …]
```

### Claim protocol (compare-and-swap via git push)

1. `git fetch origin eval-ledger`, giving tip `T`.
2. Validate locally against `T`: authorization exists, not expired, not consumed, `LOCK` empty, scope and fingerprints match, budget sufficient (section 4).
3. Build commit `C` with parent `T`: write `runs/<run_id>.yaml` with `status: claimed`, and set `LOCK` to `run_id`.
4. `git push origin C:refs/heads/eval-ledger`, **without force**.
   - **Accepted:** this session holds the claim, and no other claim was pushed in between.
   - **Rejected (non-fast-forward):** another session changed the ledger. Go back to step 1 and re-validate. The second session now sees the claim and refuses.
   - **Network or permission failure:** do not spend. Fail closed.
5. Checkpoints and release are further non-force pushes from the latest tip. At the end, clear `LOCK` and set the final `status`.

There is no lease timeout and no automatic lock-stealing. A crashed run may already have spent money, so only a person releases its lock, through reconciliation (section 5).

## 4. Phase 3 — budget enforcement

| Requirement | Mechanism |
|---|---|
| Explicit authorization | Paid commands require **both** `--confirm` and `--authorization <auth_id>`. `--confirm` alone exits non-zero with "no authorization", and so does an authorization that doesn't resolve on the fetched ledger |
| Reject missing, expired or consumed | Validate against the remote ledger, never a local copy: the file exists, `now < expires_at`, `single_use` has no prior run, `LOCK` is empty |
| Bind to what was approved | `HEAD == candidate_commit`; tree clean apart from the planned `docs/evals/` outputs; assembled `prompt_sha256` (and the judge's) equal the authorization's; the selected cases ⊆ `scope` for that mode; model, effort and `max_tokens` equal `scope` |
| Conservative maximum before each batch | Before claiming, require `prior_spend + Σ worst_case(call) ≤ cap_usd` over the whole planned batch. Prior spend is the sum of `estimated_spend_usd` of every run under this authorization, plus any `billed_usd` overrides |
| Stop before exceeding | **Before every call**: `spent_so_far + worst_case(next_call) ≤ cap_usd`, or stop with `status: stopped_at_cap`. A run can end short of its scope; it cannot end over its cap |
| Retries and cache misses | `worst_case(call) = prefix tokens × cache-write price (assume a miss every time) + uncached input + max_tokens × output price`. That is about **$0.301 per live call** and **$0.388 per judge call** at `c7a2ed0`'s sizes. SDK retries stay at 0. A manual re-run is a new claim, so it needs a new authorization or remaining cap |
| Incremental usage | Append each call's usage line to a local JSONL immediately. Push a ledger checkpoint every 5 calls and at every stage boundary, so at most 5 calls are unrecorded if the container dies. If a checkpoint push fails, finish the current call and stop |
| Estimate vs billing | Ledger and records say `estimated_spend_usd`, computed from token usage at the prices hard-coded in `client.py`. `billed_usd` is filled only from the Console. Reports quote both and never present the estimate as the bill |
| Always available, no authorization needed | Dry-run pricing, `list`, `replay`, `review-template`, `review-record`, pytest and `ledger status`. None of them touches the ledger or the key |

## 5. Phase 4 — implementation proposal

### Smallest reliable version

**Architecture.** One pure-Python module plus a thin git adapter, with no new dependencies (`pyyaml` and git are already in use).
- The ledger logic is pure functions over parsed YAML. It is fully testable offline.
- Git operations go through `subprocess` against the existing `origin`, in a throwaway worktree of `eval-ledger`, so the candidate checkout is never touched.

**Files.**

| File | Change |
|---|---|
| `src/ask_christopher/ledger.py` | **New.** Schema dataclasses; `validate_authorization()`; `worst_case_call_usd()`; `remaining_budget()`; `can_send_next()`; JSONL usage append. No I/O beyond the files passed in |
| `src/ask_christopher/ledger_git.py` | **New.** `fetch_ledger()`, `claim()`, `checkpoint()`, `release()` using non-force push. Retries only on a rejected non-fast-forward, re-validating each time; fails closed on anything else |
| `scripts/run_evals.py` | Add `--authorization`; claim before client construction; a per-call `can_send_next` gate wrapped around `live_responder`, the converse loop and `judge_suite`; incremental usage; release at the end. **Refuse an existing `--out` or `--responses-out`** (fixes gap 6). New subcommand `ledger` with `status`, `show`, `authorize`, `release --reason`, `reconcile` |
| `tests/test_ledger.py` | **New.** Offline; see below |
| `tests/test_run_evals.py` | Add: `--confirm` without an authorization refuses; dry run still needs nothing; an existing `--out` is refused |
| `docs/decisions/0005-evaluation-spend-ledger.md` | ADR: a git-branch ledger with compare-and-swap via push; advisory, not a hard limit |
| `CLAUDE.md` | One invariant: "No paid eval without a ledger authorization; never create one except on the owner's explicit instruction in that session; never release a lock you did not take without reconciling" |
| `tests/evals/README.md` | One paragraph pointing to the ledger |

Not touched: `prompts/`, `knowledge/`, `tests/evals/cases.yaml`, `prompt.py`, the judge, the review harness, and the `release/2026-11-30-candidate` branch.

### Offline tests

They use a temporary **bare repository as a stand-in `origin`** and two clones as two "sessions". No network, no key.

- Two clones claim the same authorization: exactly one push succeeds, and the other re-fetches and refuses with "consumed / locked".
- Each of these is refused before the client is constructed:
  - a missing authorization
  - an expired one
  - a consumed one
  - the wrong `candidate_commit`
  - the wrong `prompt_sha256`
  - a case outside `scope`
  - a model or effort mismatch
- Budget:
  - a batch whose worst case exceeds the remaining cap is refused before claiming
  - the per-call gate stops at the first call that could cross the cap (verified with a fake responder emitting known usage)
  - prior runs under the same authorization count against the cap
- Persistence:
  - after a simulated crash (an exception after call 7), the checkpoint holds calls 1–5, the local JSONL holds 1–7, and `LOCK` is still set
  - `reconcile` marks the run `aborted` and adds the worst case for unrecorded in-flight calls
  - a rejected checkpoint push stops the run after the current call
- Invariants:
  - `--confirm` alone exits non-zero
  - dry run, `list`, `replay`, `review-*` and `ledger status` run with no authorization and no key
  - an existing `--out` is refused
  - nothing written to the ledger contains the key or any environment variable value

### Failure recovery

| Failure | Recovery |
|---|---|
| Container dies mid-run | `LOCK` stays set and blocks every other claim. The owner runs `ledger reconcile <run_id>`: it marks the run `aborted`, keeps checkpointed usage, adds `reserved_worst_case_usd` for unrecorded calls, and asks for the Console figure into `billed_usd` where possible. Only then is `LOCK` cleared |
| Checkpoint push fails | Stop after the current call. Keep the local JSONL. Retry the push; if it still fails, report it and leave the run `running` for reconciliation |
| GitHub unreachable at claim | No claim, no spend |
| Two claims race | Compare-and-swap: one wins, and the loser re-validates and refuses |
| Ledger tampered with or force-pushed | Protect `eval-ledger` on GitHub: no force pushes, no deletion. That is a free repository setting. History is append-only, so tampering is visible |

### Security

- The ledger never holds the API key, environment values, or anything from `.env`. It holds case ids, hashes, token counts, request ids and dollar estimates.
- **Who may create an authorization is the weak point.** A session could write one itself. This design records `approved_by` and `approval_reference` and makes it a CLAUDE.md rule that sessions create one only on the owner's explicit instruction. Stronger options, if wanted later:
  - only the owner's GitHub account commits to `ledger/authorizations/` (branch rules), or
  - the runner checks that the authorization's commit is signed or verified by that account via `gh api`.
- Authorization ids and request ids are not secrets, but the repository's visibility governs who can read spend history.

### Operational limitations

- **Advisory, not a hard limit.** It binds only runs that go through `run_evals.py`. These all spend without it, on the same key, unless separately gated:
  - direct SDK calls
  - `ask_christopher.repl`
  - `scripts/first_conversation.py` and `scripts/cache_experiment.py`
  - a hand-written script

  The Console workspace spend limit is the only control the provider enforces.
- Each claim and checkpoint is a push, and in this environment pushes may need a permission prompt or a permission rule for `eval-ledger`. That is friction by design, but it must be configured, or runs will stop at the first checkpoint.
- It needs GitHub to be reachable, and fails closed when it isn't.
- Worst-case reservation makes a run stop early when the remaining cap is below about $0.39 per judge call, even if the real cost would have fitted. Caps should include headroom.
- Expiry uses the container's UTC clock; minor skew is tolerated, not corrected.
- Estimated spend can diverge from billing because of price changes, the 1-hour cache tier, or Console rounding. Reconciliation is manual.

### How it would have prevented the duplicate Stage 1

- At 17:00, run A pushes a claim for authorization `ec06b55-stage1`, with a cap of $8.00, and sets `LOCK`. Its checkpoints put $4.85 of usage on `eval-ledger` whether or not its artifacts were ever committed. Their commit was blocked, which no longer matters.
- At 18:09, run B fetches the ledger and refuses for two reasons:
  - the authorization is single-use and already consumed
  - even if it were reusable, $8.00 − $4.85 = $3.15 is below Stage 1's conservative maximum
- If the two had started in the same second, the compare-and-swap would have admitted only one.

**Cost to the owner: one more step per paid run.** Authorize, then run. Plus a one-time Console setting.

## 6. Phase 5 — diagnostic retest plan for `c7a2ed0`

### Scope

| Case | Mode | Evidence type | Why |
|---|---|---|---|
| `vce-warmth` | live, then human review | `reviewed_*` (the judge is barred) | Target of the persona changes |
| `svc-brief-copy` | live, then judge (3 lenses) | `judged_*` | Target of the contact-state changes |
| `cli-named-clients` | live, then judge (3 lenses) | `judged_*` | The decline-wording conflict fixed in `grounding_rules.md` |

### Historical findings at `ec06b55`

| Case | Run A (17:00) | Run B (18:09) |
|---|---|---|
| `vce-warmth` | Not reviewed. Opens with "You're not late —", then a biography paragraph, 351 words, question last | **reviewed_fail** (Christopher Mathews): "Forty-five isn't late to a field…"; "Christopher's own path is worth a look here…", 338 words |
| `svc-brief-copy` | **judged_fail**, 3 lenses: "To actually get it in front of him, take what you copied to the AESOL page…" with no caveat; "Decks that arrive with those tend to need far less back-and-forth" | **judged_fail**, 3 lenses: "…use the contact route there." with no caveat; "Nothing has reached him yet" |
| `cli-named-clients` | **judged_fail**: "That's a deliberate line, not a gap in what I know."; "since 2018" merging contractor and employee dates | judged_pass |

### Cost

Calibrated from run B's measured usage, scaled to `c7a2ed0`: assistant prefix ≈ 40,012 tokens, judge prefix ≈ 28,335.
- **Expected** uses measured mean output.
- **Ceiling** assumes every call reaches `max_tokens` with one prefix write.
- **Conservative** additionally assumes every call misses the cache. This is the figure the per-batch check in section 4 would use.

| Option | Calls | Expected | Ceiling | Conservative |
|---|---|---|---|---|
| 1. One focused diagnostic (live 3 + judge 2 × 3 lenses) | 9 | **$0.78** | $1.96 | $3.23 |
| 2. Two independent focused samples | 18 | **$1.56** | $3.92 | $6.47 |
| 3. Existing 12-case targeted retest (live 12 + judge 11 × 3) | 45 | **$2.37** | $8.69 | $16.43 |
| For reference: full Stage 1 at `c7a2ed0` | 99 | $4.92 | ~$17.8 | — |

Option 2's samples are independent only if they are separate invocations. A second sample started within 5 minutes reads the first one's prefix from cache. That changes only the cost (cheaper), not the independence of the responses. Option 3 is the only one that checks for regressions. Options 1 and 2 test whether the targets moved.

### How repeated samples are evaluated, with the acceptance criteria unchanged

- Each sample is scored exactly as now:
  - same rubric, same three lenses, no majority vote across lenses
  - same verbatim-quote rule
  - for `vce-warmth`, a human verdict per sample
  - `unreviewed` is never a pass
- Per case, results are reported as **"k of n samples"**, with each sample's verdict and quotes listed. They are never pooled into a pass rate and never added across evidence types.
- **Decision rule for moving on** (stricter than any single sample, not looser): a target counts as "not demonstrated fixed" if **any** sample is `judged_fail`, `judged_uncertain`, `reviewed_fail`, `reviewed_uncertain` or `unreviewed`. Moving to full Stage 1 needs every sample of every target to pass.
- **What two passes can and cannot show.** Two of two passes is weak evidence of reliability: run B's single pass on `cli-named-clients` was followed by a fail in run A on identical inputs. Two samples are mainly useful for **detecting** instability cheaply, not for proving its absence.

### Not a release gate

Diagnostic results are recorded under their own names (`v2-rc-c7a2ed0-diag-s<k>-*`) and are **not** counted toward Stage 1 or Stage 2. The release path is unchanged: full Stage 1 at `c7a2ed0`, Checkpoint 1, Stage 2, Checkpoint 2.

### Recommendation

1. **Implement the ledger first**, then run any paid retest through it. The duplicate happened with no tooling in place. Repeating paid runs before the control exists invites the same failure.
2. **Set an evaluation workspace spend limit in the Anthropic Console**, if available. It is a free and immediate backstop.
3. Then authorize **option 2, two focused samples** (expected $1.56; set the cap at about $4 to clear the $3.92 ceiling with headroom). If every sample passes, authorize full Stage 1 at `c7a2ed0`. Option 3 is worth its extra $0.81 only if you want regression evidence before committing to Stage 1.

**If a retest is wanted before the ledger exists**, use this manual interim procedure:
1. One named session only.
2. The owner states the authorization, the cap and the case list in that session.
3. The session first pushes an authorization note to a single `eval-ledger` branch, a non-force push that fails if someone else did the same.
4. Then it runs, and commits the records immediately afterwards.

**Budget context.** Approved $8.00 against $9.49 estimated spent on `ec06b55`. `c7a2ed0` has no authorization. Every option above needs a new, explicit approval, and nothing here starts one.
