"""Operator commands for the evaluation ledger: ``run_evals.py ledger ...``.

None of these sends anything to the model API. ``status`` and ``plan`` only
read. ``authorize``, ``reconcile``, ``release`` and ``bill`` write the shared
ledger branch, and exist for a person to run - or for a session to run only on
that person's explicit instruction in the same conversation.

Output is ASCII only: this is console-producing source (see tests/test_repl.py).
"""

from __future__ import annotations

import argparse
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

from ask_christopher.ledger import (
    LOCK_PATH,
    AuthorizationError,
    CallBound,
    LedgerError,
    authorization_path,
    available_nanos,
    committed_nanos,
    dump_yaml,
    execution_path,
    format_usd,
    parse_authorization,
    reconcile_reservation,
    record_billing,
    release_unstarted_operation,
    usd_to_nanos,
)
from ask_christopher.ledger_git import GitLedgerStore, LedgerView

__all__ = ["add_ledger_parser", "run_ledger"]


def _now() -> datetime:
    return datetime.now(timezone.utc)


def add_ledger_parser(sub: Any) -> None:
    ledger = sub.add_parser(
        "ledger", help="the shared evaluation spending ledger; sends nothing to the API"
    )
    ledger.add_argument("--ledger-remote", default="origin", help="git remote holding eval-ledger")
    lsub = ledger.add_subparsers(dest="ledger_command", required=True)

    lsub.add_parser("status", help="show the lock, executions, reservations and spend")

    auth = lsub.add_parser("authorize", help="publish an owner-approved authorization file")
    auth.add_argument("--file", required=True)

    plan = lsub.add_parser("plan", help="price an authorization file conservatively; offline")
    plan.add_argument("--file", required=True)
    plan.add_argument("--cases", help="path to cases.yaml (default: the suite)")

    rec = lsub.add_parser("reconcile", help="manually settle an open or held reservation")
    rec.add_argument("--execution", required=True)
    rec.add_argument("--reservation", required=True)
    amount = rec.add_mutually_exclusive_group(required=True)
    amount.add_argument("--settle-usd", help="the amount actually spent, e.g. from the Console")
    amount.add_argument(
        "--settle-at-reserved", action="store_true",
        help="settle at the full reserved amount when the true figure is unknown",
    )
    rec.add_argument("--evidence", required=True, help="what the figure is based on")

    rel = lsub.add_parser("release", help="release a lock whose operation reserved nothing")
    rel.add_argument("--execution", required=True)
    rel.add_argument("--operation", required=True)
    rel.add_argument("--evidence", required=True)

    bill = lsub.add_parser("bill", help="record a provider billing figure for settled reservations")
    bill.add_argument("--execution", required=True)
    bill.add_argument("--covers", required=True, help="comma-separated reservation ids")
    bill.add_argument("--billed-usd", required=True)
    bill.add_argument("--source", required=True, help="e.g. 'Anthropic Console, usage export 2026-12-01'")


def run_ledger(
    args: argparse.Namespace,
    repo: Path,
    *,
    plan_pricer: Callable[[Any, Path | None], list[tuple[str, int, int]]] | None = None,
) -> int:
    store = GitLedgerStore(repo=repo, remote=args.ledger_remote)
    try:
        if args.ledger_command == "status":
            return _status(store.view())
        if args.ledger_command == "plan":
            if plan_pricer is None:
                print("plan is unavailable in this context", file=sys.stderr)
                return 1
            return _plan(args, plan_pricer)
        if args.ledger_command == "authorize":
            return _authorize(store, Path(args.file))
        if args.ledger_command == "reconcile":
            return _reconcile(store, args)
        if args.ledger_command == "release":
            return _release(store, args)
        if args.ledger_command == "bill":
            return _bill(store, args)
    except LedgerError as exc:
        print(f"Ledger refused: {exc}", file=sys.stderr)
        return 1
    print(f"unknown ledger command {args.ledger_command!r}", file=sys.stderr)
    return 2


