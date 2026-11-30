"""Offline tests for the evaluation spending ledger and the per-run governor.

No network and no API key. A temporary bare repository stands in for GitHub,
and two clones of it stand in for two independent cloud sessions. Requests are
never sent: the governor is driven directly with fabricated usage, which is
exactly what it sees from the runner.

The integer arithmetic below is deliberate. One test call, before the prefix
is observed, has a worst case of exactly 15,775,000 nanodollars:

    input bound  = 1,000 prefix bytes + 100 variable + 1,024 framing = 2,124 tokens
                   x 6,250 nanodollars (cache-write rate)            = 13,275,000
    output bound = 100 max_tokens x 25,000                           =  2,500,000

and once a call reports a 500-token prefix, 12,650,000. Each fabricated call
actually costs 1,500,000 (50 input, 500 cache-read, 40 output tokens).
"""

from __future__ import annotations

import shutil
import subprocess
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path
from typing import Any

import pytest
import yaml

from ask_christopher import ledger as L
from ask_christopher.governor import Binding, GovernanceStop, Governor
from ask_christopher.ledger_git import GitLedgerStore, LedgerUnavailable, PushRejected

T0 = datetime(2026, 12, 1, 12, 0, tzinfo=timezone.utc)
BOUND = L.CallBound(prefix_bytes=1_000, variable_tokens=100, max_tokens=100)
FIRST_WORST = 15_775_000
OBSERVED_WORST = 12_650_000
USAGE = {
    "input_tokens": 50,
    "cache_creation_input_tokens": 0,
    "cache_read_input_tokens": 500,
    "output_tokens": 40,
    "request_id": "req_test",
    "stop_reason": "end_turn",
}
CALL_COST = 1_500_000

COMMIT = "a" * 40
PROMPT = "b" * 64
JUDGE = "c" * 64
CASES = "d" * 64


# --------------------------------------------------------------------------
# Fixtures
# --------------------------------------------------------------------------


def _git(cwd: Path, *args: str) -> None:
    subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True)


@pytest.fixture
def remote(tmp_path: Path) -> Path:
    path = tmp_path / "remote.git"
    _git(tmp_path, "init", "-q", "--bare", str(path))
    return path


def _session(tmp_path: Path, remote: Path, name: str) -> GitLedgerStore:
    repo = tmp_path / name
    repo.mkdir()
    _git(repo, "init", "-q")
    _git(repo, "remote", "add", "origin", str(remote))
    return GitLedgerStore(repo=repo)


@pytest.fixture
def a(tmp_path: Path, remote: Path) -> GitLedgerStore:
    return _session(tmp_path, remote, "session-a")


@pytest.fixture
def b(tmp_path: Path, remote: Path) -> GitLedgerStore:
    return _session(tmp_path, remote, "session-b")


class Clock:
    def __init__(self) -> None:
        self.now = T0

    def __call__(self) -> datetime:
        return self.now


def _op(op_id: str, mode: str = "live", cases: list[str] | None = None, **extra: Any) -> dict:
    op = {
        "id": op_id,
        "mode": mode,
        "cases": cases or ["c1", "c2", "c3", "c4"],
        "sample": extra.pop("sample", 1),
        "effort": extra.pop("effort", "low" if mode != "judge" else "high"),
        "max_tokens": extra.pop("max_tokens", 100),
    }
    op.update(extra)
    return op


def auth_bytes(
    auth_id: str = "t-auth",
    cap: str = "1.00",
    ops: list[dict] | None = None,
    expires: str = "2026-12-02T12:00:00Z",
    **over: Any,
) -> bytes:
    doc = {
        "schema": 1,
        "auth_id": auth_id,
        "approved_by": "Test Owner",
        "approval_reference": "test fixture",
        "created_at": "2026-12-01T00:00:00Z",
        "expires_at": expires,
        "candidate_commit": COMMIT,
        "prompt_sha256": PROMPT,
        "judge_prompt_sha256": JUDGE,
        "cases_sha256": CASES,
        "model": "claude-opus-5",
        "cap_usd": cap,
        "operations": ops or [_op("s1-live")],
    }
    doc.update(over)
    return yaml.safe_dump(doc, sort_keys=False).encode()


def publish(store: GitLedgerStore, raw: bytes) -> L.Authorization:
    auth = L.parse_authorization(raw)
    store.transact(lambda view: {L.authorization_path(auth.auth_id): raw}, "authorize")
    return auth


def binding(op_cases: tuple[str, ...] = ("c1", "c2", "c3", "c4"), **over: Any) -> Binding:
    values = dict(
        candidate_commit=COMMIT, prompt_sha256=PROMPT, judge_prompt_sha256=JUDGE,
        cases_sha256=CASES, model="claude-opus-5", mode="live", effort="low",
        max_tokens=100, cases=op_cases, responses=None,
    )
    values.update(over)
    return Binding(**values)


def governor(
    store: GitLedgerStore, tmp_path: Path, op: str = "s1-live", auth: str = "t-auth",
    clock: Clock | None = None, name: str = "journal",
) -> Governor:
    gov = Governor(store, auth, op, tmp_path / f"{name}.usage.jsonl", clock=clock or Clock())
    return gov


