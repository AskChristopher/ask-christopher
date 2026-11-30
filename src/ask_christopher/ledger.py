"""Shared spending ledger for paid evaluation runs - the pure half.

Two Stage 1 runs of the same candidate were once executed by independent
sessions under a single $8.00 approval and spent $9.49 between them. Each run
was within budget on its own; nothing knew the budget was shared. This module
is the bookkeeping that makes the budget shared: authorizations, operations,
reservations and settlements, kept in a ledger every session reads before it
spends. See docs/decisions/0005-evaluation-spend-ledger.md.

Everything here is pure - no I/O, no clock, no network. The git transport is
``ledger_git.py``; the per-run controller is ``governor.py``.

Money is integer **nanodollars** (1e-9 USD) throughout. Every list price in the
table below is a whole number of nanodollars per token, so token costs are
exact and every comparison at a spending boundary is an integer comparison. No
float ever decides whether a request may be sent.

Estimated spend (tokens times hard-coded list prices) and billed spend (the
figure in the Anthropic Console) are different quantities and are stored in
different fields. A billing figure *replaces* the estimates it covers; it is
never added to them.
"""

from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from typing import Any, Iterable, Mapping, Sequence

import yaml

__all__ = [
    "SCHEMA",
    "NANOS_PER_USD",
    "PRICING_NANOS_PER_TOKEN",
    "MAX_PRICED_INPUT_TOKENS",
    "FRAMING_TOKENS",
    "MODES",
    "LedgerError",
    "AuthorizationError",
    "BudgetError",
    "Operation",
    "Authorization",
    "CallBound",
    "usd_to_nanos",
    "short_text",
    "format_usd",
    "rates_for",
    "call_cost_nanos",
    "worst_case_call_nanos",
    "parse_authorization",
    "authorization_path",
    "execution_path",
    "usage_path",
    "LOCK_PATH",
    "new_execution",
    "dump_yaml",
    "load_yaml",
    "committed_nanos",
    "available_nanos",
    "plan_batch",
    "start_operation",
    "reserve",
    "checkpoint_reservation",
    "settle_reservation",
    "hold_reservation",
    "finish_operation",
    "release_unstarted_operation",
    "reconcile_reservation",
    "record_billing",
    "validate_execution",
]

SCHEMA = 1
NANOS_PER_USD = 1_000_000_000

#: Nanodollars per token. Claude Opus 5 list pricing as of 2026-07-25, the same
#: figures as ``client.PRICING_USD_PER_MTOK`` (5.00 / 25.00 USD per MTok, cache
#: write 1.25x, cache read 0.1x). A test asserts the two tables agree. A model
#: absent from this table cannot be authorized: an unpriced request has no
#: conservative bound, so it fails closed.
PRICING_NANOS_PER_TOKEN: dict[str, dict[str, int]] = {
    "claude-opus-5": {
        "input": 5_000,
        "cache_write": 6_250,
        "cache_read": 500,
        "output": 25_000,
    },
}

#: Above this prompt size some models bill a long-context rate this table does
#: not carry. Rather than guess, a bound larger than this is refused.
MAX_PRICED_INPUT_TOKENS = 200_000

#: Margin per request for tokens the byte count of the request body does not
#: show: role markers, the system wrapper, thinking configuration.
FRAMING_TOKENS = 1_024

MODES = ("live", "converse", "judge")

LOCK_PATH = "ledger/LOCK"

_ID = re.compile(r"^[a-z0-9][a-z0-9._-]{2,80}$")
_SHA256 = re.compile(r"^[0-9a-f]{64}$")
_COMMIT = re.compile(r"^[0-9a-f]{40}$")


class LedgerError(Exception):
    """Base class. Every refusal in this module is a LedgerError."""


class AuthorizationError(LedgerError):
    """The requested operation is not covered by a valid authorization."""


class BudgetError(LedgerError):
    """The conservative cost does not fit, or cannot be bounded."""


# --------------------------------------------------------------------------
# Money and pricing
# --------------------------------------------------------------------------


