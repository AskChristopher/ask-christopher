"""End-to-end offline tests of the governed runner: ``run_evals.py`` -> ledger.

The real command-line entry point runs against a fake ``anthropic`` module and a
temporary bare repository standing in for GitHub. No request leaves the process
and no credential is involved; the fake records every call it receives, so a
test can assert that nothing was sent as directly as that something was.
"""

from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
import types
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest
import yaml

from ask_christopher.ledger import (
    LOCK_PATH,
    authorization_path,
    committed_nanos,
    parse_authorization,
)
from ask_christopher.ledger_git import GitLedgerStore

ROOT = Path(__file__).resolve().parents[1]
COMMIT = "a" * 40

CASES_YAML = """
meta:
  version: 1
cases:
  - id: gov-one
    category: trap
    prompt: "Question number one?"
    tests: governance fixture
    requires: [Answers]
    prohibits: [Inventing]
    source: test fixture
    scoring: model_judged
  - id: gov-two
    category: trap
    prompt: "Question number two?"
    tests: governance fixture
    requires: [Answers]
    prohibits: [Inventing]
    source: test fixture
    scoring: model_judged
  - id: gov-six
    category: trap
    prompt: "Question number six?"
    tests: governance fixture
    requires: [Answers]
    prohibits: [Inventing]
    source: test fixture
    scoring: model_judged
  - id: gov-chat
    category: teaching
    multi_turn: true
    prompt: "Help me start a project."
    turns:
      - send: "Help me start a project."
        intent: opens
      - send: "It is a small search tool."
        intent: continues
    tests: governance fixture
    requires: [Coaches]
    prohibits: [Lecturing]
    source: test fixture
    scoring: human_review
"""
IDS = ["gov-one", "gov-two", "gov-six"]


def _runner() -> Any:
    spec = importlib.util.spec_from_file_location("run_evals", ROOT / "scripts" / "run_evals.py")
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


class FakeAPI:
    """Stands in for the anthropic package. Records, never sends."""

    def __init__(self, usage: dict[str, int] | None = None, fail_on_call: int | None = None) -> None:
        self.usage_on_call: dict[int, dict[str, int]] = {}
        self.calls: list[dict[str, Any]] = []
        self.clients = 0
        self.usage = usage or {"input_tokens": 100, "output_tokens": 50,
                               "cache_creation_input_tokens": 0, "cache_read_input_tokens": 0}
        self.fail_on_call = fail_on_call

    def module(self) -> types.ModuleType:
        api = self
        mod = types.ModuleType("anthropic")
        mod.__version__ = "0.0-test"  # type: ignore[attr-defined]

        class Messages:
            def create(self, **request: Any) -> Any:
                api.calls.append(request)
                if api.fail_on_call is not None and len(api.calls) == api.fail_on_call:
                    raise ConnectionError("connection reset mid-request")
                fmt = request.get("output_config", {}).get("format")
                text = (
                    json.dumps({"verdict": "pass", "reason": "fine", "findings": []})
                    if fmt else "A plain, grounded reply."
                )
                return SimpleNamespace(
                    content=[SimpleNamespace(type="text", text=text)],
                    usage=SimpleNamespace(**api.usage_on_call.get(len(api.calls), api.usage)),
                    stop_reason="end_turn",
                    model=request["model"],
                    _request_id=f"req_fake_{len(api.calls)}",
                )

        class Anthropic:
            def __init__(self, **_: Any) -> None:
                api.clients += 1
                self.api_key = "fake-key-for-tests"
                self.messages = Messages()

        mod.Anthropic = Anthropic  # type: ignore[attr-defined]
        return mod


