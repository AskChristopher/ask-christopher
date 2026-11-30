# Evaluation ledger — implementation report

Status: **implemented and validated offline. Not yet used for a paid run.**
- No API call was made and no money was spent.
- No `eval-ledger` branch exists on GitHub yet.
- Nothing was merged into `main`, the behavioural candidate `c7a2ed0` is untouched, and nothing was deployed.

Decision record: [ADR-0005](decisions/0005-evaluation-spend-ledger.md). Approved design: [governance proposal](evaluation-execution-governance-2026-11-30.md) (commit `09a6d98`), with the owner's modifications of 2026-11-30.

## 1. Branch and commit

| Item | Value |
|---|---|
| Branch | `governance/eval-ledger`, created from `main` at `6efc404` |
| Implementation commit | `1212f56e0908b5caac29a64bb60aeff78fcd9e43` |
| This report | the commit after it on the same branch |

## 2. Changed files

| File | Change |
|---|---|
| `src/ask_christopher/ledger.py` | **New.** Authorization schema and strict parser; execution state; reservations, settlement, holds, manual reconciliation, billing replacement; integer-nanodollar pricing; tokenizer-free worst-case bounds. Pure: no I/O |
| `src/ask_christopher/ledger_git.py` | **New.** The `eval-ledger` transport: fetch, read, plumbing commits with a private index, non-force push, and a `transact` loop that re-reads and re-validates after each rejection |
| `src/ask_christopher/governor.py` | **New.** Per-run controller: claim, unit reservations, per-call checks, fsynced journal, checkpoints, unknown-outcome holds, settlement |
| `src/ask_christopher/ledger_cli.py` | **New.** `ledger status / plan / authorize / reconcile / release / bill` |
| `scripts/run_evals.py` | `--confirm` additionally requires `--authorization`, `--operation` and `--out`. New flags `--ledger-remote` and `--usage-journal`. Refuses to overwrite any artifact. A clean tracked tree is required. Governor hooks are added to `live`, `converse` and `judge`, and governance stops are recorded as `governance_stop` skips. Adds the `ledger` subcommand and `_run` hooks `before_case` / `on_loop_end` |
| `tests/test_ledger.py` | **New.** 56 tests: pure model, compare-and-swap store, governor, CLI |
| `tests/test_governed_runner.py` | **New.** 9 end-to-end tests through `run_evals.main` with a fake `anthropic` module |
| `docs/decisions/0005-evaluation-spend-ledger.md` | **New.** The ADR |
| `docs/decisions/README.md` | Index row for 0005 |
| `CLAUDE.md` | Paid-run commands updated; new invariant: ledger-gated spending, plus three rules for sessions |
| `tests/evals/README.md` | "Paid runs go through the ledger" section |
| `docs/evaluation-ledger-implementation-2026-11-30.md` | This report |

**Not touched:**
- `prompts/`, `knowledge/` and `tests/evals/cases.yaml` (zero-line diff against `main`)
- `src/ask_christopher/prompt.py`, `judge.py`, `evals.py`, `client.py`, `repl.py`, `web.py`
- every historical artifact under `docs/evals/`
- the release branches

## 3. Architecture decision

See [ADR-0005](decisions/0005-evaluation-spend-ledger.md). In one paragraph:

Paid runs coordinate through a dedicated branch of the existing GitHub repository, using a non-force push as a compare-and-swap. A run claims a single global lock. Before each batch it pushes a reservation of the conservative maximum. It journals each call locally and checkpoints it remotely, then settles each batch against recorded usage, releasing only the unused amount. A request with an unknown billing outcome keeps its full reservation and the lock until a person reconciles it.

## 4. Authorization and execution-state schema

### Authorization: `ledger/authorizations/<auth_id>.yaml` (append-only)

```yaml
schema: 1
auth_id: 2026-12-01-c7a2ed0-diag-x2          # the unique execution identifier
approved_by: Christopher Mathews
approval_reference: "where and when the owner approved it"   # public: no private content
created_at: "2026-12-01T15:00:00Z"
expires_at: "2026-12-02T15:00:00Z"
candidate_commit: "<40-char commit the run must be at>"
prompt_sha256: "<assistant prefix sha256>"
judge_prompt_sha256: "<judge prefix sha256>"
cases_sha256: "<tests/evals/cases.yaml sha256>"
model: claude-opus-5                          # must be in the price table
cap_usd: "4.00"                               # quoted; parsed exactly
operations:                                   # each runs at most once
  - {id: s1-live,  mode: live,  cases: [...], sample: 1, effort: low,  max_tokens: 2048}
  - {id: s1-judge, mode: judge, cases: [...], sample: 1, effort: high, max_tokens: 8192,
     responses_from: s1-live}
```