def usd_to_nanos(value: str | int | Decimal) -> int:
    """Parse a USD amount exactly. Floats are refused, not rounded."""
    if isinstance(value, float):
        raise LedgerError("monetary amounts must be strings or Decimals, not floats")
    try:
        amount = Decimal(str(value))
    except InvalidOperation as exc:
        raise LedgerError(f"not a monetary amount: {value!r}") from exc
    if not amount.is_finite() or amount < 0:
        raise LedgerError(f"monetary amount must be finite and non-negative: {value!r}")
    nanos = amount * NANOS_PER_USD
    if nanos != nanos.to_integral_value():
        raise LedgerError(f"amount has more precision than a nanodollar: {value!r}")
    return int(nanos)


def format_usd(nanos: int) -> str:
    """Exact display. Never rounds a figure the reader might compare to a cap."""
    whole, frac = divmod(abs(int(nanos)), NANOS_PER_USD)
    sign = "-" if nanos < 0 else ""
    text = f"{frac:09d}".rstrip("0")
    text = text.ljust(4, "0")
    return f"{sign}${whole}.{text}"


def rates_for(model: str) -> dict[str, int]:
    try:
        return PRICING_NANOS_PER_TOKEN[model]
    except KeyError:
        raise BudgetError(
            f"no price for model {model!r}; an unpriced request has no conservative bound"
        ) from None


def call_cost_nanos(model: str, usage: Mapping[str, Any]) -> int:
    """Exact estimated cost of one completed call from its provider-reported usage."""
    r = rates_for(model)
    return (
        int(usage.get("input_tokens") or 0) * r["input"]
        + int(usage.get("cache_creation_input_tokens") or 0) * r["cache_write"]
        + int(usage.get("cache_read_input_tokens") or 0) * r["cache_read"]
        + int(usage.get("output_tokens") or 0) * r["output"]
    )


def worst_case_call_nanos(model: str, input_tokens_bound: int, max_tokens: int) -> int:
    """Upper bound on the cost of one request.

    Every input token is priced at the most expensive input rate (a cache write
    on a miss), and output at the full ``max_tokens`` - which also bounds
    thinking, because thinking bills as output against the same limit. SDK
    retries are disabled in every paid path, so one request is one charge.
    """
    if input_tokens_bound < 0 or max_tokens <= 0:
        raise BudgetError("token bounds must be positive")
    if input_tokens_bound > MAX_PRICED_INPUT_TOKENS:
        raise BudgetError(
            f"input bound {input_tokens_bound:,} tokens exceeds {MAX_PRICED_INPUT_TOKENS:,}, "
            "above which the price table may not apply"
        )
    r = rates_for(model)
    input_rate = max(r["input"], r["cache_write"], r["cache_read"])
    return input_tokens_bound * input_rate + max_tokens * r["output"]


@dataclass(frozen=True)
class CallBound:
    """What is known, before sending, about the size of one request.

    ``prefix_bytes`` is the UTF-8 size of the cached system prefix and
    ``variable_tokens`` a bound on everything else (the user turn, replayed
    history, a judge brief and its output schema). A token is never smaller than
    a byte, so a byte count is a token bound with no tokenizer involved. Once a
    call has reported the real prefix size, :meth:`input_tokens` uses that - the
    prefix is byte-identical across the run, so its token count is fixed.
    """

    prefix_bytes: int
    variable_tokens: int
    max_tokens: int

    def input_tokens(self, observed_prefix_tokens: int | None = None) -> int:
        prefix = self.prefix_bytes
        if observed_prefix_tokens:
            prefix = min(prefix, observed_prefix_tokens)
        return prefix + self.variable_tokens + FRAMING_TOKENS

    def worst_nanos(self, model: str, observed_prefix_tokens: int | None = None) -> int:
        return worst_case_call_nanos(
            model, self.input_tokens(observed_prefix_tokens), self.max_tokens
        )


# --------------------------------------------------------------------------
# Authorization
# --------------------------------------------------------------------------


@dataclass(frozen=True)
class Operation:
    op_id: str
    mode: str
    cases: tuple[str, ...]
    sample: int
    effort: str
    max_tokens: int
    responses_from: str | None = None


