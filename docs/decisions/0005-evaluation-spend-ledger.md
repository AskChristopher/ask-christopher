# 0005. Gate paid evaluation runs through a shared ledger on a git branch

**Status:** Accepted
**Date:** 2026-11-30

---

## Context

On 2026-11-30, two Claude Code cloud sessions each ran Stage 1 of the behavioural evaluation for candidate `ec06b55` under one owner approval capped at $8.00:

- run A: 17:00–17:24 UTC, $4.8526
- run B: 18:09–18:31 UTC, $4.6409

That is **$9.49 in total**, $1.49 over the approval. Each session stayed within $8.00 on its own; nothing told either that the cap was shared. Run A's records existed only in its container, because a permission prompt blocked their commit. So run B found nothing on `main` and ran. See [Checkpoint 1 human review](../checkpoint-1-human-review-2026-11-30.md), §3–4.

The runner's only gate was `--confirm`, a yes or no per invocation. It had none of these:
- cumulative accounting
- a cap enforced during a run
- awareness of other sessions
- persistence of usage before the end of a run

It could also silently overwrite an earlier paid record. See [the governance proposal](../evaluation-execution-governance-2026-11-30.md), §2.

The constraints:
- Sessions run in separate cloud containers that share **no filesystem**. They do share the GitHub repository.
- No paid infrastructure and no new dependency without approval.
- Python ≥ 3.11 with `anthropic` and `pyyaml` only (ADR-0001, ADR-0003).
- Pushes from a session may require an interactive permission approval.

## Decision

> We will require every paid `live`, `converse` or `judge` invocation to name an owner-approved **authorization** and one of its **operations** on a dedicated `eval-ledger` branch of the existing repository. The run claims a lock and reserves a conservative maximum through a **non-force git push before each batch of requests**. It journals and checkpoints usage as it goes, and settles each reservation against recorded usage, releasing only the unused part. A request whose billing outcome is unknown keeps its full reservation, and the lock, until a person reconciles it.

The parts:

- **Compare-and-swap via non-force push.** A commit whose parent is the tip the writer read is accepted only if the tip has not moved. Concurrent claimants build on the same tip; the server accepts one, the others re-read, see the lock, and refuse. There is no lease expiry and never an automatic takeover. `ledger_git.py`.
- **One global lock.** At most one paid operation runs at a time across the repository, whatever its authorization.
- **Authorization binds everything that affects cost or meaning:**
  - candidate commit
  - assistant prompt, judge prompt and cases fingerprints
  - model
  - per-operation mode, cases, effort, `max_tokens` and sample number
  - cap, expiry, and a unique execution id

  Operations are tracked individually. A completed or partial operation cannot run again, and an operation not listed (an extra sample, say) is refused. `ledger.py`.
- **Conservative bounds that need no tokenizer.**
  - A token is never smaller than a byte, so a request's UTF-8 byte count, plus 1,024 tokens of framing margin, bounds its input.
  - Every input token is priced at the cache-write rate, and output at the full `max_tokens`.
  - After the first call, the provider-reported prefix size replaces the prefix's byte count (the prefix is byte-identical, so its token count is fixed).
  - Bounds above 200,000 input tokens, and unpriced models, are refused.
- **Integer nanodollars.** Every price is a whole number of nanodollars per token; no float decides whether a request is sent.
- **Units, not calls, are the reservation grain:** a live case, a whole conversation, or all three judge lenses of one case. A budget stop therefore never leaves a conversation or a panel half-run. When the remaining cap cannot cover every remaining unit, the reservation covers as many as fit. When it cannot cover the next one, the run stops and records the uncovered cases.
- **Estimated vs billed.** The ledger stores estimates from token usage. A provider billing figure, entered by a person, *replaces* the estimates of the settled reservations it covers, and the same reservation cannot be covered twice.
- **`--confirm` stays necessary but is not sufficient.** Dry runs, `list`, `replay`, the review commands and `ledger status`/`plan` need no authorization and touch no key.