Validation is strict:
- Unknown or missing keys are refused.
- Ids are lowercase, 3–81 characters.
- Commits must be full 40-character ids; hashes must be 64-character hex.
- Timestamps carry a timezone, and expiry must be after creation.
- The cap must be a quoted decimal; floats are refused.
- Modes are `live`, `converse` or `judge`.
- Case lists are non-empty and unique.
- A `judge` operation must name an earlier non-judge operation in `responses_from`, and judge only cases that operation produced.

### Execution state: `ledger/executions/<auth_id>.yaml`

```yaml
schema: 1
execution_id: <auth_id>
authorization_sha256: <sha256 of the authorization file at first claim>   # tamper check
cap_nanos: 4000000000
operations:
  s1-live: {status: completed, holder: null, started_at, finished_at,
            cases_completed: [...], cases_not_run: [...],
            artifacts: [{kind, path, sha256}, ...]}
  s1-judge: {status: pending, holder: null}
reservations:
  - {id: r0001, operation: s1-live, holder: h-<random>, created_at,
     reserved_nanos, consumed_nanos, held_nanos, calls,
     status: open | settled | held, settled_at, settled_by: runner | manual,
     evidence?, held_reason?, overrun?}
billing:
  - {id: b001, covers: [r0001, r0002], billed_nanos, source, recorded_at}
log: [{at, event, operation | reservation, ...}]
```

Operation status moves `pending` → `running`, then to one of `completed`, `partial` or `needs_reconciliation`, and from there to `reconciled`. An operation that never reserved anything is returned to `pending` when its run ends.

**Committed spend** is the sum, over reservations not covered by a billing entry, of:
- open or held: the reserved amount (or the consumed amount, if larger)
- settled: the consumed amount

plus the sum of billing entries. **Available** is the cap minus committed. A billing entry replaces the estimates it covers. A reservation can be covered once, and only after it is settled.

### Other ledger files

- `ledger/LOCK`: `{execution, operation, holder, claimed_at}` for the one running operation, or absent.
- `ledger/usage/<auth_id>/<op_id>.jsonl`: one line per call, with these fields:
  - seq, reservation, unit, outcome (`ok`, `billed_error` or `unknown`)
  - request_id, and the four token counts
  - stop_reason
  - `estimated_cost_nanos`, `worst_case_nanos` (or `held_nanos`)
  - timestamp

  A local copy (`--usage-journal`, default `OUT.usage.jsonl`) is fsynced line by line.

**Never in the ledger:** API keys, environment values, prompts, responses, or the owner's email. Holders are random tokens, not hostnames or session ids. A test plants a fake key in the environment and asserts it reaches no ledger file, journal, record or responses file.

## 5. Offline test results

| Suite | Result |
|---|---|
| `main` at `6efc404`, before | 500 passed |
| `governance/eval-ledger` at `1212f56` | **565 passed** (500 existing + 65 new), about 18 s, no network, no key |
| Trial merge of `1212f56` onto `c7a2ed0` (discarded) | **565 passed**, no conflicts. Prompt fingerprint unchanged at `595347885649…e830`, 129,923 bytes; judge `576185069b66…d945` |

The fifteen additional acceptance tests requested, mapped to the tests that cover them:

| Requirement | Test(s) |
|---|---|
| Two sessions claiming different authorizations concurrently | `test_two_sessions_claiming_different_authorizations_concurrently` (plus the same-authorization race) |
| Duplicate invocation of a completed operation | `test_a_completed_operation_cannot_be_run_again`; end to end in `test_live_then_judge_under_one_authorization` |
| One authorization, multiple modes | `test_one_authorization_covers_live_then_judge`; `test_live_then_judge_under_one_authorization` |
| Additional unauthorized sample | `test_an_additional_unauthorized_sample_is_refused` |
| Remote reservation failure before a request | `test_remote_reservation_failure_means_nothing_is_sent` (asserts zero sends) |
| Crash after reservation, before sending | `test_crash_after_reservation_before_sending_keeps_lock_and_reservation` |
| Crash after sending, before usage persistence | `test_crash_after_sending_before_usage_is_persisted_counts_the_full_reservation` |
| Ambiguous request outcome | `test_an_unknown_outcome_holds_the_reservation_and_the_lock`; `test_an_unknown_request_outcome_holds_money_and_lock` (end to end, nothing re-sent) |
| Failed reconciliation push | `test_failed_settlement_push_leaves_the_conservative_state_visible`; `test_a_failed_manual_reconciliation_push_changes_nothing` |
| Expiry during execution | `test_expiry_during_execution_stops_at_the_next_unit` |
| Insufficient budget for the next request | `test_insufficient_budget_stops_cleanly_with_partial_coverage` |
| Successful partial completion within the cap | the same test (3 of 4 units, committed ≤ cap); `test_budget_exhaustion_records_a_partial_run_honestly` (end to end; record and skips labelled) |
| No reservation or billing double-counting | `test_billing_replaces_estimates_rather_than_adding_to_them`; `test_provider_billing_is_recorded_without_double_counting`; `test_open_and_held_reservations_count_in_full_and_settled_ones_at_consumption` |
| Price and output-limit boundaries | `test_planning_boundary_equal_fits_one_nano_over_does_not`; `test_the_first_reservation_boundary_is_exact` (cap equal to the worst case sends 1; one nanodollar less sends 0); `test_worst_case_uses_the_cache_write_rate_and_full_output_limit`; `test_unpriced_models_and_unpriced_sizes_fail_closed` |
| Refusal to overwrite artifacts | `test_existing_artifacts_are_never_overwritten` (record, responses `.md`, journal; no client constructed, no claim) |

Also covered:
- `--confirm` alone exits 2 with no client
- a dry run never touches the ledger
- a mismatched case list is refused before any request
- each binding field mismatches in turn (9 parameterised cases)
- an expired authorization is refused at claim
- authorizations are append-only, and one edited after its execution began is refused
- the price table matches `client.py` exactly
- a conversation reserves and settles as one unit
- all new modules are ASCII

## 6. Concurrency and crash-recovery demonstration

Run through the real code against a scratch bare repository standing in for GitHub. The authorization is a demonstration file with placeholder fingerprints; nothing was sent to any API.

```
== 1. owner publishes the authorization
Published ledger/authorizations/demo-diag-x2.yaml (sha256 2837191c…e60f).
Approved by: Demo Owner. Cap $4.0000.

== 2. session B reads the ledger, then session A claims first (a race)
A: claimed s1-live
B: refused -> the ledger is locked by demo-diag-x2/s1-live since 2026-11-30T21:22:44+00:00.
   No takeover: wait, or reconcile it.

== 3. A reserves for its first unit, sends, and its container dies mid-request

== 4. any session can see the outstanding reservation and the held lock
LOCK held: demo-diag-x2/s1-live since 2026-11-30T21:22:44+00:00 (holder h-7174c0842f8632e6)
demo-diag-x2
  cap $4.0000   expires 2099-01-01T00:00:00+00:00
  committed $2.60960625   available $1.39039375
  op s1-live                  running
  op s2-live                  pending
  r0001 s1-live              open     reserved $2.60960625 consumed $0.0000 calls 0

== 5. B tries to start sample 2: refused, no takeover
B: refused -> the ledger is locked by demo-diag-x2/s1-live …

== 6. the owner reconciles from the Console figure; the lock is released
Reconciled demo-diag-x2/r0001.
LOCK: free
  committed $0.3053   available $3.6947
  op s1-live                  reconciled
  r0001 s1-live              settled  reserved $2.60960625 consumed $0.3053 calls 0

== 7. sample 2 can now run (operation s1-live stays reconciled, never re-runnable)
B: claimed s2-live
```

**Reading it.** The $2.61 reservation covered all three units of `s1-live` at the byte bound, because the cap allowed it. After the crash it stayed counted in full until a person supplied a figure and evidence. A figure is never assumed.

**How this would have prevented the duplicate Stage 1:**
1. Run A's claim and its reservations would have been on GitHub from 17:00. Run A's results files staying in its container would not have hidden them.
2. Run B, at 18:09, would have found its operation `completed`, so it could not run twice. It also could not have run under a new operation in the same authorization, because the committed $4.85 left less than Stage 1's next reservation.
3. Had both started in the same second, the compare-and-swap would have admitted only one.

## 7. Known limitations

1. **Application-level enforcement.** Only `run_evals.py live|converse|judge` is gated. These spend on the same key without the ledger knowing:
   - `ask_christopher.repl`
   - `scripts/first_conversation.py` and `scripts/cache_experiment.py`
   - `ask_christopher.web`
   - any direct SDK call

   Only a provider-side limit binds everything (§10).