def units(ids: tuple[str, ...] = ("c1", "c2", "c3", "c4")) -> list[tuple[str, list[L.CallBound]]]:
    return [(i, [BOUND]) for i in ids]


def run_all(gov: Governor, ids: tuple[str, ...] = ("c1", "c2", "c3", "c4"), sent: list | None = None) -> list[str]:
    """Drive units the way the runner does. Returns the units completed."""
    done: list[str] = []
    for unit in ids:
        try:
            gov.begin_unit(unit)
        except GovernanceStop:
            break
        gov.before_call(BOUND)
        if sent is not None:
            sent.append(unit)
        gov.after_call(USAGE, case_id=unit)
        done.append(unit)
    return done


def state_of(store: GitLedgerStore, auth_id: str = "t-auth") -> dict:
    state = store.view().execution(auth_id)
    assert state is not None
    return state


# --------------------------------------------------------------------------
# Money, pricing and bounds
# --------------------------------------------------------------------------


def test_amounts_are_exact_integers_and_floats_are_refused() -> None:
    assert L.usd_to_nanos("4.00") == 4_000_000_000
    assert L.usd_to_nanos("0.000000001") == 1
    with pytest.raises(L.LedgerError):
        L.usd_to_nanos(4.0)  # type: ignore[arg-type]
    with pytest.raises(L.LedgerError):
        L.usd_to_nanos("0.0000000001")
    with pytest.raises(L.LedgerError):
        L.usd_to_nanos("-1")
    assert L.format_usd(15_775_000) == "$0.015775"
    assert L.format_usd(4_000_000_000) == "$4.0000"


def test_price_table_agrees_with_the_client_table() -> None:
    from ask_christopher.client import (
        _CACHE_READ_MULTIPLIER,
        _CACHE_WRITE_MULTIPLIER,
        PRICING_USD_PER_MTOK,
    )

    for model, rates in L.PRICING_NANOS_PER_TOKEN.items():
        usd = PRICING_USD_PER_MTOK[model]
        assert rates["input"] == round(usd["input"] * 1000)
        assert rates["output"] == round(usd["output"] * 1000)
        assert rates["cache_write"] == round(usd["input"] * _CACHE_WRITE_MULTIPLIER * 1000)
        assert rates["cache_read"] == round(usd["input"] * _CACHE_READ_MULTIPLIER * 1000)


def test_call_cost_matches_the_client_float_cost_exactly() -> None:
    from ask_christopher.client import RequestMetrics

    metrics = RequestMetrics("claude-opus-5", 50, 40, 0, 500, 1.0, "end_turn", "r")
    assert L.call_cost_nanos("claude-opus-5", metrics.as_dict()) == CALL_COST
    assert abs(metrics.total_cost_usd - CALL_COST / 1e9) < 1e-12


def test_worst_case_uses_the_cache_write_rate_and_full_output_limit() -> None:
    assert BOUND.worst_nanos("claude-opus-5") == FIRST_WORST
    assert BOUND.worst_nanos("claude-opus-5", observed_prefix_tokens=500) == OBSERVED_WORST
    # An observation never raises the bound above the byte bound.
    assert BOUND.worst_nanos("claude-opus-5", observed_prefix_tokens=10_000) == FIRST_WORST
    # Output-limit boundary: one more output token is exactly one output price more.
    wider = L.CallBound(1_000, 100, 101)
    assert wider.worst_nanos("claude-opus-5") - FIRST_WORST == 25_000


def test_unpriced_models_and_unpriced_sizes_fail_closed() -> None:
    with pytest.raises(L.BudgetError):
        L.worst_case_call_nanos("some-other-model", 10, 10)
    with pytest.raises(L.BudgetError):
        L.worst_case_call_nanos("claude-opus-5", L.MAX_PRICED_INPUT_TOKENS + 1, 10)
    assert L.worst_case_call_nanos("claude-opus-5", L.MAX_PRICED_INPUT_TOKENS, 10) > 0


def test_planning_boundary_equal_fits_one_nano_over_does_not() -> None:
    assert L.plan_batch([10, 10, 10], 20) == 2
    assert L.plan_batch([10, 10, 10], 19) == 1
    assert L.plan_batch([10], 9) == 0


# --------------------------------------------------------------------------
# Authorization schema
# --------------------------------------------------------------------------


def test_a_well_formed_authorization_parses_with_multiple_modes() -> None:
    auth = L.parse_authorization(
        auth_bytes(ops=[_op("s1-live"), _op("s1-judge", "judge", ["c1", "c2"], responses_from="s1-live")])
    )
    assert [o.mode for o in auth.operations] == ["live", "judge"]
    assert auth.cap_nanos == 1_000_000_000


@pytest.mark.parametrize(
    "over, message",
    [
        ({"cap_usd": 4.0}, "quoted"),
        ({"extra_key": 1}, "unknown"),
        ({"candidate_commit": "abc"}, "40-character"),
        ({"model": "unknown-model"}, "no price"),
        ({"expires_at": "2026-11-30T00:00:00Z"}, "after created_at"),
        ({"approved_by": " "}, "approved_by"),
    ],
)
def test_malformed_authorizations_are_refused(over: dict, message: str) -> None:
    with pytest.raises(L.LedgerError, match=message):
        L.parse_authorization(auth_bytes(**over))