@dataclass(frozen=True)
class Authorization:
    auth_id: str
    approved_by: str
    approval_reference: str
    created_at: datetime
    expires_at: datetime
    candidate_commit: str
    prompt_sha256: str
    judge_prompt_sha256: str
    cases_sha256: str
    model: str
    cap_nanos: int
    operations: tuple[Operation, ...]
    raw_sha256: str

    def operation(self, op_id: str) -> Operation:
        for op in self.operations:
            if op.op_id == op_id:
                return op
        raise AuthorizationError(
            f"operation {op_id!r} is not in authorization {self.auth_id!r}; "
            f"authorized: {[o.op_id for o in self.operations]}. An extra sample or "
            "command needs a new authorization."
        )

    def expired(self, now: datetime) -> bool:
        return now >= self.expires_at


_AUTH_KEYS = {
    "schema",
    "auth_id",
    "approved_by",
    "approval_reference",
    "created_at",
    "expires_at",
    "candidate_commit",
    "prompt_sha256",
    "judge_prompt_sha256",
    "cases_sha256",
    "model",
    "cap_usd",
    "operations",
}
_OP_KEYS = {"id", "mode", "cases", "sample", "effort", "max_tokens", "responses_from"}


#: Free text the ledger publishes. The repository is public, so these fields are
#: references, not messages: short, single-line, and never a pasted conversation.
SHORT_TEXT_LIMIT = 160


def short_text(value: Any, name: str, limit: int = SHORT_TEXT_LIMIT) -> str:
    """A public free-text field: non-empty, one line, at most ``limit`` characters."""
    text = str(value or "").strip()
    if not text:
        raise LedgerError(f"{name} is required and may not be empty")
    if "\n" in text or "\r" in text or len(text) > limit:
        raise LedgerError(
            f"{name} must be a single line of at most {limit} characters; it is published "
            "on a public branch, so give a reference, not a message"
        )
    return text


def _timestamp(value: Any, name: str) -> datetime:
    if isinstance(value, datetime):
        moment = value
    elif isinstance(value, str):
        try:
            moment = datetime.fromisoformat(value.replace("Z", "+00:00"))
        except ValueError as exc:
            raise AuthorizationError(f"{name}: not an ISO-8601 timestamp: {value!r}") from exc
    else:
        raise AuthorizationError(f"{name}: expected a timestamp, got {type(value).__name__}")
    if moment.tzinfo is None:
        raise AuthorizationError(f"{name}: timestamp must carry a timezone")
    return moment.astimezone(timezone.utc)