2. **Authorization authenticity is procedural, not cryptographic.** Sessions use the owner's GitHub credentials, and GitHub's API can create *verified* commits under the token's user, so neither commit authorship nor signatures distinguish the owner from a session. The safeguards that remain:
   - `approved_by` and `approval_reference`
   - append-only authorizations, with a tamper check on first claim
   - the CLAUDE.md rule
   - the push-approval prompt in sessions where pushes need one

   A stronger option, if wanted later, is an owner-only GitHub identity with a ruleset restricting who may update `eval-ledger`. That would mean sessions could not push the ledger, so every claim would go through the owner.
3. **The repository is public** (confirmed read-only via the API on 2026-11-30). Everything on `eval-ledger` is world-readable: spend figures, request ids, approval references. Keep approval references free of private content.
4. **No branch protection exists today.** There are no rulesets, and `main` is unprotected. Anyone with write access could force-push or delete `eval-ledger`, rewriting history. §10 lists the free setting that prevents this.
5. **Pessimistic first reservation.** Until a call reports the prefix's token count, the prefix is bounded by its byte count, about 3.2 times its real token count. A judge case's first reservation at `c7a2ed0`'s sizes is about **$2.43**, and a live case's about **$0.87**. Each operation starts unobserved; carrying the observed prefix size between operations of the same execution is a possible refinement, not implemented.
6. **Pricing assumptions are hard-coded:**
   - `claude-opus-5` list prices, the same table as `client.py`
   - 5-minute cache writes
   - no long-context surcharge, with bounds above 200,000 input tokens refused

   A price change, the 1-hour cache tier or batch pricing needs a code change; an unpriced model fails closed.
7. ~~Mid-unit stops are deferred.~~ **Superseded by the review correction:** every halt now stops the very next request, mid-unit included. See [the review corrections](evaluation-ledger-review-corrections-2026-11-30.md).
8. **Settlement after a run's last push fails** leaves the full reservation and the lock on the remote until `ledger reconcile`. That is conservative, but manual.
9. **Expiry uses the container's clock.** Small skew is tolerated, not corrected.
10. **Ledger pushes may need approval.** In this environment a push can require a permission prompt. Without a rule allowing pushes to `eval-ledger`, every reservation and checkpoint prompts. If a prompt is declined, the run stops before sending, which is safe.

## 8. Updated diagnostic retest pricing for `c7a2ed0`

Measured with the governance code on a trial merge with `c7a2ed0`: assistant prefix 129,923 bytes, judge prefix 90,972 bytes. Expected figures use run B's calibration (prefix ≈ 40,012 / 28,335 tokens; 400 / 1,209 output tokens per live / judge call; 930-token judge briefs).

| Option | Calls | Expected spend | Realistic worst¹ | Byte-bound every call² | Min. cap to complete at expected spend³ | Min. cap to complete at realistic worst³ |
|---|---|---|---|---|---|---|
| 1. One focused sample (live 3, judge 2 × 3) | 9 | **$0.78** | $3.23 | $7.47 | $2.75 | $3.34 |
| 2. Two focused samples | 18 | **$1.56** | $6.47 | $14.94 | $3.53 | $6.58 |
| 3. Targeted 12 (live 12, judge 11 × 3) | 45 | **$2.37** | $16.43 | $37.22 | $3.49 | $16.53 |

¹ Every call misses the cache and returns `max_tokens`, at measured prompt sizes. This is the most the provider could bill.

² Every call priced at its byte bound, never tightened. This is the governor's most pessimistic accounting, not a spend.

³ From a simulation of the governor's actual reservation sequence (byte-bound first unit per operation, observed bounds after). Below this cap, the run stops early and records partial coverage. It never spends more than the cap.

`ledger plan` at the trial merge prints, for the four-operation two-sample authorization: $14.94 conservative maximum ($2.61 and $4.86 per live and judge operation), $7.02 once prefixes are observed.

**The $4.00 vs $6.47 question, resolved.** These are different quantities. The cap is the most that can be spent; $6.47 is what full completion would cost if every call hit its worst case.

**With a $4.00 cap on two samples:**
- Spend can never exceed $4.00.
- At expected spend the run completes. It needs $3.53, leaving about $0.47 of headroom.
- If the first sample costs near its realistic worst ($3.23), the second sample stops at its first judge reservation. The record and ledger then show `partial`, with the cases not run.

**To guarantee completion even at the realistic worst**, the cap would have to be $6.58.

**Recommendation:** $4.00, accepting a small risk of incomplete coverage in exchange for a hard ceiling close to the original intent.

## 9. Example operator workflow (after integration; illustrative)