## Alternatives considered

**A local lock file.** Simple and fast, and sufficient on one machine. It is exactly the control that would not have prevented run B: the two containers could not see each other's disks.

**State on `main`.** Pushing to `main` is also a compare-and-swap, and `main` is where reviewers look. But it would mix machine state into the human-reviewed documentation line and generate commits on every checkpoint. Sessions are also not normally permitted to push to `main`, so every reservation would stall on a permission decision about the wrong branch.

**GitHub Issues or comments as a ledger.** Visible, and needs no git plumbing. But there is no compare-and-swap: two sessions can both post "claiming" and both believe they won.

**The GitHub refs API (create-ref fails if the ref exists).** It provides an atomic create, but not the update-with-expected-value that reservations and settlements need. It would also add a second transport beside git, which sessions already use.

**An external lock or budget service (Redis, DynamoDB, a small web app).** These offer real atomic counters and server-side enforcement. They need paid infrastructure, credentials and approval, out of scope for a project whose paid runs are a few dollars a week.

**Per-call remote reservations.** Tightest accounting. But each request would wait on a git push, and a judge panel's three lenses could be split by a budget stop. Unit-grain reservations keep the conservative guarantee, because the reservation is on the remote before the unit's first request, without either cost.

**Anthropic Console workspace spend limits alone.** Provider-enforced, and the only control here that a direct API call cannot bypass. But they know nothing about candidates, operations, samples or duplicate runs, and limits are typically monthly, not per approval. They are recommended **in addition** (see Consequences), not instead.

## Consequences

**Easier:**
- One `ledger status` shows every authorization, operation, open reservation and estimated spend, across sessions.
- A duplicate run is refused before a client is constructed.
- A crashed run leaves its reservation and lock visible instead of vanishing with its container.
- Partial runs are labelled partial, with the uncovered cases listed, in both the ledger and the record's `provenance.governance` block.

**Harder:**
- Every paid run needs an authorization published first.
- Every reservation, checkpoint and settlement is a git push. In environments where pushes need approval, that is a prompt per push unless a permission rule allows pushes to `eval-ledger`.
- A crash or an unknown outcome blocks all paid runs until a person reconciles it. That is deliberate.

**Accepted knowingly:**

- **Application-level only.** Anything that calls the API without going through `run_evals.py` spends unseen, on the same key:
  - the REPL
  - `scripts/first_conversation.py` and `scripts/cache_experiment.py`
  - `ask_christopher.web`
  - a hand-written script

  The provider-side backstop is a dedicated evaluation key in a Console workspace with a spend limit, if the account offers one.
- **Authorization authenticity is procedural.** Sessions act with the owner's GitHub credentials, so the ledger cannot cryptographically tell an owner-written authorization from a session-written one. `approved_by` and `approval_reference` record the claim; CLAUDE.md forbids creating one without the owner's explicit instruction. Stronger options are in the implementation report.
- **The repository is public.** The ledger, including spend figures and request ids, is world-readable. It never contains keys, environment values or conversation content.
- **Reservations are deliberately pessimistic.** The byte bound overstates prompt tokens about threefold until the first call reports the true prefix size. A judge case's first reservation is about $2.43 at `c7a2ed0`'s sizes, so caps need headroom above expected spend. A run can stop early and record partial coverage at a cap that the true cost would have fitted.
- **Settlement after a failed push** leaves the full reservation and the lock on the remote. That is safe, but needs a manual `ledger reconcile`.

## Revisit when

- Paid evaluation moves to CI or any non-interactive runner (pushes would then need a credential policy, not a prompt).
- A second model or a price change is introduced, since the price table is hard-coded and fails closed.
- Long-context pricing, the 1-hour cache tier, or batch pricing comes into use: the worst-case rate assumes 5-minute cache writes.
- Reconciliations become routine, more than one in ten runs. That would mean the unknown-outcome path fires too often and the transport or SDK error handling needs work.
- The repository becomes private and the owner wants spend history removed from the public record.