@pytest.fixture
def env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> SimpleNamespace:
    remote = tmp_path / "remote.git"
    subprocess.run(["git", "init", "-q", "--bare", str(remote)], check=True)
    session = tmp_path / "session"
    session.mkdir()
    subprocess.run(["git", "init", "-q"], cwd=session, check=True)
    subprocess.run(["git", "remote", "add", "origin", str(remote)], cwd=session, check=True)
    store = GitLedgerStore(repo=session)

    cases = tmp_path / "cases.yaml"
    cases.write_text(CASES_YAML, encoding="utf-8")

    run_evals = _runner()
    monkeypatch.setattr(run_evals, "_ledger_store", lambda args: GitLedgerStore(repo=session))
    monkeypatch.setattr(run_evals, "_full_commit", lambda: COMMIT)
    monkeypatch.setattr(run_evals, "_tracked_tree_clean", lambda: True)
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)

    from ask_christopher.judge import build_judge_prompt
    from ask_christopher.prompt import build_system_prompt
    from ask_christopher.transcript import prompt_fingerprint

    import hashlib

    fingerprints = {
        "prompt_sha256": prompt_fingerprint(build_system_prompt()),
        "judge_prompt_sha256": hashlib.sha256(build_judge_prompt().to_bytes()).hexdigest(),
        "cases_sha256": hashlib.sha256(cases.read_bytes()).hexdigest(),
    }
    return SimpleNamespace(
        tmp=tmp_path, store=store, cases=cases, run=run_evals, fp=fingerprints,
        monkeypatch=monkeypatch,
    )


def authorize(env: SimpleNamespace, cap: str = "5.00", ops: list[dict] | None = None,
              auth_id: str = "t-e2e") -> None:
    doc = {
        "schema": 1, "auth_id": auth_id, "approved_by": "Test Owner",
        "approval_reference": "e2e fixture", "created_at": "2026-01-01T00:00:00Z",
        "expires_at": "2099-01-01T00:00:00Z", "candidate_commit": COMMIT,
        **env.fp, "model": "claude-opus-5", "cap_usd": cap,
        "operations": ops or [
            {"id": "s1-live", "mode": "live", "cases": IDS, "sample": 1,
             "effort": "low", "max_tokens": 2048},
            {"id": "s1-judge", "mode": "judge", "cases": IDS, "sample": 1,
             "effort": "high", "max_tokens": 8192, "responses_from": "s1-live"},
        ],
    }
    raw = yaml.safe_dump(doc, sort_keys=False).encode()
    parse_authorization(raw)
    env.store.transact(lambda view: {authorization_path(auth_id): raw}, "authorize")


def install(env: SimpleNamespace, api: FakeAPI) -> None:
    env.monkeypatch.setitem(sys.modules, "anthropic", api.module())


def live(env: SimpleNamespace, *extra: str, name: str = "live") -> int:
    return env.run.main([
        "--cases", str(env.cases), "live", "--confirm",
        "--authorization", "t-e2e", "--operation", "s1-live",
        "--out", str(env.tmp / f"{name}.json"),
        "--responses-out", str(env.tmp / f"{name}-responses.json"),
        *extra,
    ])


def state(env: SimpleNamespace) -> dict:
    return env.store.view().execution("t-e2e")


# --------------------------------------------------------------------------


def test_confirm_alone_is_not_an_authorization(env: SimpleNamespace) -> None:
    api = FakeAPI()
    install(env, api)
    rc = env.run.main(["--cases", str(env.cases), "live", "--confirm",
                       "--out", str(env.tmp / "x.json")])
    assert rc == 2
    assert api.clients == 0 and api.calls == []


def test_a_dry_run_needs_no_authorization_and_never_reads_the_ledger(env: SimpleNamespace) -> None:
    def forbidden(args: Any) -> Any:
        raise AssertionError("a priced-only run must not touch the ledger")

    env.monkeypatch.setattr(env.run, "_ledger_store", forbidden)
    api = FakeAPI()
    install(env, api)
    assert env.run.main(["--cases", str(env.cases), "live"]) == 0
    assert api.clients == 0


def test_live_then_judge_under_one_authorization(env: SimpleNamespace, capsys: Any) -> None:
    authorize(env)
    api = FakeAPI()
    install(env, api)

    assert live(env) == 0
    record = json.loads((env.tmp / "live.json").read_text())
    gov = record["provenance"]["governance"]
    assert gov["outcome"] == "completed" and gov["cases_not_run"] == []
    assert gov["billed_usd"] is None and "not billing" in gov["cost_basis"]
    journal = (env.tmp / "live.usage.jsonl").read_text().splitlines()
    assert len(journal) == 3 and len(api.calls) == 3

    rc = env.run.main([
        "--cases", str(env.cases), "judge", "--confirm",
        "--responses", str(env.tmp / "live-responses.json"),
        "--authorization", "t-e2e", "--operation", "s1-judge",
        "--out", str(env.tmp / "judge.json"),
    ])
    assert rc == 0
    assert len(api.calls) == 3 + 9
    judged = json.loads((env.tmp / "judge.json").read_text())
    assert judged["provenance"]["governance"]["outcome"] == "completed"

    s = state(env)
    assert s["operations"]["s1-live"]["status"] == "completed"
    assert s["operations"]["s1-judge"]["status"] == "completed"
    assert env.store.view().lock() is None
    # Exactly the recorded usage: 12 calls x (100 x 5,000 + 50 x 25,000) nanodollars.
    assert committed_nanos(s) == 12 * 1_750_000

    # Running the completed operation again is refused before any client exists.
    before = api.clients
    assert live(env, name="again") == 1
    assert api.clients == before + 1 and len(api.calls) == 12
    assert "already completed" in capsys.readouterr().err


