# Evaluation ledger — public-data minimization, integration plan, pricing and setup

Status: **planning document. Nothing in §2–§4 has been executed.** No paid call, no authorization, no integration branch, no merge into `main`, no deployment, and no account setting changed. Companion to the [implementation report](evaluation-ledger-implementation-2026-11-30.md) and [ADR-0005](decisions/0005-evaluation-spend-ledger.md).

## 1. Public-data minimization (implemented on this branch)

The repository is public (confirmed read-only via the GitHub API), so everything on the `eval-ledger` branch is world-readable. This commit narrows what reaches it.

| Data | Before | Now | Why |
|---|---|---|---|
| Authorization id, candidate commit, fingerprints, scope, cap, expiry | ledger | **ledger** (kept) | Required to enforce and audit the approval |
| Estimated spend, reservations, settlements, operation status, case ids | ledger | **ledger** (kept) | Required for cumulative budget enforcement across sessions |
| Token counts and stop reason per call | ledger | **ledger** (kept) | Make each estimate reproducible from public data |
| **Provider request ids** | ledger and journal | **local journal only** | Not needed to account for money; see below |
| `approval_reference`, reconciliation `evidence`, billing `source`, release `reason` | unconstrained free text | **one line, ≤ 160 characters**; refused otherwise | These are references to where approval or evidence lives, never the message itself |
| `held_reason`, unspent-release reason | copied from internal halt messages (could contain git error output or a remote URL) | **fixed codes only**: `budget_exhausted`, `authorization_expired`, `reservation_not_persisted`, `reservation_exceeded`, `estimate_exceeded`, `unknown_billing_outcome`, `checkpoint_failed`, `nothing_sent` | Exception text can leak infrastructure detail |
| Usage line fields | everything in the local journal | **allow-list** (`_PUBLIC_USAGE_FIELDS` in `governor.py`) | A field added later stays local by default |
| Local journals `*.usage.jsonl` | could be committed alongside records | **git-ignored** | They are the restricted operational record |
| Holder identity | random token | random token (unchanged) | No hostname, user, session id or email is stored |

**Request ids: decision.** They are opaque identifiers useful only to the account holder:
- for matching a charge in the Console
- for a support ticket

They grant no access, so publishing them is low-risk. But the ledger does not need them to enforce or audit a budget: reconciliation uses the Console's figures for a time window. They therefore stay in the local, git-ignored journal.

**One existing exposure is left for the owner to decide.** `docs/evals/*.json` run records, including both Stage 1 runs already on `main`, publish `request_id` per call in `usage.per_case`. That is existing behaviour of `build_record`, outside the ledger. Changing it would alter the record format that later tools read, so it is not changed here.

New tests:
- `test_request_ids_stay_in_the_local_journal_not_the_public_ledger`
- `test_exception_text_never_reaches_the_ledger`, which plants credentials in an exception message
- `test_public_free_text_must_be_a_short_single_line_reference` (3 cases)
- `test_local_usage_journals_are_ignored_by_git`

The suite now has **571 tests, all passing.**

### Limitations that remain

1. **Authorization authenticity is procedural.** Sessions push with the owner's GitHub credentials, so neither commit authorship nor GitHub's "verified" mark separates an owner-published authorization from a session-published one. Protection rests on four things:
   - the CLAUDE.md rule
   - the push-approval prompt, where enabled
   - append-only authorizations with a tamper check at first claim
   - the owner reading `ledger status` before approving a run

   The only structural fix is a separation of identities: sessions without push rights to `eval-ledger`, and an owner-only identity publishing authorizations. That would also stop sessions writing reservations, so every claim would need the owner. It is not recommended at this project's scale.
2. **Application-level enforcement only.** These spend on the same key without the ledger seeing:
   - `run_evals.py` paths other than `live`, `converse` and `judge` with `--confirm`
   - the REPL
   - `scripts/first_conversation.py` and `scripts/cache_experiment.py`
   - `ask_christopher.web`
   - any direct SDK call

   A dedicated workspace spend limit (§4.3) is the only control that binds them.
3. **The ledger is still public.** Spend amounts, case ids, timings and approval references remain world-readable by design. If that is unacceptable, the remedy is a private repository for the ledger, which changes the remote, not the code (`--ledger-remote`).