def _status(view: LedgerView) -> int:
    if view.tip is None:
        print("No eval-ledger branch yet. Nothing has been authorized or spent through it.")
        return 0
    lock = view.lock()
    if lock:
        print(f"LOCK held: {lock.get('execution')}/{lock.get('operation')} "
              f"since {lock.get('claimed_at')} (holder {lock.get('holder')})")
    else:
        print("LOCK: free")
    for path in sorted(view.list("ledger/authorizations/")):
        auth_id = Path(path).stem
        try:
            auth = view.authorization(auth_id)
        except LedgerError as exc:
            print(f"\n{auth_id}: unreadable authorization: {exc}")
            continue
        state = view.execution(auth_id)
        expired = " (expired)" if auth.expired(_now()) else ""
        print(f"\n{auth_id}{expired}")
        print(f"  cap {format_usd(auth.cap_nanos)}   expires {auth.expires_at.isoformat()}")
        if state is None:
            print("  not started; every operation pending")
            continue
        print(f"  committed {format_usd(committed_nanos(state))}   "
              f"available {format_usd(available_nanos(auth, state))}   "
              "(estimates from token usage, open/held reservations at full amount)")
        for op_id, entry in state["operations"].items():
            print(f"  op {op_id:24} {entry['status']}")
        for res in state["reservations"]:
            print(f"  {res['id']} {res['operation']:20} {res['status']:8} "
                  f"reserved {format_usd(res['reserved_nanos'])} "
                  f"consumed {format_usd(res['consumed_nanos'])} calls {res['calls']}")
        for bill in state["billing"]:
            print(f"  {bill['id']} billed {format_usd(bill['billed_nanos'])} "
                  f"covers {','.join(bill['covers'])} ({bill['source']})")
    return 0


def _plan(args: argparse.Namespace, pricer: Callable[[Any, Path | None], list[tuple[str, int, int]]]) -> int:
    auth = parse_authorization(Path(args.file).read_bytes())
    rows = pricer(auth, Path(args.cases) if args.cases else None)
    total_first = sum(r[1] for r in rows)
    total_obs = sum(r[2] for r in rows)
    print(f"Authorization {auth.auth_id}: cap {format_usd(auth.cap_nanos)}. Nothing is sent.\n")
    print("  operation                 conservative max   after prefix observed")
    for op_id, first, observed in rows:
        print(f"  {op_id:24} {format_usd(first):>18} {format_usd(observed):>23}")
    print(f"  {'TOTAL':24} {format_usd(total_first):>18} {format_usd(total_obs):>23}")
    print("\nConservative: every input token at the cache-write rate, output at max_tokens,")
    print("prefix bounded by its byte count until a call reports its token count.")
    if total_first > auth.cap_nanos:
        print(f"\nThe conservative maximum exceeds the cap. The run reserves in batches and")
        print("stops cleanly, recording incomplete coverage, if the cap is reached.")
    return 0


def _authorize(store: GitLedgerStore, path: Path) -> int:
    raw = path.read_bytes()
    auth = parse_authorization(raw)
    if auth.expired(_now()):
        raise AuthorizationError("this authorization has already expired")

    def build(view: LedgerView) -> dict[str, bytes | None]:
        if view.read(authorization_path(auth.auth_id)) is not None:
            raise AuthorizationError(
                f"{auth.auth_id} already exists; authorizations are append-only"
            )
        return {authorization_path(auth.auth_id): raw}

    store.transact(build, f"authorize {auth.auth_id}")
    print(f"Published {authorization_path(auth.auth_id)} (sha256 {auth.raw_sha256}).")
    print(f"Approved by: {auth.approved_by}. Cap {format_usd(auth.cap_nanos)}.")
    return 0