def parse_authorization(raw: bytes) -> Authorization:
    """Validate an authorization file strictly. Unknown keys are refused."""
    try:
        data = yaml.safe_load(raw.decode("utf-8"))
    except (UnicodeDecodeError, yaml.YAMLError) as exc:
        raise AuthorizationError(f"authorization is not valid YAML: {exc}") from exc
    if not isinstance(data, dict):
        raise AuthorizationError("authorization must be a mapping")
    unknown = set(data) - _AUTH_KEYS
    missing = _AUTH_KEYS - set(data)
    if unknown or missing:
        raise AuthorizationError(
            f"authorization keys wrong: missing {sorted(missing)}, unknown {sorted(unknown)}"
        )
    if data["schema"] != SCHEMA:
        raise AuthorizationError(f"unsupported authorization schema {data['schema']!r}")

    auth_id = str(data["auth_id"])
    if not _ID.match(auth_id):
        raise AuthorizationError(f"auth_id {auth_id!r} must match {_ID.pattern}")
    for key in ("approved_by", "approval_reference"):
        try:
            short_text(data[key], key)
        except LedgerError as exc:
            raise AuthorizationError(str(exc)) from None
    created = _timestamp(data["created_at"], "created_at")
    expires = _timestamp(data["expires_at"], "expires_at")
    if expires <= created:
        raise AuthorizationError("expires_at must be after created_at")
    commit = str(data["candidate_commit"])
    if not _COMMIT.match(commit):
        raise AuthorizationError("candidate_commit must be a full 40-character commit id")
    for key in ("prompt_sha256", "judge_prompt_sha256", "cases_sha256"):
        if not _SHA256.match(str(data[key])):
            raise AuthorizationError(f"{key} must be a 64-character sha256")
    model = str(data["model"])
    rates_for(model)
    if isinstance(data["cap_usd"], float):
        raise AuthorizationError("cap_usd must be quoted, e.g. cap_usd: '4.00'")
    cap = usd_to_nanos(data["cap_usd"])
    if cap <= 0:
        raise AuthorizationError("cap_usd must be positive")

    ops_raw = data["operations"]
    if not isinstance(ops_raw, list) or not ops_raw:
        raise AuthorizationError("operations must be a non-empty list")
    operations: list[Operation] = []
    seen: dict[str, Operation] = {}
    for entry in ops_raw:
        if not isinstance(entry, dict):
            raise AuthorizationError("each operation must be a mapping")
        bad = set(entry) - _OP_KEYS
        if bad or not {"id", "mode", "cases", "sample", "effort", "max_tokens"} <= set(entry):
            raise AuthorizationError(f"operation keys wrong: {sorted(entry)}")
        op_id = str(entry["id"])
        if not _ID.match(op_id) or op_id in seen:
            raise AuthorizationError(f"operation id {op_id!r} invalid or duplicated")
        mode = str(entry["mode"])
        if mode not in MODES:
            raise AuthorizationError(f"operation {op_id}: mode must be one of {MODES}")
        cases = entry["cases"]
        if (
            not isinstance(cases, list)
            or not cases
            or len(set(cases)) != len(cases)
            or not all(isinstance(c, str) and c for c in cases)
        ):
            raise AuthorizationError(f"operation {op_id}: cases must be a non-empty unique list")
        sample = entry["sample"]
        max_tokens = entry["max_tokens"]
        if not isinstance(sample, int) or sample < 1:
            raise AuthorizationError(f"operation {op_id}: sample must be a positive integer")
        if not isinstance(max_tokens, int) or max_tokens < 1:
            raise AuthorizationError(f"operation {op_id}: max_tokens must be a positive integer")
        source = entry.get("responses_from")
        if mode == "judge":
            if source not in seen or seen[source].mode == "judge":
                raise AuthorizationError(
                    f"operation {op_id}: a judge operation needs responses_from naming an "
                    "earlier live or converse operation"
                )
            if not set(cases) <= set(seen[source].cases):
                raise AuthorizationError(
                    f"operation {op_id}: judges cases its source operation does not produce"
                )
        elif source is not None:
            raise AuthorizationError(f"operation {op_id}: only judge operations take responses_from")
        op = Operation(
            op_id=op_id,
            mode=mode,
            cases=tuple(cases),
            sample=sample,
            effort=str(entry["effort"]),
            max_tokens=max_tokens,
            responses_from=source,
        )
        seen[op_id] = op
        operations.append(op)

    return Authorization(
        auth_id=auth_id,
        approved_by=str(data["approved_by"]),
        approval_reference=str(data["approval_reference"]),
        created_at=created,
        expires_at=expires,
        candidate_commit=commit,
        prompt_sha256=str(data["prompt_sha256"]),
        judge_prompt_sha256=str(data["judge_prompt_sha256"]),
        cases_sha256=str(data["cases_sha256"]),
        model=model,
        cap_nanos=cap,
        operations=tuple(operations),
        raw_sha256=hashlib.sha256(raw).hexdigest(),
    )


def authorization_path(auth_id: str) -> str:
    return f"ledger/authorizations/{auth_id}.yaml"


def execution_path(auth_id: str) -> str:
    return f"ledger/executions/{auth_id}.yaml"


def usage_path(auth_id: str, op_id: str) -> str:
    return f"ledger/usage/{auth_id}/{op_id}.jsonl"


# --------------------------------------------------------------------------
# Execution state
# --------------------------------------------------------------------------
#
# One YAML document per authorization. Amounts are integers in nanodollars.
#
#   operations.<op>.status   pending -> running -> completed | partial |
#                            needs_reconciliation (-> reconciled)
#   reservations[].status    open -> settled | held (-> settled by reconcile)
#
# A reservation counts against the cap at its full reserved amount while it is
# open or held, and at its consumed amount once settled. That is the whole
# conservative rule: money is released only by a settlement that knows what was
# spent, and a request whose outcome is unknown keeps its reservation.


