"""Per-run controller that keeps a paid evaluation inside its authorization.

The runner calls the governor at four points, and nothing else in the runner
knows about money:

``claim``       before the API client sends anything: take the ledger lock and
                mark the authorized operation running. Refused if the lock is
                held, the authorization is missing, expired, consumed, or does
                not match what is about to run.
``begin_unit``  before each case (a live case, a whole conversation, or all
                three judge lenses of one case): make sure a reservation pushed
                to the shared ledger covers the unit's conservative maximum. If
                the open reservation is too small, settle it and push a new one
                sized to as many remaining units as the budget allows. If not
                even this unit fits, stop.
``before_call`` / ``after_call`` / ``on_unknown_outcome``
                around each request. Before it: refuse if any halt is in force,
                if the authorization has expired, or if the request's worst case
                does not fit what remains of the reservation after recorded
                consumption and held unknown spend. After it: journal its usage
                locally (fsync) and checkpoint it to the ledger every few calls.
                A request that raised with no usage attached is an unknown
                outcome: its full worst case stays reserved and nothing further
                is sent - not even the rest of the current judge panel or
                conversation. Accounting integrity outranks evaluation coverage.
``finish``      settle what was spent, release the rest, record the outcome,
                release the lock - unless an outcome is unknown, in which case
                the lock and the reservation stay until a person reconciles.

A reservation is always on the remote ledger *before* the request it covers is
sent. If it cannot be pushed, nothing is sent.
"""

from __future__ import annotations

import os
import secrets
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Mapping, Sequence

from ask_christopher.ledger import (
    LOCK_PATH,
    Authorization,
    AuthorizationError,
    CallBound,
    LedgerError,
    available_nanos,
    call_cost_nanos,
    checkpoint_reservation,
    dump_yaml,
    execution_path,
    finish_operation,
    format_usd,
    hold_reservation,
    new_execution,
    plan_batch,
    release_unstarted_operation,
    reserve,
    settle_reservation,
    start_operation,
    usage_line,
    usage_path,
)
from ask_christopher.ledger_git import GitLedgerStore, LedgerView

__all__ = ["GovernanceStop", "Binding", "Governor", "utc_now"]


class GovernanceStop(BaseException):
    """Stop before the next paid request.

    A BaseException on purpose. ``evals.run_case`` and ``judge.judge_case`` catch
    ``Exception`` per case so one bad case cannot halt a suite; a budget or
    authorization stop must halt it, not become one more error case.
    """


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


@dataclass(frozen=True)
class Binding:
    """What is about to run, compared field by field with the authorization."""

    candidate_commit: str
    prompt_sha256: str
    judge_prompt_sha256: str
    cases_sha256: str
    model: str
    mode: str
    effort: str
    max_tokens: int
    cases: tuple[str, ...]
    responses: tuple[str, str] | None = None  # (path, sha256) for a judge operation


@dataclass
class _Unit:
    unit_id: str
    bounds: list[CallBound]