**Owner,** once per approval:
1. Write the authorization from the template in §4.
   - Commit: the integrated candidate.
   - Fingerprints: from `ledger plan`'s checkout, or from `pytest`'s pin and `sha256sum tests/evals/cases.yaml`.
   - Cap, expiry, and one operation per command and sample.
2. Price it offline:

```bash
python scripts/run_evals.py ledger plan --file auth.yaml
```

3. Publish it (or instruct a session to, explicitly):

```bash
python scripts/run_evals.py ledger authorize --file auth.yaml
```

**Session,** per operation, from a clean checkout at the authorized commit:

```bash
python scripts/run_evals.py ledger status
```

```bash
ANTHROPIC_API_KEY="$ASK_EVAL_API_KEY" python scripts/run_evals.py live --confirm --authorization 2026-12-01-c7a2ed0-diag-x2 --operation s1-live --out docs/evals/v2-rc-c7a2ed0-diag-s1-live3.json --responses-out docs/evals/v2-rc-c7a2ed0-diag-s1-live3-responses.json --max-tokens 2048 --effort low
```

```bash
ANTHROPIC_API_KEY="$ASK_EVAL_API_KEY" python scripts/run_evals.py judge --confirm --authorization 2026-12-01-c7a2ed0-diag-x2 --operation s1-judge --responses docs/evals/v2-rc-c7a2ed0-diag-s1-live3-responses.json --out docs/evals/v2-rc-c7a2ed0-diag-s1-judge2.json
```

Then repeat for `s2-live` and `s2-judge`, and commit the records and journals.

**If a run ends `needs_reconciliation`:**
1. The owner reads the Console for the affected window.
2. Then reconciles with the figure and its evidence:

```bash
python scripts/run_evals.py ledger reconcile --execution 2026-12-01-c7a2ed0-diag-x2 --reservation r0003 --settle-usd 0.0421 --evidence "Console usage 2026-12-01 15:20-15:25 UTC"
```

3. Where only the full figure is defensible, use `--settle-at-reserved` instead.

**After the billing cycle,** optionally replace estimates with the bill:

```bash
python scripts/run_evals.py ledger bill --execution 2026-12-01-c7a2ed0-diag-x2 --covers r0001,r0002,r0003 --billed-usd 1.61 --source "Anthropic Console usage export, 2026-12-01"
```

## 10. Manual setup (owner; nothing here was changed by this work)

**GitHub (free, settings only):**
1. After the first `ledger authorize` creates `eval-ledger`, add a **branch ruleset** for `eval-ledger`:
   - restrict deletions
   - block force pushes

   Do **not** require signed commits or pull requests on it: ledger commits are unsigned plumbing commits and must be pushed directly.
2. Optionally protect `main` the same way. That is separate from this work.

**Claude Code sessions:** if pushes prompt for approval, allow non-force pushes to `eval-ledger` for evaluation sessions. Otherwise each reservation and checkpoint will prompt, and a declined prompt stops the run before sending.

**Anthropic Console (the only provider-enforced control):**
1. Create a dedicated workspace for evaluations, with its own API key, and store that key as `ASK_EVAL_API_KEY`.
2. If the account offers workspace spend limits, set one, e.g. a monthly limit sized to approved evaluation budgets. That caps *all* spend on the key, including paths the ledger cannot see.
3. Use the workspace's usage view as the authoritative figure for `ledger reconcile` and `ledger bill`.

## 11. Integration plan (not performed)

- **Clean integration.** `scripts/` and `src/` are identical on `main` and `c7a2ed0`, so the governance commit applies to either without conflict. The trial merge confirmed it, with all 565 tests passing.
- **Behaviour unchanged.** The commit touches no file under `prompts/` or `knowledge/`, nor `cases.yaml`, so the assembled assistant prefix (`59534788…e830`, 129,923 bytes), the judge prefix (`57618506…d945`) and the cases fingerprint (`6eb1aa8d…ca20f`) are unchanged. So is every acceptance criterion.
- **Suggested order, each step needing approval:**
  1. Review this branch.
  2. Merge `governance/eval-ledger` into `release/2026-11-30-candidate` with a merge commit. That produces a new candidate commit with the same prompt fingerprint and the ledger runner.
  3. Write the diagnostic authorization against **that** commit id.
  4. After the release gates pass, the release branch carries both into `main` together.

  The alternative, merging governance into `main` first, is equally clean, but it changes `main` before any paid run has exercised the ledger.
- **What changes for the candidate:** only its commit id, which the authorization binds. `test_prompt.py`'s pin is unaffected.