def test_a_judge_operation_must_name_an_earlier_source_covering_its_cases() -> None:
    with pytest.raises(L.AuthorizationError, match="responses_from"):
        L.parse_authorization(auth_bytes(ops=[_op("s1-judge", "judge")]))
    with pytest.raises(L.AuthorizationError, match="does not produce"):
        L.parse_authorization(
            auth_bytes(ops=[_op("s1-live", cases=["c1"]), _op("s1-judge", "judge", ["c2"], responses_from="s1-live")])
        )


# --------------------------------------------------------------------------
# Accounting: no double counting
# --------------------------------------------------------------------------


def _state_with_settled(amounts: list[int]) -> tuple[L.Authorization, dict]:
    auth = L.parse_authorization(auth_bytes())
    state = L.new_execution(auth)
    L.start_operation(auth, state, "s1-live", "h", T0)
    for amount in amounts:
        rid = L.reserve(auth, state, "s1-live", "h", 100_000_000, T0)
        L.settle_reservation(state, rid, "h", amount, 1, T0)
    return auth, state


def test_billing_replaces_estimates_rather_than_adding_to_them() -> None:
    auth, state = _state_with_settled([30_000_000, 20_000_000])
    assert L.committed_nanos(state) == 50_000_000
    L.record_billing(state, ["r0001", "r0002"], 52_000_000, "Console export", T0)
    assert L.committed_nanos(state) == 52_000_000
    with pytest.raises(L.LedgerError, match="already covered"):
        L.record_billing(state, ["r0001"], 1, "again", T0)
    L.validate_execution(state)


def test_open_and_held_reservations_count_in_full_and_settled_ones_at_consumption() -> None:
    auth = L.parse_authorization(auth_bytes())
    state = L.new_execution(auth)
    L.start_operation(auth, state, "s1-live", "h", T0)
    rid = L.reserve(auth, state, "s1-live", "h", 40_000_000, T0)
    assert L.committed_nanos(state) == 40_000_000
    L.hold_reservation(state, rid, "h", 1_000_000, 15_000_000, 1, "unknown", T0)
    assert L.committed_nanos(state) == 40_000_000
    with pytest.raises(L.LedgerError, match="settle it before billing"):
        L.record_billing(state, [rid], 1, "console", T0)
    with pytest.raises(L.LedgerError, match="evidence"):
        L.reconcile_reservation(state, rid, 1_000_000, " ", T0)
    L.reconcile_reservation(state, rid, 16_000_000, "Console shows 2 requests", T0)
    assert L.committed_nanos(state) == 16_000_000


def test_a_reservation_larger_than_what_is_available_is_refused() -> None:
    auth = L.parse_authorization(auth_bytes(cap="0.01"))
    state = L.new_execution(auth)
    L.start_operation(auth, state, "s1-live", "h", T0)
    L.reserve(auth, state, "s1-live", "h", 10_000_000, T0)  # exactly the cap: allowed
    with pytest.raises(L.LedgerError):
        L.reserve(auth, state, "s1-live", "h", 1, T0)


# --------------------------------------------------------------------------
# The git store: compare-and-swap
# --------------------------------------------------------------------------


def test_the_second_writer_on_a_stale_tip_is_rejected(a: GitLedgerStore, b: GitLedgerStore) -> None:
    publish(a, auth_bytes())
    tip_a, tip_b = a.fetch(), b.fetch()
    assert tip_a == tip_b
    a.push(a.commit(tip_a, {"x": b"1"}, "a"))
    with pytest.raises(PushRejected):
        b.push(b.commit(tip_b, {"y": b"2"}, "b"))


def test_an_unreachable_ledger_is_unavailable_not_empty(tmp_path: Path, a: GitLedgerStore, remote: Path) -> None:
    publish(a, auth_bytes())
    shutil.move(str(remote), str(tmp_path / "gone.git"))
    with pytest.raises(LedgerUnavailable):
        a.view()


# --------------------------------------------------------------------------
# Claims: duplicates, concurrency, scope
# --------------------------------------------------------------------------


def _stale_once(store: GitLedgerStore) -> None:
    """Make the store's next read return the tip it saw before - a race in miniature."""
    stale = store.fetch()
    real = store.fetch
    calls = {"n": 0}

    def fetch() -> str | None:
        calls["n"] += 1
        tip = real()
        return stale if calls["n"] == 1 else tip

    store.fetch = fetch  # type: ignore[method-assign]


def test_two_sessions_racing_for_one_authorization_admit_exactly_one(
    tmp_path: Path, a: GitLedgerStore, b: GitLedgerStore
) -> None:
    publish(a, auth_bytes())
    _stale_once(b)  # b read the ledger before a's claim landed
    governor(a, tmp_path, name="a").claim(binding())
    with pytest.raises(L.AuthorizationError, match="locked"):
        governor(b, tmp_path, name="b").claim(binding())
    lock = a.view().lock()
    assert lock and lock["operation"] == "s1-live"