def _reconcile(store: GitLedgerStore, args: argparse.Namespace) -> int:
    def build(view: LedgerView) -> dict[str, bytes | None]:
        state = view.execution(args.execution)
        if state is None:
            raise LedgerError(f"no execution {args.execution}")
        res = next((r for r in state["reservations"] if r["id"] == args.reservation), None)
        if res is None:
            raise LedgerError(f"no reservation {args.reservation}")
        amount = (
            max(res["reserved_nanos"], res["consumed_nanos"])
            if args.settle_at_reserved else usd_to_nanos(args.settle_usd)
        )
        reconcile_reservation(state, args.reservation, amount, args.evidence, _now())
        changes: dict[str, bytes | None] = {execution_path(args.execution): dump_yaml(state)}
        lock = view.lock()
        op_entry = state["operations"][res["operation"]]
        if (
            lock and lock.get("execution") == args.execution
            and lock.get("operation") == res["operation"]
            and op_entry["status"] == "reconciled"
        ):
            changes[LOCK_PATH] = None
        return changes

    store.transact(build, f"reconcile {args.execution}/{args.reservation}")
    print(f"Reconciled {args.execution}/{args.reservation}.")
    return _status(store.view())


def _release(store: GitLedgerStore, args: argparse.Namespace) -> int:
    def build(view: LedgerView) -> dict[str, bytes | None]:
        lock = view.lock()
        if not lock or lock.get("execution") != args.execution or lock.get("operation") != args.operation:
            raise LedgerError("the lock is not held by that operation")
        state = view.execution(args.execution)
        if state is None:
            raise LedgerError(f"no execution {args.execution}")
        release_unstarted_operation(
            state, args.operation, lock["holder"], f"manual: {args.evidence}", _now()
        )
        return {execution_path(args.execution): dump_yaml(state), LOCK_PATH: None}

    store.transact(build, f"release {args.execution}/{args.operation}")
    print(f"Released {args.execution}/{args.operation}; it reserved nothing and is pending again.")
    return 0


def _bill(store: GitLedgerStore, args: argparse.Namespace) -> int:
    covers = [c.strip() for c in args.covers.split(",") if c.strip()]

    def build(view: LedgerView) -> dict[str, bytes | None]:
        state = view.execution(args.execution)
        if state is None:
            raise LedgerError(f"no execution {args.execution}")
        record_billing(state, covers, usd_to_nanos(args.billed_usd), args.source, _now())
        return {execution_path(args.execution): dump_yaml(state)}

    store.transact(build, f"bill {args.execution}")
    print(f"Recorded billing for {','.join(covers)}; it replaces their estimates.")
    return 0


def price_authorization(
    auth: Any,
    cases: tuple[Any, ...],
    prefix_bytes: int,
    judge_prefix_bytes: int,
    judge_brief_bytes: Callable[[Any, Any], int],
    observed_prefix: int,
    observed_judge_prefix: int,
) -> list[tuple[str, int, int]]:
    """Conservative cost per operation, before and after the prefix is observed.

    ``judge_brief_bytes(case, lens)`` gives a judge request's non-system bytes
    with an empty response; the response itself is bounded by the source
    operation's ``max_tokens``.
    """
    from ask_christopher.judge import LENSES

    by_id = {c.id: c for c in cases}
    ops = {op.op_id: op for op in auth.operations}
    rows: list[tuple[str, int, int]] = []
    for op in auth.operations:
        bounds: list[tuple[CallBound, int]] = []
        for case_id in op.cases:
            case = by_id.get(case_id)
            if case is None:
                raise AuthorizationError(f"{op.op_id}: unknown case {case_id}")
            if op.mode == "live":
                bounds.append((CallBound(prefix_bytes, len(case.prompt.encode()), op.max_tokens), observed_prefix))
            elif op.mode == "converse":
                sent = 0
                for k, turn in enumerate(case.turns):
                    sent += len(turn.send.encode())
                    bounds.append((CallBound(prefix_bytes, sent + k * op.max_tokens, op.max_tokens), observed_prefix))
            else:
                source = ops[op.responses_from or ""]
                for lens in LENSES:
                    brief = judge_brief_bytes(case, lens) + source.max_tokens
                    bounds.append((CallBound(judge_prefix_bytes, brief, op.max_tokens), observed_judge_prefix))
        first = sum(b.worst_nanos(auth.model) for b, _ in bounds)
        after = sum(b.worst_nanos(auth.model, obs) for b, obs in bounds)
        rows.append((op.op_id, first, after))
    return rows