def _iso(moment: datetime) -> str:
    return moment.astimezone(timezone.utc).replace(microsecond=0).isoformat()


def dump_yaml(data: Any) -> bytes:
    return yaml.safe_dump(data, sort_keys=False, allow_unicode=False).encode("utf-8")


def load_yaml(raw: bytes) -> Any:
    return yaml.safe_load(raw.decode("utf-8"))


def new_execution(auth: Authorization) -> dict[str, Any]:
    return {
        "schema": SCHEMA,
        "execution_id": auth.auth_id,
        "authorization_sha256": auth.raw_sha256,
        "cap_nanos": auth.cap_nanos,
        "operations": {
            op.op_id: {"status": "pending", "holder": None} for op in auth.operations
        },
        "reservations": [],
        "billing": [],
        "log": [],
    }


def _covered(state: Mapping[str, Any]) -> set[str]:
    covered: set[str] = set()
    for entry in state.get("billing", []):
        covered.update(entry["covers"])
    return covered


def committed_nanos(state: Mapping[str, Any]) -> int:
    """Everything counted against the cap, with nothing counted twice."""
    covered = _covered(state)
    total = 0
    for res in state.get("reservations", []):
        if res["id"] in covered:
            continue
        if res["status"] in ("open", "held"):
            # Held unknown spend lives inside the reservation; it is counted
            # once, through the reservation, unless recorded plus held spend
            # has overrun it.
            total += max(
                int(res["reserved_nanos"]),
                int(res["consumed_nanos"]) + int(res.get("held_nanos") or 0),
            )
        else:
            total += int(res["consumed_nanos"])
    total += sum(int(b["billed_nanos"]) for b in state.get("billing", []))
    return total


def available_nanos(auth: Authorization, state: Mapping[str, Any]) -> int:
    return auth.cap_nanos - committed_nanos(state)


def plan_batch(unit_costs: Sequence[int], available: int) -> int:
    """How many leading units fit. Integer comparison; equality fits."""
    total = 0
    for count, cost in enumerate(unit_costs):
        if total + cost > available:
            return count
        total += cost
    return len(unit_costs)


def _op_state(state: Mapping[str, Any], op_id: str) -> dict[str, Any]:
    try:
        return state["operations"][op_id]
    except KeyError:
        raise AuthorizationError(f"operation {op_id!r} has no state in this execution") from None


def _reservation(state: Mapping[str, Any], res_id: str) -> dict[str, Any]:
    for res in state["reservations"]:
        if res["id"] == res_id:
            return res
    raise LedgerError(f"no reservation {res_id!r}")


def _check_live(auth: Authorization, state: Mapping[str, Any], now: datetime) -> None:
    if state.get("authorization_sha256") != auth.raw_sha256:
        raise AuthorizationError(
            "authorization file changed since this execution began; it is append-only"
        )
    if auth.expired(now):
        raise AuthorizationError(f"authorization {auth.auth_id} expired at {_iso(auth.expires_at)}")


def start_operation(
    auth: Authorization,
    state: dict[str, Any],
    op_id: str,
    holder: str,
    now: datetime,
) -> None:
    """Mark an operation running. Refuses duplicates and re-use."""
    _check_live(auth, state, now)
    op = auth.operation(op_id)
    for res in state["reservations"]:
        if res["status"] == "held":
            raise AuthorizationError(
                f"reservation {res['id']} has an unknown outcome; reconcile it first"
            )
    entry = _op_state(state, op_id)
    status = entry["status"]
    if status == "completed":
        raise AuthorizationError(f"operation {op_id} already completed; it cannot run twice")
    if status == "running":
        raise AuthorizationError(f"operation {op_id} is already running ({entry.get('holder')})")
    if status != "pending":
        raise AuthorizationError(
            f"operation {op_id} already ran ({status}); a re-run needs a new authorization"
        )
    if op.responses_from is not None:
        source = _op_state(state, op.responses_from)
        if source["status"] not in ("completed", "partial", "reconciled"):
            raise AuthorizationError(
                f"operation {op_id} judges {op.responses_from}, which has not finished"
            )
    entry.update({"status": "running", "holder": holder, "started_at": _iso(now)})
    state["log"].append({"at": _iso(now), "event": "start", "operation": op_id})