def test_two_sessions_claiming_different_authorizations_concurrently(
    tmp_path: Path, a: GitLedgerStore, b: GitLedgerStore
) -> None:
    publish(a, auth_bytes("t-auth"))
    publish(a, auth_bytes("t-other"))
    _stale_once(b)
    governor(a, tmp_path, auth="t-auth", name="a").claim(binding())
    with pytest.raises(L.AuthorizationError, match="locked by t-auth"):
        governor(b, tmp_path, auth="t-other", name="b").claim(binding())
    # The loser changed nothing: its execution was never created.
    assert b.view().execution("t-other") is None


def test_a_completed_operation_cannot_be_run_again(tmp_path: Path, a: GitLedgerStore) -> None:
    publish(a, auth_bytes())
    gov = governor(a, tmp_path)
    gov.claim(binding())
    gov.set_units(units())
    done = run_all(gov)
    assert gov.finish(done, [], []) == "completed"
    with pytest.raises(L.AuthorizationError, match="already completed"):
        governor(a, tmp_path, name="again").claim(binding())


def test_an_additional_unauthorized_sample_is_refused(tmp_path: Path, a: GitLedgerStore) -> None:
    publish(a, auth_bytes(ops=[_op("s1-live"), _op("s2-live", sample=2)]))
    with pytest.raises(L.AuthorizationError, match="not in authorization"):
        governor(a, tmp_path, op="s3-live").claim(binding())


@pytest.mark.parametrize(
    "over",
    [
        {"candidate_commit": "e" * 40},
        {"prompt_sha256": "e" * 64},
        {"judge_prompt_sha256": "e" * 64},
        {"cases_sha256": "e" * 64},
        {"model": "claude-other"},
        {"effort": "high"},
        {"max_tokens": 101},
        {"cases": ("c1", "c2", "c3", "c4", "c5")},
        {"mode": "converse"},
    ],
)
def test_a_run_that_differs_from_its_authorization_is_refused(
    tmp_path: Path, a: GitLedgerStore, over: dict
) -> None:
    publish(a, auth_bytes())
    with pytest.raises(L.AuthorizationError):
        governor(a, tmp_path).claim(binding(**over))
    assert a.view().lock() is None


def test_an_expired_authorization_is_refused_at_claim(tmp_path: Path, a: GitLedgerStore) -> None:
    publish(a, auth_bytes())
    clock = Clock()
    clock.now = T0 + timedelta(days=2)
    with pytest.raises(L.AuthorizationError, match="expired"):
        governor(a, tmp_path, clock=clock).claim(binding())


def test_one_authorization_covers_live_then_judge(tmp_path: Path, a: GitLedgerStore) -> None:
    publish(a, auth_bytes(ops=[_op("s1-live"), _op("s1-judge", "judge", ["c1", "c2"], responses_from="s1-live")]))
    live = governor(a, tmp_path, name="live")
    live.claim(binding())
    live.set_units(units())
    artifact = {"kind": "responses", "path": "docs/evals/r.json", "sha256": "f" * 64}
    assert live.finish(run_all(live), [], [artifact]) == "completed"

    judge_binding = binding(("c1", "c2"), mode="judge", effort="high",
                            responses=("docs/evals/r.json", "f" * 64))
    wrong = binding(("c1", "c2"), mode="judge", effort="high",
                    responses=("docs/evals/r.json", "0" * 64))
    with pytest.raises(L.AuthorizationError, match="not an artifact"):
        governor(a, tmp_path, op="s1-judge", name="j0").claim(wrong)
    judge = governor(a, tmp_path, op="s1-judge", name="j")
    judge.claim(judge_binding)
    judge.set_units([("c1", [BOUND] * 3), ("c2", [BOUND] * 3)])
    done = []
    for unit in ("c1", "c2"):
        judge.begin_unit(unit)
        for _ in range(3):
            judge.before_call(BOUND)
            judge.after_call(USAGE)
        done.append(unit)
    assert judge.finish(done, [], []) == "completed"
    state = state_of(a)
    assert state["operations"]["s1-live"]["status"] == "completed"
    assert state["operations"]["s1-judge"]["status"] == "completed"
    assert L.committed_nanos(state) == CALL_COST * (4 + 6)


# --------------------------------------------------------------------------
# Reservations: persisted before sending, released after
# --------------------------------------------------------------------------


def test_a_reservation_is_on_the_remote_before_the_first_request(tmp_path: Path, a: GitLedgerStore, b: GitLedgerStore) -> None:
    publish(a, auth_bytes())
    gov = governor(a, tmp_path)
    gov.claim(binding())
    gov.set_units(units())
    gov.begin_unit("c1")
    # Another session, reading the remote now, already sees the money committed.
    seen = state_of(b)
    assert seen["reservations"][0]["status"] == "open"
    assert L.committed_nanos(seen) == seen["reservations"][0]["reserved_nanos"] > 0


def test_remote_reservation_failure_means_nothing_is_sent(
    tmp_path: Path, a: GitLedgerStore, remote: Path
) -> None:
    publish(a, auth_bytes())
    gov = governor(a, tmp_path)
    gov.claim(binding())
    gov.set_units(units())
    shutil.move(str(remote), str(tmp_path / "gone.git"))
    sent: list[str] = []
    assert run_all(gov, sent=sent) == []
    assert sent == []
    assert gov.halted and "nothing sent" in gov.halted