@dataclass
class Governor:
    store: GitLedgerStore
    auth_id: str
    op_id: str
    journal_path: Path
    clock: Callable[[], datetime] = utc_now
    checkpoint_every: int = 5
    holder: str = field(default_factory=lambda: "h-" + secrets.token_hex(8))

    def __post_init__(self) -> None:
        self.auth: Authorization | None = None
        self.claimed = False
        self.units: list[_Unit] = []
        self.observed_prefix: int | None = None
        self.res_id: str | None = None
        self.res_reserved = 0
        self.res_consumed = 0
        self.res_calls = 0
        self.total_consumed = 0
        self.total_calls = 0
        self.held = 0
        self.reservations_made: list[str] = []
        self.pending_lines: list[str] = []
        self.inflight: tuple[str, int] | None = None
        self.halted: str | None = None
        self.outcome: str | None = None
        self.settlement = "not_started"
        self.current_unit: str | None = None
        self.halt_code: str | None = None
        self.unit_calls: dict[str, int] = {}
        self.inflight_bound: tuple[int, int] | None = None

    # -- helpers ---------------------------------------------------------

    @property
    def model(self) -> str:
        assert self.auth is not None
        return self.auth.model

    def _halt(self, reason: str, code: str) -> None:
        """``reason`` is for the operator's console and the local record; only the
        fixed ``code`` is written to the public ledger, so no exception text, git
        output or remote URL can reach it."""
        if self.halted is None:
            self.halted = reason
            self.halt_code = code

    def _require_lock(self, view: LedgerView) -> None:
        lock = view.lock()
        if not lock or lock.get("holder") != self.holder:
            raise AuthorizationError("this run no longer holds the ledger lock; refusing to continue")

    def _usage_change(self, view: LedgerView) -> dict[str, bytes]:
        if not self.pending_lines:
            return {}
        path = usage_path(self.auth_id, self.op_id)
        existing = view.read(path) or b""
        added = "".join(line + "\n" for line in self.pending_lines).encode("utf-8")
        return {path: existing + added}

    def _journal(self, entry: Mapping[str, Any]) -> str:
        line = usage_line(entry)
        self.journal_path.parent.mkdir(parents=True, exist_ok=True)
        with open(self.journal_path, "a", encoding="utf-8") as fh:
            fh.write(line + "\n")
            fh.flush()
            os.fsync(fh.fileno())
        return line

    # -- claim -----------------------------------------------------------

    def claim(self, binding: Binding) -> None:
        captured: dict[str, Authorization] = {}

        def build(view: LedgerView) -> dict[str, bytes | None]:
            auth = view.authorization(self.auth_id)
            now = self.clock()
            if auth.expired(now):
                raise AuthorizationError(f"authorization {self.auth_id} has expired")
            op = auth.operation(self.op_id)
            _compare(auth, op, binding)
            lock = view.lock()
            if lock:
                raise AuthorizationError(
                    f"the ledger is locked by {lock.get('execution')}/{lock.get('operation')} "
                    f"since {lock.get('claimed_at')}. No takeover: wait, or reconcile it."
                )
            state = view.execution(self.auth_id) or new_execution(auth)
            if op.responses_from is not None:
                _check_responses(state, op.responses_from, binding)
            start_operation(auth, state, self.op_id, self.holder, now)
            captured["auth"] = auth
            lock_doc = {
                "execution": self.auth_id,
                "operation": self.op_id,
                "holder": self.holder,
                "claimed_at": now.replace(microsecond=0).isoformat(),
            }
            return {
                execution_path(self.auth_id): dump_yaml(state),
                LOCK_PATH: dump_yaml(lock_doc),
            }

        self.store.transact(build, f"claim {self.auth_id}/{self.op_id}")
        self.auth = captured["auth"]
        self.claimed = True
        self.settlement = "open"

    # -- planning and reservations --------------------------------------

    def set_units(self, units: Sequence[tuple[str, Sequence[CallBound]]]) -> None:
        self.units = [_Unit(uid, list(bounds)) for uid, bounds in units]

    def _unit_cost(self, index: int) -> int:
        return sum(b.worst_nanos(self.model, self.observed_prefix) for b in self.units[index].bounds)

    def planned_worst_nanos(self) -> int:
        return sum(self._unit_cost(i) for i in range(len(self.units)))

    def _index(self, unit_id: str) -> int:
        for i, unit in enumerate(self.units):
            if unit.unit_id == unit_id:
                return i
        raise GovernanceStop(f"{unit_id} is not in the authorized plan")

    def begin_unit(self, unit_id: str) -> None:
        if self.halted:
            raise GovernanceStop(self.halted)
        assert self.auth is not None
        if self.auth.expired(self.clock()):
            self._halt(f"authorization {self.auth_id} expired during the run", "authorization_expired")
            raise GovernanceStop(self.halted)
        index = self._index(unit_id)
        need = self._unit_cost(index)
        if self.res_id is not None and self._res_remaining() >= need:
            self.current_unit = unit_id
            return
        self._rotate(index)
        self.current_unit = unit_id

    def _rotate(self, index: int) -> None:
        costs = [self._unit_cost(j) for j in range(index, len(self.units))]
        result: dict[str, Any] = {}

        def build(view: LedgerView) -> dict[str, bytes | None]:
            self._require_lock(view)
            auth = view.authorization(self.auth_id)
            state = view.execution(self.auth_id)
            if state is None:
                raise LedgerError("execution state missing from the ledger")
            now = self.clock()
            changes: dict[str, bytes | None] = dict(self._usage_change(view))
            if self.res_id is not None:
                settle_reservation(
                    state, self.res_id, self.holder, self.res_consumed, self.res_calls, now
                )
            available = available_nanos(auth, state)
            count = plan_batch(costs, available)
            result.update({"count": count, "available": available, "need": costs[0]})
            if count:
                result["res_id"] = reserve(
                    auth, state, self.op_id, self.holder, sum(costs[:count]), now
                )
                result["amount"] = sum(costs[:count])
            changes[execution_path(self.auth_id)] = dump_yaml(state)
            return changes

        try:
            self.store.transact(build, f"reserve {self.auth_id}/{self.op_id}")
        except LedgerError as exc:
            self._halt(f"could not persist a reservation; nothing sent: {exc}", "reservation_not_persisted")
            raise GovernanceStop(self.halted) from None

        self.pending_lines = []
        self.res_id = None
        if not result["count"]:
            self._halt(
                f"budget: the next unit needs up to {format_usd(result['need'])}, "
                f"available {format_usd(result['available'])}",
                "budget_exhausted",
            )
            raise GovernanceStop(self.halted)
        self.res_id = result["res_id"]
        self.reservations_made.append(self.res_id)
        self.res_reserved = result["amount"]
        self.res_consumed = 0
        self.res_calls = 0

    # -- per call --------------------------------------------------------

    def _res_remaining(self) -> int:
        """What the open reservation can still cover: recorded spend and held
        unknown spend both come off it."""
        return self.res_reserved - self.res_consumed - self.held

    def _stop(self) -> GovernanceStop:
        unit = self.current_unit
        sent = self.unit_calls.get(unit or "", 0)
        if unit and sent:
            return GovernanceStop(f"{self.halted} ({unit} interrupted after {sent} request(s))")
        return GovernanceStop(self.halted)

    def before_call(self, bound: CallBound) -> None:
        """The last gate before a request is sent. Every check runs every time.

        A halt takes effect immediately, mid-unit included: a judge panel or a
        conversation may be left incomplete, and is reported as interrupted
        rather than scored. That is the accepted cost of never sending a
        request the ledger cannot account for.
        """
        if self.halted:
            raise self._stop()
        assert self.auth is not None
        if self.auth.expired(self.clock()):
            self._halt(f"authorization {self.auth_id} expired during the run", "authorization_expired")
            raise self._stop()
        cost = bound.worst_nanos(self.model, self.observed_prefix)
        if self.res_id is None or self._res_remaining() < cost:
            self._halt("a request did not fit its reservation", "reservation_exceeded")
            raise self._stop()
        unit = self.current_unit or "?"
        self.inflight = (unit, cost)
        self.inflight_bound = (bound.input_tokens(self.observed_prefix), bound.max_tokens)
        self.unit_calls[unit] = self.unit_calls.get(unit, 0) + 1

    def interrupted_units(self, completed: Sequence[str]) -> dict[str, int]:
        """Units that sent at least one request but did not complete."""
        done = set(completed)
        return {u: n for u, n in self.unit_calls.items() if u not in done}

    def after_call(self, usage: Mapping[str, Any], outcome: str = "ok", **meta: Any) -> None:
        cost = call_cost_nanos(self.model, usage)
        worst = self.inflight[1] if self.inflight else None
        entry = {
            "seq": self.total_calls + 1,
            "execution": self.auth_id,
            "operation": self.op_id,
            "reservation": self.res_id,
            "unit": self.current_unit,
            "outcome": outcome,
            "request_id": usage.get("request_id"),
            "input_tokens": usage.get("input_tokens"),
            "cache_creation_input_tokens": usage.get("cache_creation_input_tokens"),
            "cache_read_input_tokens": usage.get("cache_read_input_tokens"),
            "output_tokens": usage.get("output_tokens"),
            "stop_reason": usage.get("stop_reason"),
            "estimated_cost_nanos": cost,
            "worst_case_nanos": worst,
            "at": self.clock().replace(microsecond=0).isoformat(),
            **meta,
        }
        self._journal(entry)
        self.res_consumed += cost
        self.total_consumed += cost
        self.res_calls += 1
        self.total_calls += 1
        self.pending_lines.append(usage_line(_public(entry)))
        cached = int(usage.get("cache_creation_input_tokens") or 0) + int(
            usage.get("cache_read_input_tokens") or 0
        )
        if cached:
            self.observed_prefix = max(self.observed_prefix or 0, cached)
        bound = self.inflight_bound
        self.inflight = None
        self.inflight_bound = None
        prompt_tokens = sum(
            int(usage.get(k) or 0)
            for k in ("input_tokens", "cache_creation_input_tokens", "cache_read_input_tokens")
        )
        output_tokens = int(usage.get("output_tokens") or 0)
        if worst is not None and cost > worst:
            self._halt(f"a call cost {format_usd(cost)}, above its bound {format_usd(worst)}", "estimate_exceeded")
        elif bound is not None and (prompt_tokens > bound[0] or output_tokens > bound[1]):
            # The total still fitted, but a component broke its bound: the
            # cost model is wrong for this request, so no later bound can be trusted.
            self._halt(
                f"a call reported {prompt_tokens} prompt / {output_tokens} output tokens, "
                f"above its bound of {bound[0]} / {bound[1]}",
                "estimate_exceeded",
            )
        if self.total_calls % self.checkpoint_every == 0:
            self._checkpoint()

    def on_unknown_outcome(self, error: BaseException, **meta: Any) -> None:
        """A request raised without usage. It may have been billed: hold its worst case."""
        worst = self.inflight[1] if self.inflight else 0
        self.held += worst
        entry = {
            "seq": self.total_calls + 1,
            "execution": self.auth_id,
            "operation": self.op_id,
            "reservation": self.res_id,
            "unit": self.current_unit,
            "outcome": "unknown",
            "error": f"{type(error).__name__}",
            "estimated_cost_nanos": None,
            "held_nanos": worst,
            "at": self.clock().replace(microsecond=0).isoformat(),
            **meta,
        }
        self._journal(entry)
        self.pending_lines.append(usage_line(_public(entry)))
        self.inflight = None
        self._halt("a request's billing outcome is unknown; manual reconciliation required", "unknown_billing_outcome")

    def _checkpoint(self) -> None:
        def build(view: LedgerView) -> dict[str, bytes | None]:
            self._require_lock(view)
            state = view.execution(self.auth_id)
            if state is None or self.res_id is None:
                raise LedgerError("nothing to checkpoint")
            checkpoint_reservation(state, self.res_id, self.holder, self.res_consumed, self.res_calls)
            changes: dict[str, bytes | None] = dict(self._usage_change(view))
            changes[execution_path(self.auth_id)] = dump_yaml(state)
            return changes

        try:
            self.store.transact(build, f"checkpoint {self.auth_id}/{self.op_id}")
            self.pending_lines = []
        except LedgerError as exc:
            self._halt(f"checkpoint could not be persisted: {exc}", "checkpoint_failed")

    # -- finish ----------------------------------------------------------

    def finish(
        self,
        cases_completed: Sequence[str],
        cases_not_run: Sequence[str],
        artifacts: Sequence[Mapping[str, str]],
    ) -> str:
        if not self.claimed:
            return "not_claimed"
        if self.outcome is not None:
            return self.outcome
        if self.inflight is not None:
            # Interrupted while a request was out. It may have been billed.
            self.on_unknown_outcome(RuntimeError("interrupted with a request in flight"))
        if not self.reservations_made and self.total_calls == 0 and self.held == 0:
            def release(view: LedgerView) -> dict[str, bytes | None]:
                self._require_lock(view)
                state = view.execution(self.auth_id)
                assert state is not None
                release_unstarted_operation(
                    state, self.op_id, self.holder, self.halt_code or "nothing_sent", self.clock()
                )
                return {execution_path(self.auth_id): dump_yaml(state), LOCK_PATH: None}

            try:
                self.store.transact(release, f"release {self.auth_id}/{self.op_id}")
                self.outcome, self.settlement = "released_unspent", "recorded"
            except LedgerError as exc:
                self.outcome, self.settlement = "needs_reconciliation", f"pending: {exc}"
            return self.outcome

        if self.held:
            outcome = "needs_reconciliation"
        elif cases_not_run:
            outcome = "partial"
        else:
            outcome = "completed"

        def build(view: LedgerView) -> dict[str, bytes | None]:
            self._require_lock(view)
            state = view.execution(self.auth_id)
            if state is None:
                raise LedgerError("execution state missing from the ledger")
            now = self.clock()
            changes: dict[str, bytes | None] = dict(self._usage_change(view))
            if self.res_id is not None:
                if self.held:
                    hold_reservation(
                        state, self.res_id, self.holder, self.res_consumed, self.held,
                        self.res_calls, self.halt_code or "unknown_billing_outcome", now,
                    )
                else:
                    settle_reservation(
                        state, self.res_id, self.holder, self.res_consumed, self.res_calls, now
                    )
            finish_operation(
                state, self.op_id, self.holder, outcome, cases_completed, cases_not_run,
                artifacts, now, interrupted=self.interrupted_units(cases_completed),
            )
            changes[execution_path(self.auth_id)] = dump_yaml(state)
            if outcome != "needs_reconciliation":
                changes[LOCK_PATH] = None
            return changes

        try:
            self.store.transact(build, f"finish {self.auth_id}/{self.op_id}: {outcome}")
            self.pending_lines = []
            self.res_id = None
            self.settlement = "recorded"
            self.outcome = outcome
        except LedgerError as exc:
            # The remote still shows the open reservation at its full amount and
            # the lock still held: conservative, and visible to every session.
            self.settlement = f"pending: {exc}"
            self.outcome = "needs_reconciliation"
        return self.outcome

    def summary(self) -> dict[str, Any]:
        """Embedded in the run record, so a partial run cannot pass for a complete one."""
        return {
            "ledger_branch": self.store.branch,
            "execution": self.auth_id,
            "operation": self.op_id,
            "outcome": self.outcome or ("halted" if self.halted else "running"),
            "halted_reason": self.halted,
            "calls_recorded": self.total_calls,
            "estimated_spend_usd": format_usd(self.total_consumed),
            "held_unknown_outcome_usd": format_usd(self.held),
            "billed_usd": None,
            "cost_basis": "estimate: provider-reported tokens x list prices in ledger.py; "
            "not billing data",
            "reservations": list(self.reservations_made),
            "settlement": self.settlement,
        }