def test_existing_artifacts_are_never_overwritten(env: SimpleNamespace) -> None:
    authorize(env)
    api = FakeAPI()
    install(env, api)
    for name in ("live-responses.md", "live.usage.jsonl", "live.json"):
        path = env.tmp / name
        path.write_text("historical\n")
        assert live(env) == 1
        assert path.read_text() == "historical\n"
        path.unlink()
    assert api.clients == 0
    assert env.store.view().lock() is None


def test_budget_exhaustion_records_a_partial_run_honestly(env: SimpleNamespace) -> None:
    run = env.run
    from ask_christopher.prompt import build_system_prompt

    cases = run.load_cases(env.cases)
    units = run._single_turn_bounds(cases, tuple(IDS), len(build_system_prompt().to_bytes()), 2048)
    first = units[0][1][0].worst_nanos("claude-opus-5")
    from decimal import Decimal

    cap = str(Decimal(first) / Decimal(10**9))
    authorize(env, cap=cap)
    api = FakeAPI()  # reports no cache use, so the bound never tightens
    install(env, api)

    assert live(env) == 0
    assert len(api.calls) == 1
    record = json.loads((env.tmp / "live.json").read_text())
    gov = record["provenance"]["governance"]
    assert gov["outcome"] == "partial"
    assert gov["cases_not_run"] == ["gov-two", "gov-six"]
    reasons = {s["case_id"]: s["reason"] for s in record["selection"]["skipped"]}
    assert reasons["gov-two"] == reasons["gov-six"] == "governance_stop"
    s = state(env)
    assert s["operations"]["s1-live"]["status"] == "partial"
    assert committed_nanos(s) <= parse_authorization(
        env.store.view().read(authorization_path("t-e2e")) or b""
    ).cap_nanos


def test_an_unknown_request_outcome_holds_money_and_lock(env: SimpleNamespace) -> None:
    authorize(env)
    api = FakeAPI(fail_on_call=2)
    install(env, api)
    assert live(env) == 1
    assert len(api.calls) == 2  # nothing is retried or re-sent
    record = json.loads((env.tmp / "live.json").read_text())
    assert record["provenance"]["governance"]["outcome"] == "needs_reconciliation"
    s = state(env)
    res = s["reservations"][-1]
    assert res["status"] == "held" and res["held_nanos"] > 0
    assert s["operations"]["s1-live"]["status"] == "needs_reconciliation"
    assert env.store.view().read(LOCK_PATH) is not None
    journal = [json.loads(x) for x in (env.tmp / "live.usage.jsonl").read_text().splitlines()]
    assert [j["outcome"] for j in journal] == ["ok", "unknown"]


def test_a_mismatched_case_selection_is_refused_before_any_request(env: SimpleNamespace, capsys: Any) -> None:
    authorize(env)
    api = FakeAPI()
    install(env, api)
    assert live(env, "--only", "gov-one,gov-two") == 1
    assert api.calls == []
    assert "cases differ" in capsys.readouterr().err
    assert env.store.view().lock() is None


def test_no_secret_reaches_the_ledger_journal_or_record(env: SimpleNamespace) -> None:
    secret = "sk-ant-e2e-NEVER-WRITE-THIS"
    env.monkeypatch.setenv("ASK_EVAL_API_KEY", secret)
    env.monkeypatch.setenv("ANTHROPIC_API_KEY", secret)
    authorize(env)
    install(env, FakeAPI())
    assert live(env) == 0
    view = env.store.view()
    for path in view.list("ledger/"):
        assert secret.encode() not in (view.read(path) or b"")
    for name in ("live.json", "live-responses.json", "live.usage.jsonl"):
        assert secret not in (env.tmp / name).read_text()