def test_unused_reservation_is_released_on_settlement(tmp_path: Path, a: GitLedgerStore) -> None:
    publish(a, auth_bytes())
    gov = governor(a, tmp_path)
    gov.claim(binding())
    gov.set_units(units())
    assert gov.finish(run_all(gov), [], []) == "completed"
    state = state_of(a)
    assert all(r["status"] == "settled" for r in state["reservations"])
    assert L.committed_nanos(state) == 4 * CALL_COST
    assert a.view().lock() is None


def test_usage_is_checkpointed_to_the_remote_during_the_run(tmp_path: Path, a: GitLedgerStore) -> None:
    publish(a, auth_bytes(ops=[_op("s1-live", cases=[f"c{i}" for i in range(1, 7)])]))
    gov = governor(a, tmp_path)
    ids = tuple(f"c{i}" for i in range(1, 7))
    gov.claim(binding(ids))
    gov.set_units(units(ids))
    for unit in ids[:5]:
        gov.begin_unit(unit)
        gov.before_call(BOUND)
        gov.after_call(USAGE)
    lines = (a.view().read(L.usage_path("t-auth", "s1-live")) or b"").decode().splitlines()
    assert len(lines) == 5
    assert len((tmp_path / "journal.usage.jsonl").read_text().splitlines()) == 5


# --------------------------------------------------------------------------
# Budget: partial completion, never over the cap
# --------------------------------------------------------------------------


def test_insufficient_budget_stops_cleanly_with_partial_coverage(tmp_path: Path, a: GitLedgerStore) -> None:
    publish(a, auth_bytes(cap="0.016"))
    gov = governor(a, tmp_path)
    gov.claim(binding())
    gov.set_units(units())
    done = run_all(gov)
    assert done == ["c1", "c2", "c3"]
    assert gov.halted and gov.halted.startswith("budget")
    assert gov.finish(done, ["c4"], []) == "partial"
    state = state_of(a)
    assert state["operations"]["s1-live"]["cases_not_run"] == ["c4"]
    assert L.committed_nanos(state) == 3 * CALL_COST <= 16_000_000
    assert a.view().lock() is None


@pytest.mark.parametrize("cap_nanos, expected_calls", [(FIRST_WORST, 1), (FIRST_WORST - 1, 0)])
def test_the_first_reservation_boundary_is_exact(
    tmp_path: Path, a: GitLedgerStore, cap_nanos: int, expected_calls: int
) -> None:
    cap = str(Decimal(cap_nanos) / Decimal(L.NANOS_PER_USD))
    publish(a, auth_bytes(cap=cap, ops=[_op("s1-live", cases=["c1"])]))
    gov = governor(a, tmp_path)
    gov.claim(binding(("c1",)))
    gov.set_units(units(("c1",)))
    sent: list[str] = []
    run_all(gov, ("c1",), sent)
    assert len(sent) == expected_calls


def test_expiry_during_execution_stops_at_the_next_unit(tmp_path: Path, a: GitLedgerStore) -> None:
    publish(a, auth_bytes())
    clock = Clock()
    gov = governor(a, tmp_path, clock=clock)
    gov.claim(binding())
    gov.set_units(units())
    gov.begin_unit("c1")
    gov.before_call(BOUND)
    gov.after_call(USAGE)
    clock.now = T0 + timedelta(days=1, hours=1)
    with pytest.raises(GovernanceStop, match="expired"):
        gov.begin_unit("c2")
    assert gov.finish(["c1"], ["c2", "c3", "c4"], []) == "partial"
    assert L.committed_nanos(state_of(a)) == CALL_COST


# --------------------------------------------------------------------------
# Crashes and unknown outcomes: reservations are kept, never zeroed
# --------------------------------------------------------------------------


def test_crash_after_reservation_before_sending_keeps_lock_and_reservation(
    tmp_path: Path, a: GitLedgerStore, b: GitLedgerStore
) -> None:
    publish(a, auth_bytes(ops=[_op("s1-live"), _op("s2-live", sample=2)]))
    gov = governor(a, tmp_path)
    gov.claim(binding())
    gov.set_units(units())
    gov.begin_unit("c1")
    del gov  # the container is gone; finish() never runs

    state = state_of(b)
    reserved = state["reservations"][0]["reserved_nanos"]
    assert state["reservations"][0]["status"] == "open"
    assert L.committed_nanos(state) == reserved
    with pytest.raises(L.AuthorizationError, match="locked"):
        governor(b, tmp_path, op="s2-live", name="b").claim(binding())


def test_crash_after_sending_before_usage_is_persisted_counts_the_full_reservation(
    tmp_path: Path, a: GitLedgerStore, b: GitLedgerStore
) -> None:
    publish(a, auth_bytes())
    gov = governor(a, tmp_path)
    gov.claim(binding())
    gov.set_units(units())
    gov.begin_unit("c1")
    gov.before_call(BOUND)  # the request goes out ... and the process dies
    del gov
    state = state_of(b)
    assert L.committed_nanos(state) == state["reservations"][0]["reserved_nanos"] >= FIRST_WORST