#: What a usage line may carry onto the public ledger. Allow-listed rather than
#: deny-listed, so a field added to the local journal later stays local by default.
#: Request ids are deliberately absent: they serve reconciliation with the
#: provider, which the operator does from the local journal, and the ledger does
#: not need them to account for money.
_PUBLIC_USAGE_FIELDS = (
    "seq",
    "operation",
    "reservation",
    "unit",
    "outcome",
    "error",
    "input_tokens",
    "cache_creation_input_tokens",
    "cache_read_input_tokens",
    "output_tokens",
    "stop_reason",
    "estimated_cost_nanos",
    "worst_case_nanos",
    "held_nanos",
    "at",
)


def _public(entry: Mapping[str, Any]) -> dict[str, Any]:
    return {k: entry[k] for k in _PUBLIC_USAGE_FIELDS if k in entry}


def _compare(auth: Authorization, op: Any, binding: Binding) -> None:
    checks = [
        ("candidate_commit", auth.candidate_commit, binding.candidate_commit),
        ("prompt_sha256", auth.prompt_sha256, binding.prompt_sha256),
        ("judge_prompt_sha256", auth.judge_prompt_sha256, binding.judge_prompt_sha256),
        ("cases_sha256", auth.cases_sha256, binding.cases_sha256),
        ("model", auth.model, binding.model),
        ("mode", op.mode, binding.mode),
        ("effort", op.effort, binding.effort),
        ("max_tokens", op.max_tokens, binding.max_tokens),
    ]
    for name, want, got in checks:
        if want != got:
            raise AuthorizationError(f"{name} does not match the authorization: {got!r} != {want!r}")
    if set(op.cases) != set(binding.cases) or len(op.cases) != len(binding.cases):
        raise AuthorizationError(
            f"cases differ from the authorization: running {sorted(binding.cases)}, "
            f"authorized {sorted(op.cases)}"
        )


def _check_responses(state: Mapping[str, Any], source_op: str, binding: Binding) -> None:
    if binding.responses is None:
        raise AuthorizationError("a judge operation must name the responses file it judges")
    path, sha = binding.responses
    artifacts = state["operations"].get(source_op, {}).get("artifacts", [])
    if not any(a.get("path") == path and a.get("sha256") == sha for a in artifacts):
        raise AuthorizationError(
            f"{path} (sha256 {sha[:12]}...) is not an artifact recorded by {source_op}"
        )