## 2. Integration plan (not executed; requires independent review first)

### Goal

A new branch that combines the ledger-gated runner (`governance/eval-ledger`) with behavioural candidate `c7a2ed0`, while:
- keeping both original branches untouched
- keeping `c7a2ed0`'s assembled prompt and evaluation criteria exactly

### Why it is safe

- `scripts/` and `src/` are byte-identical on `main` and `c7a2ed0`; the candidate only touches `prompts/`, `knowledge/`, `cases.yaml` and two tests.
- The governance branch touches no file under `prompts/` or `knowledge/`, and not `cases.yaml` or `tests/test_prompt.py`.
- A trial merge (no-commit, in a discarded worktree) had no conflicts and passed 565 of 565 tests. It produced:
  - assistant prefix `595347885649b5b2607a56ec77755532220c1ea7fafa33ba26f8447f8ce1e830`, 129,923 bytes
  - judge prefix `576185069b665434dece8005ab0d0392702da2de9788aabf74b5774a9462d945`
  - cases `6eb1aa8dd9554397478b8dc2462ee056c09a289b3e7b6df632506109951ca20f`

  All three are identical to `c7a2ed0`.

### Conflicts between commit binding and the integration commit

| # | Conflict | Resolution |
|---|---|---|
| 1 | An authorization binds `candidate_commit` and the runner requires `HEAD` to equal it. `c7a2ed0` itself cannot run under the ledger, because it predates the runner; the integration commit has a different id | **The integration commit becomes the evaluated candidate.** The authorization names the integration commit's full id. Behavioural identity with `c7a2ed0` is established by the three fingerprints above, which the authorization also binds and the runner checks. Reports must say "integration commit X, behaviourally identical to `c7a2ed0` (same fingerprints)" |
| 2 | `HEAD` must equal the authorized commit **for every operation** of an authorization. Committing Stage artifacts to the integration branch between operations (e.g. after `s1-live`, before `s1-judge`) moves `HEAD`, and the next operation is refused | Run all operations of one authorization from a **detached worktree at the integration commit**. Untracked artifacts are permitted (only tracked changes are refused). Commit the records afterwards, on the docs branch or the integration branch, once the authorization's operations are finished |
| 3 | Any later code fix on the integration branch produces a new commit, and an authorization cannot be edited (append-only; tampering is refused) | Publish a new authorization for the new commit. An unused one simply expires. Do not reuse an id |
| 4 | Records written by the run carry `provenance.commit` = the integration commit, while the Checkpoint 1 documents refer to `c7a2ed0` | Expected. Record the mapping (integration commit to `c7a2ed0`, same fingerprints) in the run's report |
| 5 | `ledger plan` and the runner read the prompt from the **current checkout** | Always run them from the integration worktree, never from `main` or the governance branch (whose prompt is `main`'s) |

### Proposed commands (for after review; not run)

Run from a clean clone; each is a normal, non-force operation.

```bash
git fetch origin
```

```bash
git switch -c integration/2026-11-30-candidate-governance origin/release/2026-11-30-candidate
```

```bash
git merge --no-ff origin/governance/eval-ledger -m "integrate: ledger-gated eval runner with behavioural candidate c7a2ed0"
```

### Validation procedure (offline; all must pass before any authorization is written)

```bash
python -m pytest -q
```
Expect 571 passed: 500 existing (including `test_prompt.py`'s pin of `59534788…e830` / 129,923), plus 71 governance tests.

```bash
python scripts/run_evals.py list
```
Expect 67 cases: 62 model_judged, 2 deterministic, 3 human_review.

```bash
git diff --stat c7a2ed0 HEAD -- prompts knowledge tests/evals/cases.yaml tests/test_prompt.py
```
Expect empty: behaviour and criteria identical to `c7a2ed0`.

```bash
git diff --stat origin/governance/eval-ledger HEAD -- src scripts
```
Expect empty: the runner is exactly the reviewed one.

```bash
sha256sum tests/evals/cases.yaml
```
Expect `6eb1aa8dd9554397478b8dc2462ee056c09a289b3e7b6df632506109951ca20f`.

```bash
python -c "import hashlib,sys; sys.path.insert(0,'src'); from ask_christopher.prompt import build_system_prompt as a; from ask_christopher.judge import build_judge_prompt as j; b=a().to_bytes(); print(hashlib.sha256(b).hexdigest(), len(b)); print(hashlib.sha256(j().to_bytes()).hexdigest())"
```
Expect `5953…e830 129923` and `5761…d945`.

```bash
python scripts/run_evals.py live --only vce-warmth,svc-brief-copy,cli-named-clients
```
Dry run only: prices the run and sends nothing.

Then push the integration branch (non-force), and only after that write an authorization naming `git rev-parse HEAD` of the integration branch.

**Review gate.** Before the commands above, have `governance/eval-ledger` reviewed independently:
- a human read of `ledger.py`, `governor.py` and the `run_evals.py` diff
- and/or a separate code-review pass

Findings go back to the governance branch, which changes its tip and therefore the integration input.

## 3. Pricing with the implemented reservation logic

The figures below come from driving the actual `Governor` against a scratch ledger. It used `c7a2ed0`'s real sizes (assistant prefix 129,923 bytes, judge prefix 90,972 bytes), real case prompts, and real judge requests built by `build_judge_request`, with simulated usage. Usage levels:
- **Expected:** run B's calibration. The prefix is about 40,012 tokens (assistant) or 28,335 (judge), written once per operation then read. Output averages 400 tokens per live call and 1,209 per judge call; judge briefs average 930 tokens.
- **Realistic worst:** every call misses the cache and returns `max_tokens`.

| | One focused sample | Two focused samples |
|---|---|---|
| Calls | 9 (live 3; judge 2 cases × 3 lenses) | 18 |
| **Expected actual spend** | **$0.78** | **$1.56** |
| Realistic-worst actual spend | $3.22 | $6.45 |
| Minimum cap that completes at expected spend | $2.75 | $3.53 |
| Minimum cap that completes at realistic-worst spend | $3.34 | $6.56 |
| **Recommended cap = maximum permitted spend** | **$3.00** | **$4.00** |
| Maximum permitted expenditure | $3.00, never exceeded | $4.00, never exceeded |

### Reservation and release sequence (two samples, cap $4.00, expected actuals; observed from the governor)

| Operation | Reservation | Reserved | Covers | Settled at | Released |
|---|---|---|---|---|---|
| s1-live | r0001 | $2.6102 | 3 calls (all three cases at the byte bound) | $0.3205 | $2.2897 |
| s1-judge | r0002 | $2.4211 | 6 calls | $0.4572 | $1.9639 |
| s2-live | r0003 | $2.6102 | 3 calls | $0.3205 | $2.2897 |
| s2-judge | r0004 | $2.4211 | 6 calls | $0.4572 | $1.9639 |

Committed after each operation: $0.32, then $0.78, then $1.10, then $1.56.

**Why the judge reservation is about $2.42.** Before any call reports the judge prefix's token count, one judge case (three lenses) is bounded by bytes:
- 90,972 prefix bytes, plus about 3–5k bytes of brief and the response, plus 1,024 framing, all at the $6.25/MTok cache-write rate
- plus 3 × 8,192 output tokens at $25/MTok

Under the cap, the governor reserves only that first case ($2.4211). After its first lens reports the real prefix size, the second case's bound falls to $1.2496, which fits inside what is left of r0002, so no further push is needed. With a cap of at least $5.17 for one sample ($0.32 already spent plus $4.85 for both cases at the byte bound), the first judge reservation would cover both cases instead.

### Conditions that could cause incomplete execution

1. **Spend running well above expected,** toward the realistic worst. For example:
   - long thinking near `max_tokens`
   - the cache expiring between calls (more than 5 minutes apart)
   - a much longer response being judged

   With a $4.00 cap, sample 2 stops at its first judge reservation if sample 1 cost about $3.2. The run is recorded `partial`, with the cases not run.
2. **A reservation push fails:** network, permission prompt declined, or another session's lock. Nothing is sent, and the operation ends `partial` or is released unspent.
3. **The authorization expires between operations or units.**
4. **An unknown request outcome,** such as a timeout or connection reset. That request's worst case stays reserved, and the lock is kept until `ledger reconcile`. Every later operation is blocked until then.
5. **Prior spend under the same authorization,** for example a re-run after a partial. It counts against the same cap.

## 4. Manual setup (owner; not performed)

### 4.1 Protect the `eval-ledger` branch (GitHub Free, public repository)

Rulesets and classic branch protection are both available for public repositories on GitHub Free. Do this after the branch exists (it is created by the first `ledger authorize`), or create the ruleset beforehand with the name pattern.

1. Repository → **Settings** → **Rules** → **Rulesets** → **New ruleset** → **New branch ruleset**.
2. Name: `eval-ledger protection`. Enforcement status: **Active**. Bypass list: leave **empty**.
3. Target branches: **Add target** → **Include by pattern** → `eval-ledger`.
4. Rules: tick **Restrict deletions** and **Block force pushes**.

   Do **not** tick "Require signed commits", "Require a pull request before merging", "Require linear history" or "Require status checks". Ledger commits are unsigned commits pushed directly, and those rules would block every reservation.
5. **Create.**
6. Verify, read-only:

```bash
gh api repos/AskChristopher/ask-christopher/rules/branches/eval-ledger
```

Expect the `deletion` and `non_fast_forward` rule types.

The classic alternative: **Settings → Branches → Add classic branch protection rule**, with pattern `eval-ledger`. Leave "Allow force pushes" and "Allow deletions" unticked (blocked by default) and every "Require …" option unticked.

### 4.2 Claude Code session permission for ledger pushes

If pushes in evaluation sessions prompt for approval, each claim, reservation, checkpoint and settlement will prompt. Either approve them as they come (a declined prompt stops the run before sending), or add a permission rule allowing `git push origin <sha>:refs/heads/eval-ledger` for evaluation sessions only. Never allow force pushes.

### 4.3 Dedicated Anthropic evaluation workspace and spend limit

1. In the Claude Console: **Settings → Workspaces → Create workspace**, named e.g. `ask-christopher-evals`.
2. In that workspace, **create an API key**. Store it as the `ASK_EVAL_API_KEY` secret wherever evaluations run, and do not reuse it for the web app or the REPL. The existing `ASK_EVAL_API_KEY` should be replaced by this workspace-scoped key, after checking which workspace it currently belongs to.
3. Set a **workspace spend limit**: Console → **Spend limits** (or the workspace's settings) → **Workspace limits** → the evaluation workspace → a monthly amount.
   - A workspace limit must be lower than the organisation's limit. If it is unset, the workspace inherits the organisation's limit.
   - **A spend limit cannot be set on the Default Workspace,** which is why a dedicated workspace is needed.
4. **How it is enforced:** once the workspace reaches its limit, the API rejects further requests with HTTP 400, `invalid_request_error`, naming the workspace limit and when access resumes. It applies to every request made with that workspace's keys, including paths the ledger cannot see.
5. **What it does not do:**
   - It is monthly, not per approval or per candidate. The ledger still enforces per-authorization caps.
   - It caps spend after usage is metered, so it is a backstop, not a reservation system.
   - Setting it through an API is documented as Enterprise-only or early-access, so it is a Console setting here.
6. **Verify availability** for this account: open the Spend limits page and confirm the evaluation workspace can be selected under Workspace limits. If the option is absent, the organisation's plan does not offer it. In that case only the organisation-level limit and the ledger remain.
7. Use the workspace's **Usage** and **Cost** views, filtered to the evaluation workspace, as the authoritative figures for `ledger reconcile` and `ledger bill`.

Sources:
- [Workspaces, Claude Platform Docs](https://platform.claude.com/docs/en/manage-claude/workspaces)
- [Create and manage Workspaces, Anthropic support](https://support.anthropic.com/en/articles/9796807-creating-and-managing-workspaces)
- [Rate limits, Claude Platform Docs](https://platform.claude.com/docs/en/api/rate-limits)
- [Spend Limits API](https://platform.claude.com/docs/en/manage-claude/spend-limits-api)
- [About rulesets, GitHub Docs](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-rulesets/about-rulesets)
- [Available rules for rulesets, GitHub Docs](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-rulesets/available-rules-for-rulesets)
- [About protected branches, GitHub Docs](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-protected-branches/about-protected-branches)