def test_an_unknown_outcome_holds_the_reservation_and_the_lock(
    tmp_path: Path, a: GitLedgerStore
) -> None:
    publish(a, auth_bytes(ops=[_op("s1-live"), _op("s2-live", sample=2)]))
    gov = governor(a, tmp_path)
    gov.claim(binding())
    gov.set_units(units())
    gov.begin_unit("c1")
    gov.before_call(BOUND)
    gov.on_unknown_outcome(TimeoutError("read timed out"), case_id="c1")
    with pytest.raises(GovernanceStop, match="unknown"):
        gov.begin_unit("c2")
    assert gov.finish([], ["c1", "c2", "c3", "c4"], []) == "needs_reconciliation"

    state = state_of(a)
    res = state["reservations"][0]
    assert res["status"] == "held" and res["held_nanos"] == FIRST_WORST
    assert L.committed_nanos(state) == res["reserved_nanos"]
    assert state["operations"]["s1-live"]["status"] == "needs_reconciliation"
    assert a.view().lock() is not None
    with pytest.raises(L.AuthorizationError):
        governor(a, tmp_path, op="s2-live", name="next").claim(binding())


def test_failed_settlement_push_leaves_the_conservative_state_visible(
    tmp_path: Path, a: GitLedgerStore, remote: Path
) -> None:
    publish(a, auth_bytes())
    gov = governor(a, tmp_path)
    gov.claim(binding())
    gov.set_units(units())
    done = run_all(gov, ("c1", "c2"))
    away = tmp_path / "away.git"
    shutil.move(str(remote), str(away))
    assert gov.finish(done, ["c3", "c4"], []) == "needs_reconciliation"
    assert gov.settlement.startswith("pending")
    shutil.move(str(away), str(remote))

    state = state_of(a)
    assert state["reservations"][0]["status"] == "open"
    assert L.committed_nanos(state) == state["reservations"][0]["reserved_nanos"]
    assert a.view().lock() is not None


def test_manual_reconciliation_releases_the_lock_only_with_an_explicit_amount(
    tmp_path: Path, a: GitLedgerStore
) -> None:
    from argparse import Namespace

    from ask_christopher.ledger_cli import run_ledger

    publish(a, auth_bytes())
    gov = governor(a, tmp_path)
    gov.claim(binding())
    gov.set_units(units())
    gov.begin_unit("c1")
    gov.before_call(BOUND)
    gov.on_unknown_outcome(ConnectionError("reset"))
    gov.finish([], ["c1", "c2", "c3", "c4"], [])

    base = dict(ledger_remote="origin", ledger_command="reconcile", execution="t-auth",
                reservation="r0001", settle_usd=None, settle_at_reserved=False)
    assert run_ledger(Namespace(**base, evidence=""), a.repo) == 1  # no evidence, no change
    assert a.view().lock() is not None
    rc = run_ledger(Namespace(**{**base, "settle_usd": "0.0015"},
                              evidence="Console: one request, $0.0015"), a.repo)
    assert rc == 0
    state = state_of(a)
    assert L.committed_nanos(state) == CALL_COST
    assert state["operations"]["s1-live"]["status"] == "reconciled"
    assert a.view().lock() is None


def test_provider_billing_is_recorded_without_double_counting(tmp_path: Path, a: GitLedgerStore) -> None:
    from argparse import Namespace

    from ask_christopher.ledger_cli import run_ledger

    publish(a, auth_bytes())
    gov = governor(a, tmp_path)
    gov.claim(binding())
    gov.set_units(units())
    gov.finish(run_all(gov), [], [])
    ids = ",".join(r["id"] for r in state_of(a)["reservations"])
    args = Namespace(ledger_remote="origin", ledger_command="bill", execution="t-auth",
                     covers=ids, billed_usd="0.0061", source="Console usage export")
    assert run_ledger(args, a.repo) == 0
    assert L.committed_nanos(state_of(a)) == 6_100_000
    assert run_ledger(args, a.repo) == 1  # the same reservations cannot be billed twice
    assert L.committed_nanos(state_of(a)) == 6_100_000


def test_authorizations_are_append_only(tmp_path: Path, a: GitLedgerStore) -> None:
    from argparse import Namespace

    from ask_christopher.ledger_cli import run_ledger

    path = tmp_path / "auth.yaml"
    path.write_bytes(auth_bytes(expires="2099-01-01T00:00:00Z"))
    args = Namespace(ledger_remote="origin", ledger_command="authorize", file=str(path))
    assert run_ledger(args, a.repo) == 0
    assert run_ledger(args, a.repo) == 1


def test_an_authorization_edited_after_its_execution_began_is_refused(tmp_path: Path, a: GitLedgerStore) -> None:
    publish(a, auth_bytes(ops=[_op("s1-live"), _op("s2-live", sample=2)]))
    gov = governor(a, tmp_path)
    gov.claim(binding())
    gov.set_units(units())
    gov.finish(run_all(gov), [], [])
    raw = auth_bytes(cap="100.00", ops=[_op("s1-live"), _op("s2-live", sample=2)])
    a.transact(lambda view: {L.authorization_path("t-auth"): raw}, "tamper")
    with pytest.raises(L.AuthorizationError, match="changed"):
        governor(a, tmp_path, op="s2-live", name="2").claim(binding())