def _require_holder(state: Mapping[str, Any], op_id: str, holder: str) -> dict[str, Any]:
    entry = _op_state(state, op_id)
    if entry["status"] != "running" or entry.get("holder") != holder:
        raise AuthorizationError(
            f"operation {op_id} is not running under this holder; refusing to act for another run"
        )
    return entry


def reserve(
    auth: Authorization,
    state: dict[str, Any],
    op_id: str,
    holder: str,
    amount: int,
    now: datetime,
) -> str:
    """Record a reservation. Re-validates expiry, scope and ownership each time."""
    _check_live(auth, state, now)
    auth.operation(op_id)
    _require_holder(state, op_id, holder)
    if amount <= 0:
        raise BudgetError("a reservation must be positive")
    for res in state["reservations"]:
        if res["operation"] == op_id and res["status"] == "open":
            raise LedgerError(f"reservation {res['id']} is still open; settle it first")
    available = available_nanos(auth, state)
    if amount > available:
        raise BudgetError(
            f"reservation {format_usd(amount)} exceeds available {format_usd(available)}"
        )
    res_id = f"r{len(state['reservations']) + 1:04d}"
    state["reservations"].append(
        {
            "id": res_id,
            "operation": op_id,
            "holder": holder,
            "created_at": _iso(now),
            "reserved_nanos": amount,
            "consumed_nanos": 0,
            "held_nanos": 0,
            "calls": 0,
            "status": "open",
        }
    )
    return res_id


def checkpoint_reservation(
    state: dict[str, Any], res_id: str, holder: str, consumed: int, calls: int
) -> None:
    res = _reservation(state, res_id)
    if res["holder"] != holder or res["status"] != "open":
        raise AuthorizationError(f"reservation {res_id} is not open under this holder")
    res["consumed_nanos"] = consumed
    res["calls"] = calls


def settle_reservation(
    state: dict[str, Any], res_id: str, holder: str, consumed: int, calls: int, now: datetime
) -> None:
    """Close a reservation at what was spent, releasing the rest."""
    res = _reservation(state, res_id)
    if res["holder"] != holder or res["status"] != "open":
        raise AuthorizationError(f"reservation {res_id} is not open under this holder")
    res.update(
        {
            "consumed_nanos": consumed,
            "calls": calls,
            "status": "settled",
            "settled_at": _iso(now),
            "settled_by": "runner",
        }
    )
    if consumed > res["reserved_nanos"]:
        res["overrun"] = True


def hold_reservation(
    state: dict[str, Any], res_id: str, holder: str, consumed: int, held: int, calls: int,
    reason: str, now: datetime,
) -> None:
    """A request's billing outcome is unknown: keep the whole reservation."""
    res = _reservation(state, res_id)
    if res["holder"] != holder or res["status"] != "open":
        raise AuthorizationError(f"reservation {res_id} is not open under this holder")
    res.update(
        {
            "consumed_nanos": consumed,
            "held_nanos": held,
            "calls": calls,
            "status": "held",
            "held_at": _iso(now),
            "held_reason": reason,
        }
    )


def finish_operation(
    state: dict[str, Any],
    op_id: str,
    holder: str,
    outcome: str,
    cases_completed: Iterable[str],
    cases_not_run: Iterable[str],
    artifacts: Iterable[Mapping[str, str]],
    now: datetime,
    interrupted: Mapping[str, int] | None = None,
) -> None:
    if outcome not in ("completed", "partial", "needs_reconciliation"):
        raise LedgerError(f"unknown outcome {outcome!r}")
    entry = _require_holder(state, op_id, holder)
    for res in state["reservations"]:
        if res["operation"] == op_id and res["status"] == "open":
            raise LedgerError(f"reservation {res['id']} still open at finish")
    entry.update(
        {
            "status": outcome,
            "finished_at": _iso(now),
            "cases_completed": list(cases_completed),
            "cases_not_run": list(cases_not_run),
            "artifacts": [dict(a) for a in artifacts],
            # Units that sent requests but did not complete: billed, journaled,
            # and not scored. Listed so coverage is never overstated.
            "units_interrupted": dict(interrupted or {}),
        }
    )
    if outcome != "needs_reconciliation":
        entry["holder"] = None
    state["log"].append({"at": _iso(now), "event": f"finish:{outcome}", "operation": op_id})