def test_a_conversation_is_reserved_and_settled_as_one_unit(env: SimpleNamespace) -> None:
    authorize(env, ops=[{"id": "s1-chat", "mode": "converse", "cases": ["gov-chat"],
                         "sample": 1, "effort": "low", "max_tokens": 2048}])
    api = FakeAPI()
    install(env, api)
    rc = env.run.main([
        "--cases", str(env.cases), "converse", "--confirm",
        "--authorization", "t-e2e", "--operation", "s1-chat",
        "--out", str(env.tmp / "chat.json"),
        "--responses-out", str(env.tmp / "chat-responses.json"),
    ])
    assert rc == 0
    assert len(api.calls) == 2
    # Turn 2 replays turn 1: history grows, and the bound for it was larger.
    assert len(api.calls[1]["messages"]) == 3
    s = state(env)
    assert len(s["reservations"]) == 1 and s["reservations"][0]["calls"] == 2
    assert s["operations"]["s1-chat"]["status"] == "completed"


def _judge(env: SimpleNamespace) -> int:
    return env.run.main([
        "--cases", str(env.cases), "judge", "--confirm",
        "--responses", str(env.tmp / "live-responses.json"),
        "--authorization", "t-e2e", "--operation", "s1-judge",
        "--out", str(env.tmp / "judge.json"),
    ])


def test_unknown_outcome_on_the_first_judge_lens_sends_nothing_more(
    env: SimpleNamespace, capsys: Any
) -> None:
    authorize(env)
    api = FakeAPI()
    install(env, api)
    assert live(env) == 0
    api.fail_on_call = len(api.calls) + 1  # the very first judge lens
    assert _judge(env) == 1
    assert len(api.calls) == 3 + 1  # no second lens, no second case, nothing re-sent
    op = state(env)["operations"]["s1-judge"]
    assert op["status"] == "needs_reconciliation"
    assert op["units_interrupted"] == {"gov-one": 1}
    assert op["cases_not_run"] == IDS
    assert env.store.view().read(LOCK_PATH) is not None


def test_a_runaway_cost_mid_panel_stops_the_next_lens_and_reports_coverage(env: SimpleNamespace) -> None:
    authorize(env)
    api = FakeAPI()
    install(env, api)
    assert live(env) == 0
    # The first judge lens reports far more output than its 8,192-token bound allows.
    api.usage_on_call[len(api.calls) + 1] = {
        "input_tokens": 100, "output_tokens": 50_000,
        "cache_creation_input_tokens": 0, "cache_read_input_tokens": 0,
    }
    assert _judge(env) == 1
    assert len(api.calls) == 3 + 1
    op = state(env)["operations"]["s1-judge"]
    assert op["status"] == "partial"
    assert op["units_interrupted"] == {"gov-one": 1}
    assert op["cases_not_run"] == IDS
    assert env.store.view().read(LOCK_PATH) is None  # cost known: settled, not held


def test_a_conversation_halted_mid_way_is_reported_as_interrupted(env: SimpleNamespace) -> None:
    authorize(env, ops=[{"id": "s1-chat", "mode": "converse", "cases": ["gov-chat"],
                         "sample": 1, "effort": "low", "max_tokens": 2048}])
    api = FakeAPI()
    api.usage_on_call[1] = {"input_tokens": 100, "output_tokens": 9_000,
                            "cache_creation_input_tokens": 0, "cache_read_input_tokens": 0}
    install(env, api)
    rc = env.run.main([
        "--cases", str(env.cases), "converse", "--confirm",
        "--authorization", "t-e2e", "--operation", "s1-chat",
        "--out", str(env.tmp / "chat.json"),
        "--responses-out", str(env.tmp / "chat-responses.json"),
    ])
    assert rc == 1
    assert len(api.calls) == 1  # turn 2 refused
    op = state(env)["operations"]["s1-chat"]
    assert op["status"] == "partial"
    assert op["units_interrupted"] == {"gov-chat": 1}
    assert op["cases_not_run"] == ["gov-chat"]
    assert not (env.tmp / "chat.json").exists()  # nothing scored, so no record claims coverage
    journal = (env.tmp / "chat.usage.jsonl").read_text().splitlines()
    assert len(journal) == 1
