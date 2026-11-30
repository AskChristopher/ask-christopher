# Evaluation ledger — review corrections

Status: **corrections implemented and validated offline.** No paid call, no authorization, no merge into `main`, no deployment. They follow an independent source review of `governance/eval-ledger` at `ed09a3f`, which accepted the architecture subject to these corrections.

## 1. Immediate halt enforcement

### The defect

`Governor.before_call()` checked only that a request fit its reservation. A halt was enforced at the next **unit** (`begin_unit`), not the next **request**, by design: the intent was to avoid half-run judge panels and conversations. As a result, more requests could be sent inside the same unit after:

- an unknown billing outcome
- a failed checkpoint push
- an expiry
- a reported cost above its bound

Requests sent after an unknown outcome are exactly the ones the ledger cannot account for. The reviewer's rule is adopted: **accounting integrity takes precedence over evaluation completeness.**

### The correction (`src/ask_christopher/governor.py`)

`before_call()` is the last gate before every request. All checks run every time, in this order:

1. **Any halt in force refuses the request.** That covers an unknown outcome, a checkpoint failure, an exceeded bound, expiry, a reservation not persisted, or budget.
2. **Expiry** is checked against the clock. An authorization that lapses between conversation turns stops the next turn.
3. **Remaining reservation** is `reserved - recorded consumption - held unknown spend`. `begin_unit()` uses the same figure.
4. **The request's worst case must fit that remainder.**

`after_call()` now halts if the reported cost exceeds the request's bound, **or** if any component does: prompt tokens above the input bound, or output tokens above `max_tokens`. Either means the cost model is wrong for this request, so no later bound can be trusted.

After an unknown outcome, nothing more is sent: not the next lens, the next turn, or the next case. The reservation is held at full value and the lock is kept until `ledger reconcile`. Nothing is re-sent automatically, and nothing ever was: SDK retries stay at 0.

### Reporting incomplete coverage

The governor counts the requests sent per unit:
- A unit that sent at least one request but did not complete is listed in `operations.<op>.units_interrupted` on the ledger, as `{unit: requests_sent}`.
- It is also listed in the record's `provenance.governance.units_interrupted`.
- It always appears in `cases_not_run`.
- The stop message names it: `... (gov-one interrupted after 1 request(s))`.

Its requests are in the journal and the ledger's usage lines. Their responses are not scored, because a partial panel or conversation is not a verdict.

**When nothing was scored, no record file is written** (the existing rule). The console now says *"No case was scored … any request already sent is in the usage journal"* instead of the former, inaccurate *"Nothing was sent"*. The ledger entry is the coverage record in that case.

### Held spend is counted once (`src/ask_christopher/ledger.py`)

An open or held reservation now counts as `max(reserved, consumed + held)`: held unknown spend sits inside the reservation and is not added to it again. It is counted beyond the reservation only if recorded plus held spend has overrun it.

## 2. Regression tests added (all offline, mocked API only)

| Requirement | Test |
|---|---|
| Unknown outcome on the first of three judge lenses | `test_unknown_outcome_on_the_first_lens_refuses_the_second` (governor); `test_unknown_outcome_on_the_first_judge_lens_sends_nothing_more` (end to end: 1 judge request sent, then nothing) |
| Refusal to send the second lens | the same two tests |
| Expiry between conversation turns | `test_expiry_between_conversation_turns_stops_the_next_turn` |
| Checkpoint failure inside a multi-request unit | `test_checkpoint_failure_mid_unit_stops_before_the_next_request` |
| Reported cost above the call bound | `test_a_cost_above_its_bound_stops_before_the_next_request`; `test_a_runaway_cost_mid_panel_stops_the_next_lens_and_reports_coverage` (end to end) |
| Component above its bound (total within) | `test_a_conversation_halted_mid_way_is_reported_as_interrupted` (end to end: 9,000 output tokens against `max_tokens` 2,048, turn 2 refused) |
| Held spend preserved without double counting | `test_held_unknown_spend_is_preserved_and_counted_once`; `test_held_spend_beyond_the_reservation_is_still_counted` |
| Accurate reporting of incomplete coverage | `units_interrupted` and `cases_not_run` asserted in every test above |

**Suite: 580 passed** (571 + 9), no network, no credentials. Every earlier governance invariant test still passes unchanged:
- compare-and-swap claims and no takeover
- duplicate and unauthorized operations refused
- remote reservation before sending
- crash, unknown-outcome and failed-push recovery
- the budget boundary
- no overwrite
- no secrets on the ledger

One earlier draft of a new test asserted conditionally. It was replaced with a direct assertion on the remaining-reservation arithmetic rather than kept.

## 3. Publication policy for provider request ids

**Proposed policy for future public evaluation records:**

1. **Public records omit raw provider request ids.** Records under `docs/evals/` and the `eval-ledger` branch carry everything needed to audit cost, but no request id:
   - token counts per call
   - estimated cost
   - stop reason
   - case, turn and lens
2. **Request ids are kept in the local usage journal** (`*.usage.jsonl`, git-ignored), the restricted operational record. Use them for matching a Console charge or a support request. Archive the journal privately if it must outlive the container.
3. **Historical artifacts are not changed.** Both Stage 1 runs of `ec06b55` already on `main` and on the session branch contain request ids in `usage.per_case`. They are immutable evidence, and git history is not rewritten.
4. **Implementation is deferred.** `build_record` and the judge record still write `request_id` per call today. Removing it is a record-format change that downstream tools read, and it belongs in a separate, small change with its own tests, not in this checkpoint. Until then, an operator who wants a run's public record free of request ids can hold the record back.

Rationale: a request id grants no access and is low-risk to publish, but it adds nothing to a public audit. Reconciliation happens against the Console's per-workspace usage for a time window, which needs no id in public.

## 4. Effect on pricing

None on expected spend; the reservation sizes are unchanged. The correction can only stop a run **earlier** than before, never later, and only in the failure cases above, so it never raises the maximum spend. The figures in [the integration and setup document](evaluation-ledger-integration-and-setup-2026-11-30.md), §3, stand.