def release_unstarted_operation(
    state: dict[str, Any], op_id: str, holder: str, reason: str, now: datetime
) -> None:
    """Return an operation that never reserved anything to pending."""
    entry = _require_holder(state, op_id, holder)
    if any(r["operation"] == op_id for r in state["reservations"]):
        raise LedgerError(f"operation {op_id} has reservations; it cannot be released unspent")
    reason = short_text(reason, "reason")
    entry.update({"status": "pending", "holder": None})
    entry.pop("started_at", None)
    state["log"].append(
        {"at": _iso(now), "event": "released_unspent", "operation": op_id, "reason": reason}
    )


def reconcile_reservation(
    state: dict[str, Any],
    res_id: str,
    settle_nanos: int,
    evidence: str,
    now: datetime,
) -> None:
    """Manual settlement of an open or held reservation. The amount is never implied."""
    if not str(evidence or "").strip():
        raise LedgerError("reconciliation needs evidence (what the figure is based on)")
    evidence = short_text(evidence, "evidence")
    res = _reservation(state, res_id)
    if res["status"] not in ("open", "held"):
        raise LedgerError(f"reservation {res_id} is {res['status']}, not open or held")
    res.update(
        {
            "consumed_nanos": settle_nanos,
            "status": "settled",
            "settled_at": _iso(now),
            "settled_by": "manual",
            "evidence": evidence,
        }
    )
    entry = state["operations"][res["operation"]]
    still_unsettled = [
        r for r in state["reservations"]
        if r["operation"] == res["operation"] and r["status"] in ("open", "held")
    ]
    if not still_unsettled and entry["status"] in ("running", "needs_reconciliation"):
        entry.update({"status": "reconciled", "holder": None, "finished_at": _iso(now)})
    state["log"].append(
        {"at": _iso(now), "event": "reconciled", "reservation": res_id, "evidence": evidence}
    )


def record_billing(
    state: dict[str, Any],
    covers: Sequence[str],
    billed_nanos: int,
    source: str,
    now: datetime,
) -> None:
    """Replace the estimates of settled reservations with a provider figure."""
    if not covers or not str(source or "").strip():
        raise LedgerError("billing needs the reservations it covers and its source")
    source = short_text(source, "source")
    already = _covered(state)
    for res_id in covers:
        res = _reservation(state, res_id)
        if res_id in already:
            raise LedgerError(f"reservation {res_id} is already covered by a billing figure")
        if res["status"] != "settled":
            raise LedgerError(f"reservation {res_id} is {res['status']}; settle it before billing")
    state["billing"].append(
        {
            "id": f"b{len(state['billing']) + 1:03d}",
            "covers": list(covers),
            "billed_nanos": billed_nanos,
            "source": source,
            "recorded_at": _iso(now),
        }
    )


def validate_execution(state: Mapping[str, Any]) -> None:
    """Invariants a ledger reader can check without trusting the writer."""
    seen: set[str] = set()
    ids = {r["id"] for r in state.get("reservations", [])}
    for entry in state.get("billing", []):
        for res_id in entry["covers"]:
            if res_id in seen:
                raise LedgerError(f"reservation {res_id} covered by two billing figures")
            if res_id not in ids:
                raise LedgerError(f"billing covers unknown reservation {res_id}")
            seen.add(res_id)
    for res in state.get("reservations", []):
        for key in ("reserved_nanos", "consumed_nanos", "held_nanos"):
            if not isinstance(res[key], int) or res[key] < 0:
                raise LedgerError(f"reservation {res['id']}: {key} must be a non-negative integer")


def usage_line(entry: Mapping[str, Any]) -> str:
    """One JSONL line, keys sorted, no trailing whitespace."""
    return json.dumps(dict(entry), sort_keys=True, separators=(",", ":"))