def test_the_ledger_holds_no_environment_values(
    tmp_path: Path, a: GitLedgerStore, monkeypatch: pytest.MonkeyPatch
) -> None:
    secret = "sk-ant-test-DO-NOT-LEAK-0123456789"
    monkeypatch.setenv("ANTHROPIC_API_KEY", secret)
    monkeypatch.setenv("ASK_EVAL_API_KEY", secret)
    publish(a, auth_bytes())
    gov = governor(a, tmp_path)
    gov.claim(binding())
    gov.set_units(units())
    gov.finish(run_all(gov), [], [])
    view = a.view()
    for path in view.list("ledger/"):
        content = view.read(path) or b""
        assert secret.encode() not in content, path
    assert secret not in (tmp_path / "journal.usage.jsonl").read_text()


@pytest.mark.parametrize(
    "name", ["ledger.py", "ledger_git.py", "governor.py", "ledger_cli.py"]
)
def test_new_console_producing_modules_are_pure_ascii(name: str) -> None:
    """Same invariant tests/test_repl.py holds for the runner: Windows consoles mangle the rest."""
    path = Path(__file__).resolve().parents[1] / "src" / "ask_christopher" / name
    text = path.read_text(encoding="utf-8")
    bad = [(i + 1, line) for i, line in enumerate(text.splitlines()) if not line.isascii()]
    assert not bad, bad[:3]


def test_a_failed_manual_reconciliation_push_changes_nothing(
    tmp_path: Path, a: GitLedgerStore, remote: Path
) -> None:
    from argparse import Namespace

    from ask_christopher.ledger_cli import run_ledger

    publish(a, auth_bytes())
    gov = governor(a, tmp_path)
    gov.claim(binding())
    gov.set_units(units())
    gov.begin_unit("c1")
    gov.before_call(BOUND)
    gov.on_unknown_outcome(ConnectionError("reset"))
    gov.finish([], ["c1", "c2", "c3", "c4"], [])
    before = state_of(a)

    away = tmp_path / "away.git"
    shutil.move(str(remote), str(away))
    args = Namespace(ledger_remote="origin", ledger_command="reconcile", execution="t-auth",
                     reservation="r0001", settle_usd="0", settle_at_reserved=False,
                     evidence="operator believes nothing was billed")
    assert run_ledger(args, a.repo) == 1
    shutil.move(str(away), str(remote))
    assert state_of(a) == before
    assert a.view().lock() is not None


def test_request_ids_stay_in_the_local_journal_not_the_public_ledger(
    tmp_path: Path, a: GitLedgerStore
) -> None:
    publish(a, auth_bytes())
    gov = governor(a, tmp_path)
    gov.claim(binding())
    gov.set_units(units())
    gov.finish(run_all(gov), [], [])
    public = (a.view().read(L.usage_path("t-auth", "s1-live")) or b"").decode()
    assert public.count("\n") == 4
    assert "req_test" not in public and "request_id" not in public
    assert "req_test" in (tmp_path / "journal.usage.jsonl").read_text()


def test_exception_text_never_reaches_the_ledger(tmp_path: Path, a: GitLedgerStore) -> None:
    publish(a, auth_bytes())
    gov = governor(a, tmp_path)
    gov.claim(binding())
    gov.set_units(units())
    gov.begin_unit("c1")
    gov.before_call(BOUND)
    gov.on_unknown_outcome(ConnectionError("proxy https://user:hunter2@internal.example/x"))
    gov.finish([], ["c1", "c2", "c3", "c4"], [])
    view = a.view()
    for path in view.list("ledger/"):
        content = (view.read(path) or b"").decode()
        assert "hunter2" not in content and "internal.example" not in content, path
    assert state_of(a)["reservations"][0]["held_reason"] == "unknown_billing_outcome"


@pytest.mark.parametrize(
    "reference",
    ["", "x" * 161, "line one\nline two: pasted conversation"],
)
def test_public_free_text_must_be_a_short_single_line_reference(reference: str) -> None:
    with pytest.raises(L.AuthorizationError):
        L.parse_authorization(auth_bytes(approval_reference=reference))


def test_local_usage_journals_are_ignored_by_git() -> None:
    root = Path(__file__).resolve().parents[1]
    proc = subprocess.run(
        ["git", "check-ignore", "-q", "docs/evals/example-live.usage.jsonl"], cwd=root
    )
    assert proc.returncode == 0


# --------------------------------------------------------------------------
# Immediate halt enforcement (review correction): a halt stops the next
# request, mid-unit included. Accounting integrity outranks coverage.
# --------------------------------------------------------------------------

PANEL = [("c1", [BOUND, BOUND, BOUND]), ("c2", [BOUND, BOUND, BOUND])]


def _panel_governor(a: GitLedgerStore, tmp_path: Path, clock: Clock | None = None, **kw: Any) -> Governor:
    publish(a, auth_bytes(ops=[_op("s1-live", cases=["c1", "c2"])]))
    gov = Governor(a, "t-auth", "s1-live", tmp_path / "journal.usage.jsonl", clock=clock or Clock(), **kw)
    gov.claim(binding(("c1", "c2")))
    gov.set_units(PANEL)
    return gov


def test_unknown_outcome_on_the_first_lens_refuses_the_second(tmp_path: Path, a: GitLedgerStore) -> None:
    gov = _panel_governor(a, tmp_path)
    gov.begin_unit("c1")
    gov.before_call(BOUND)
    gov.on_unknown_outcome(TimeoutError("read timed out"))
    with pytest.raises(GovernanceStop, match=r"c1 interrupted after 1 request"):
        gov.before_call(BOUND)  # lens 2 is never sent
    with pytest.raises(GovernanceStop):
        gov.begin_unit("c2")
    journal = (tmp_path / "journal.usage.jsonl").read_text().splitlines()
    assert len(journal) == 1 and '"outcome":"unknown"' in journal[0]

    assert gov.finish([], ["c1", "c2"], []) == "needs_reconciliation"
    state = state_of(a)
    op = state["operations"]["s1-live"]
    assert op["status"] == "needs_reconciliation"
    assert op["units_interrupted"] == {"c1": 1}
    assert op["cases_not_run"] == ["c1", "c2"]
    assert a.view().lock() is not None


def test_held_unknown_spend_is_preserved_and_counted_once(tmp_path: Path, a: GitLedgerStore) -> None:
    gov = _panel_governor(a, tmp_path)
    gov.begin_unit("c1")
    gov.before_call(BOUND)
    gov.after_call(USAGE)
    gov.before_call(BOUND)
    gov.on_unknown_outcome(ConnectionError("reset"))
    # Both recorded and held spend come off what the reservation can still cover.
    assert gov._res_remaining() == gov.res_reserved - CALL_COST - OBSERVED_WORST
    gov.finish([], ["c1", "c2"], [])
    res = state_of(a)["reservations"][0]
    assert res["status"] == "held"
    assert res["consumed_nanos"] == CALL_COST
    assert res["held_nanos"] == OBSERVED_WORST  # the second call's bound, after observation
    # Counted through the reservation, not reservation + held + consumed.
    assert L.committed_nanos(state_of(a)) == res["reserved_nanos"]
    assert res["reserved_nanos"] >= res["consumed_nanos"] + res["held_nanos"]


def test_held_spend_beyond_the_reservation_is_still_counted() -> None:
    auth = L.parse_authorization(auth_bytes())
    state = L.new_execution(auth)
    L.start_operation(auth, state, "s1-live", "h", T0)
    rid = L.reserve(auth, state, "s1-live", "h", 40_000_000, T0)
    L.hold_reservation(state, rid, "h", 10_000_000, 15_000_000, 2, "unknown_billing_outcome", T0)
    assert L.committed_nanos(state) == 40_000_000
    state["reservations"][0].update(consumed_nanos=30_000_000, held_nanos=15_000_000)
    assert L.committed_nanos(state) == 45_000_000


def test_expiry_between_conversation_turns_stops_the_next_turn(tmp_path: Path, a: GitLedgerStore) -> None:
    clock = Clock()
    gov = _panel_governor(a, tmp_path, clock)
    gov.begin_unit("c1")
    gov.before_call(BOUND)
    gov.after_call(USAGE)
    clock.now = T0 + timedelta(days=1, minutes=1)  # expires_at was T0 + 1 day
    with pytest.raises(GovernanceStop, match="expired"):
        gov.before_call(BOUND)  # turn 2 is never sent
    assert gov.finish([], ["c1", "c2"], []) == "partial"
    state = state_of(a)
    assert state["operations"]["s1-live"]["units_interrupted"] == {"c1": 1}
    assert L.committed_nanos(state) == CALL_COST
    assert a.view().lock() is None


def test_checkpoint_failure_mid_unit_stops_before_the_next_request(
    tmp_path: Path, a: GitLedgerStore, remote: Path
) -> None:
    gov = _panel_governor(a, tmp_path, checkpoint_every=2)
    gov.begin_unit("c1")
    gov.before_call(BOUND)
    gov.after_call(USAGE)
    away = tmp_path / "away.git"
    shutil.move(str(remote), str(away))
    gov.before_call(BOUND)
    gov.after_call(USAGE)  # the checkpoint after call 2 cannot be pushed
    assert gov.halt_code == "checkpoint_failed"
    with pytest.raises(GovernanceStop, match="checkpoint"):
        gov.before_call(BOUND)
    shutil.move(str(away), str(remote))
    assert gov.finish([], ["c1", "c2"], []) == "partial"
    state = state_of(a)
    assert state["reservations"][0]["calls"] == 2
    assert L.committed_nanos(state) == 2 * CALL_COST
    assert state["operations"]["s1-live"]["units_interrupted"] == {"c1": 2}


def test_a_cost_above_its_bound_stops_before_the_next_request(tmp_path: Path, a: GitLedgerStore) -> None:
    gov = _panel_governor(a, tmp_path)
    gov.begin_unit("c1")
    gov.before_call(BOUND)
    runaway = dict(USAGE, output_tokens=1_000)  # 10x the bound's max_tokens
    gov.after_call(runaway)
    assert gov.halt_code == "estimate_exceeded"
    with pytest.raises(GovernanceStop):
        gov.before_call(BOUND)
    assert gov.finish([], ["c1", "c2"], []) == "partial"
    state = state_of(a)
    cost = L.call_cost_nanos("claude-opus-5", runaway)
    assert L.committed_nanos(state) == cost  # recorded at what it actually cost
    assert state["operations"]["s1-live"]["units_interrupted"] == {"c1": 1}
