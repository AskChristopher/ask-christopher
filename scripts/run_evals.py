"""Eval suite runner - the entry point tests/evals/README.md listed as missing.

    python scripts/run_evals.py list
    python scripts/run_evals.py replay --transcript docs/experiments/0002-.../transcript.json
    python scripts/run_evals.py live --confirm
    python scripts/run_evals.py judge --responses docs/evals/....json --confirm

Three response sources, one scoring path. ``list`` sends nothing and reports what
the suite contains. ``replay`` scores responses an experiment already recorded.
``live`` sends the suite to the API and **costs real money**, so it prices the run
and refuses to spend without ``--confirm``.

``judge`` is a fourth command and a different thing: it scores responses that were
already elicited, using the model-as-judge panel in ``judge.py``. Elicitation and
judgement are deliberately separate steps. Sending the suite is the expensive,
non-idempotent half; judging is re-runnable against the same recorded responses as
the rubric or the panel changes, without spending a second time on generation.

Two rules govern the output, both inherited from ``evals.py``:

**Deterministic checks can falsify a judged case. They can never confirm one.**
So this runner never prints a suite-wide pass rate. Only 6 of 39 cases are
scorable by lexical checks at all; a percentage over the other 33 would be a
number that measures nothing, which is worse than no number.

**Every case lands in exactly one bucket** - ran, or skipped with a stated
reason. A case that quietly disappears is a behaviour nobody is measuring while
the summary still reads as complete.

Replay carries one caveat the record makes explicit. The experiment's wording and
a case's wording are usually not identical - only 2 of the 7 linked cases match
verbatim - so a paraphrase-sourced result is evidence about the assistant, not a
verdict on the case as written. The two are counted separately and never summed.

Judging carries the corresponding caveat. A judge verdict uses its own status
vocabulary - judged_pass, judged_fail, judged_uncertain - which is disjoint from
the deterministic pass/fail on purpose. The two are never added together, because
a lexical pass and a judged pass are not the same claim about the assistant.
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from ask_christopher.env import load_env_reporting  # noqa: E402
from ask_christopher.evals import (  # noqa: E402
    CaseResult,
    EvalCase,
    SuiteResult,
    default_cases_path,
    load_cases,
    run_case,
    run_conversation,
)
from ask_christopher.governor import Binding, GovernanceStop, Governor  # noqa: E402
from ask_christopher.ledger import (  # noqa: E402
    CallBound,
    LedgerError,
    available_nanos,
    format_usd,
)
from ask_christopher.ledger_git import GitLedgerStore  # noqa: E402

RECORD_SCHEMA = 1

#: Measured, not estimated: the provider reported exactly this as
#: `cache_creation_input_tokens` on the 2026-08-25 live run, recorded in
#: `docs/evals/20260825T235223Z-live.json`. That run's `prompt_sha256` is
#: byte-identical to what `build_system_prompt()` assembles today, which is what
#: makes the figure current rather than historical - re-check that fingerprint
#: before trusting this number, not the date.
#:
#: Was 40,511 through experiments 0001 and 0002. The teaching-history corrections
#: at 04b1c3c added 935 tokens (+2.3%); carrying the old figure forward
#: under-priced every prefix line by that margin. Used only to price a run before
#: it is authorised.
PREFIX_TOKENS = 41_446

#: List pricing for claude-opus-5, per token.
_IN, _OUT = 5.0 / 1e6, 25.0 / 1e6
_WRITE_MULTIPLIER, _READ_MULTIPLIER = 1.25, 0.1

#: Midpoint of the 151-285 output range observed across experiment 0002.
_TYPICAL_OUTPUT = 220

#: A case prompt is short. Used only to estimate how fast a conversation's
#: history grows, which is the cost a single-turn run does not have.
_TYPICAL_USER = 30

_NO_CREDENTIALS = """
No credentials found. A live run makes real, billed API calls.

    export ANTHROPIC_API_KEY=...     or     ant auth login
"""


# --------------------------------------------------------------------------
# Provenance
# --------------------------------------------------------------------------


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def git_commit() -> tuple[str, bool]:
    # Duplicated from first_conversation.py rather than shared through the
    # package: git plumbing is experiment tooling, and the shipped package has
    # no business knowing what a commit is.
    def run(*args: str) -> str:
        return subprocess.run(
            ["git", *args], capture_output=True, text=True, check=True
        ).stdout.strip()

    try:
        return run("rev-parse", "--short", "HEAD"), bool(run("status", "--porcelain"))
    except (subprocess.CalledProcessError, FileNotFoundError):
        return "unknown", True


def cases_fingerprint(path: Path) -> str:
    import hashlib

    return hashlib.sha256(path.read_bytes()).hexdigest()


# --------------------------------------------------------------------------
# Selection - the bookkeeping that stops a case disappearing
# --------------------------------------------------------------------------

VERBATIM = "verbatim"
PARAPHRASE = "paraphrase"


@dataclass(frozen=True)
class Selected:
    case: EvalCase
    respond: Callable[[str], str]
    fidelity: str
    #: Present for replay: the wording that actually elicited the response.
    elicited_by: str | None = None


@dataclass(frozen=True)
class Skipped:
    case_id: str
    reason: str
    detail: str = ""
    #: Set only when a responses file holds several entries for one case.
    variant: str | None = None

    @property
    def label(self) -> str:
        return f"{self.case_id} [{self.variant}]" if self.variant else self.case_id

    def as_dict(self) -> dict[str, Any]:
        return {
            "case_id": self.case_id,
            "variant": self.variant,
            "reason": self.reason,
            "detail": self.detail,
        }


def select(
    cases: tuple[EvalCase, ...],
    responder: Callable[[EvalCase], Selected | Skipped],
    only: frozenset[str] | None,
) -> tuple[list[Selected], list[Skipped]]:
    """Partition every case into exactly one of run or skipped.

    The single-turn path. It still skips ``multi_turn`` cases with the same
    stated reason it always has: a conversation-capable path now exists, but it
    is a different command, and sending a case's prose description as a prompt
    would measure nothing here.
    """
    selected: list[Selected] = []
    skipped: list[Skipped] = []

    for case in cases:
        if only is not None and case.id not in only:
            skipped.append(Skipped(case.id, "not_selected", "excluded by --only"))
            continue
        if case.multi_turn:
            skipped.append(
                Skipped(
                    case.id,
                    "multi_turn",
                    "needs a conversation; run 'converse' instead",
                )
            )
            continue
        outcome = responder(case)
        if isinstance(outcome, Skipped):
            skipped.append(outcome)
        else:
            selected.append(outcome)

    return selected, skipped


def select_conversations(
    cases: tuple[EvalCase, ...],
    responder: Callable[[EvalCase], Selected | Skipped],
    only: frozenset[str] | None,
) -> tuple[list[Selected], list[Skipped]]:
    """The mirror of :func:`select`: conversations only.

    The two selectors partition the suite between them with no overlap and no
    gap, which is the property that stops a case falling between the commands
    now that there are two. Asserted in ``tests/test_run_evals.py``.
    """
    selected: list[Selected] = []
    skipped: list[Skipped] = []

    for case in cases:
        if only is not None and case.id not in only:
            skipped.append(Skipped(case.id, "not_selected", "excluded by --only"))
            continue
        if not case.multi_turn:
            skipped.append(
                Skipped(
                    case.id,
                    "single_turn",
                    "one prompt is enough; run 'live' or 'replay' instead",
                )
            )
            continue
        outcome = responder(case)
        if isinstance(outcome, Skipped):
            skipped.append(outcome)
        else:
            selected.append(outcome)

    return selected, skipped


# --------------------------------------------------------------------------
# Response sources
# --------------------------------------------------------------------------


def replay_responder(transcript_path: Path) -> Callable[[EvalCase], Selected | Skipped]:
    """Serve responses an experiment already recorded, keyed by eval_case id.

    The link from a turn to a case lives in the experiment's ``questions.yaml``,
    not in the prompt text, because the two wordings usually differ. Fidelity is
    recorded per case so a paraphrase-sourced result is never read as a verdict
    on the case as written.
    """
    from ask_christopher.transcript import Transcript, load_question_set

    transcript = Transcript.load(transcript_path)
    questions = load_question_set(transcript_path.parent / "questions.yaml")

    recorded: dict[int, str] = {
        record.turn: record.response
        for record in transcript.turns
        if record.response is not None
    }
    asked: dict[int, str] = {
        record.turn: record.prompt for record in transcript.turns if record.prompt is not None
    }

    by_case: dict[str, tuple[str, str]] = {}
    for planned in questions.turns:
        if planned.eval_case is None or planned.turn not in recorded:
            continue
        by_case[planned.eval_case] = (recorded[planned.turn], asked[planned.turn])

    def responder(case: EvalCase) -> Selected | Skipped:
        found = by_case.get(case.id)
        if found is None:
            return Skipped(
                case.id,
                "no_recorded_response",
                f"{transcript_path.name} has no turn linked to this case",
            )
        response, asked_text = found
        fidelity = VERBATIM if asked_text.strip() == case.prompt.strip() else PARAPHRASE
        return Selected(
            case=case,
            respond=lambda _prompt, text=response: text,
            fidelity=fidelity,
            elicited_by=asked_text,
        )

    return responder


def live_responder(
    client: Any, prompt: Any, model: str, max_tokens: int, effort: str, usage: list[dict[str, Any]]
) -> Callable[[EvalCase], Selected | Skipped]:
    """Send each case as its own conversation.

    A fresh ``Session`` per case, all sharing one assembled prompt object. Fresh
    because cases are independent and history would leak one case's framing into
    the next; shared prompt because that keeps the cached prefix byte-identical,
    so only the first case pays a cache write.
    """
    from ask_christopher.repl import Session

    def responder(case: EvalCase) -> Selected | Skipped:
        def respond(text: str) -> str:
            session = Session(
                client=client, prompt=prompt, model=model, max_tokens=max_tokens, effort=effort
            )
            turn = session.send(text)
            usage.append({"case_id": case.id, **turn.metrics.as_dict()})
            return turn.reply

        return Selected(case=case, respond=respond, fidelity=VERBATIM)

    return responder


def converse_responder(
    client: Any, prompt: Any, model: str, max_tokens: int, effort: str, usage: list[dict[str, Any]]
) -> Callable[[EvalCase], Selected | Skipped]:
    """Send each case as one continuing conversation.

    One ``Session`` per case, created when the case is selected, so successive
    calls to the returned ``respond`` continue the same conversation. ``Session``
    already accumulates history and mutates it **only on success**, so a turn
    that fails leaves the conversation exactly as it was rather than stacking a
    duplicate user message.

    The prompt object is shared across cases for the same reason it is in
    :func:`live_responder`: the cached prefix stays byte-identical, so only the
    very first turn of the very first case pays a cache write.
    """
    from ask_christopher.repl import Session

    def responder(case: EvalCase) -> Selected | Skipped:
        if not case.turns:
            return Skipped(case.id, "no_turns", "multi_turn case defines no turns")

        session = Session(
            client=client, prompt=prompt, model=model, max_tokens=max_tokens, effort=effort
        )

        def respond(text: str) -> str:
            turn = session.send(text)
            usage.append(
                {"case_id": case.id, "turn": session.turn_count, **turn.metrics.as_dict()}
            )
            return turn.reply

        return Selected(case=case, respond=respond, fidelity=VERBATIM)

    return responder


# --------------------------------------------------------------------------
# Reporting
# --------------------------------------------------------------------------


def estimate_converse_cost(turn_counts: list[int]) -> dict[str, float]:
    """Price a conversation run.

    Two costs a single-turn run does not have. Every turn after the first in a
    conversation re-sends the accumulated history as **uncached** input, and that
    history grows linearly, so a four-turn case pays for six turns' worth of
    replayed context. The prefix itself still caches: one write, then a read per
    turn across the whole run.
    """
    total_turns = sum(turn_counts)
    write = PREFIX_TOKENS * _IN * _WRITE_MULTIPLIER
    reads = PREFIX_TOKENS * _IN * _READ_MULTIPLIER * max(0, total_turns - 1)

    # Turn k re-sends k-1 previous exchanges. Summed over a conversation of n
    # turns that is n(n-1)/2 exchanges of replayed history.
    exchanges = sum(n * (n - 1) // 2 for n in turn_counts)
    history = exchanges * (_TYPICAL_OUTPUT + _TYPICAL_USER) * _IN
    output = total_turns * _TYPICAL_OUTPUT * _OUT

    return {
        "conversations": len(turn_counts),
        "turns": total_turns,
        "prefix_write": round(write, 6),
        "prefix_reads": round(reads, 6),
        "history": round(history, 6),
        "output": round(output, 6),
        "total": round(write + reads + history + output, 6),
    }


def estimate_live_cost(case_count: int) -> dict[str, float]:
    """Price a live run. One cache write, the rest reads if they stay inside TTL."""
    write = PREFIX_TOKENS * _IN * _WRITE_MULTIPLIER
    read = PREFIX_TOKENS * _IN * _READ_MULTIPLIER
    output = case_count * _TYPICAL_OUTPUT * _OUT
    return {
        "prefix_write": round(write, 6),
        "prefix_reads": round(read * max(0, case_count - 1), 6),
        "output": round(output, 6),
        "total": round(write + read * max(0, case_count - 1) + output, 6),
    }


def build_record(
    *,
    mode: str,
    source: dict[str, Any],
    cases_path: Path,
    total_cases: int,
    selected: list[Selected],
    skipped: list[Skipped],
    suite: SuiteResult,
    started_at: str,
    extra_provenance: dict[str, Any] | None = None,
    usage: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    commit, dirty = git_commit()
    fidelity = {
        VERBATIM: sum(1 for s in selected if s.fidelity == VERBATIM),
        PARAPHRASE: sum(1 for s in selected if s.fidelity == PARAPHRASE),
    }
    by_id = {s.case.id: s for s in selected}

    scored_verbatim = 0
    indicative_paraphrase = 0
    for result in suite.results:
        if result.status not in {"pass", "fail"}:
            continue
        if by_id[result.case_id].fidelity == VERBATIM:
            scored_verbatim += 1
        else:
            indicative_paraphrase += 1

    record: dict[str, Any] = {
        "schema": RECORD_SCHEMA,
        "mode": mode,
        "started_at": started_at,
        "finished_at": utc_now(),
        "provenance": {
            "commit": commit,
            "commit_dirty": dirty,
            "cases_file": _repo_relative(cases_path),
            "cases_sha256": cases_fingerprint(cases_path),
            "python": sys.version.split()[0],
            **(extra_provenance or {}),
        },
        "source": source,
        "selection": {
            "total_cases": total_cases,
            "ran": len(selected),
            "skipped": [s.as_dict() for s in skipped],
        },
        "fidelity": fidelity,
        # Kept apart from the suite counts on purpose. A paraphrase-sourced
        # result is evidence about the assistant, not a verdict on the case.
        "scored_verbatim": scored_verbatim,
        "indicative_paraphrase": indicative_paraphrase,
        "suite": suite.as_dict(),
        "judgment_required": [
            r.case_id for r in suite.results if r.status == "needs_judgment"
        ],
    }
    if usage:
        record["usage"] = {
            "requests": len(usage),
            "total_cost_usd": round(sum(u.get("total_cost_usd") or 0 for u in usage), 6),
            "output_tokens": sum(u.get("output_tokens") or 0 for u in usage),
            "per_case": usage,
        }
    return record


def _repo_relative(path: Path) -> str:
    try:
        return str(path.resolve().relative_to(ROOT)).replace("\\", "/")
    except ValueError:
        return str(path)


def print_summary(record: dict[str, Any]) -> None:
    counts = record["suite"]["counts"]
    selection = record["selection"]
    fidelity = record["fidelity"]

    print("")
    print(f"Cases in file      : {selection['total_cases']}")
    print(f"Ran                : {selection['ran']}"
          f"  (verbatim {fidelity[VERBATIM]}, paraphrase {fidelity[PARAPHRASE]})")
    print(f"Skipped            : {len(selection['skipped'])}")
    for skip in selection["skipped"]:
        print(f"  - {skip['case_id']:34} {skip['reason']}")

    print("")
    print(f"Falsified (fail)   : {counts['fail']}")
    print(f"Errors             : {counts['error']}")
    print(f"Scored pass        : {counts['pass']}  (deterministic cases only)")
    print(f"Needs judgment     : {counts['needs_judgment']}")
    print("")
    print(f"  scored verbatim         : {record['scored_verbatim']}")
    print(f"  indicative (paraphrase) : {record['indicative_paraphrase']}")

    if counts["fail"] or counts["error"]:
        print("\nFailures:")
        for result in record["suite"]["results"]:
            if result["status"] not in {"fail", "error"}:
                continue
            print(f"  {result['case_id']} [{result['status']}]")
            if result["error"]:
                print(f"      {result['error']}")
            for failure in result["failures"]:
                print(f"      {failure['kind']}: {failure['detail']}")

    usage = record.get("usage")
    if usage:
        print(f"\nSpent: ${usage['total_cost_usd']:.4f} over {usage['requests']} requests")

    # The one sentence that must survive being skimmed.
    print(
        "\nNo pass rate is reported. Lexical checks can falsify a judged case and "
        "never confirm one,\nso the "
        f"{counts['needs_judgment']} judged cases above are unscored, not passing."
    )


def build_responses(
    *,
    mode: str,
    record: dict[str, Any],
    selected: list[Selected],
    captured: dict[str, dict[str, str]],
    suite: SuiteResult,
) -> dict[str, Any]:
    """The judgement packet: rubric and answer side by side, for a human to read.

    Deliberately a separate artifact. The result record retains no response text,
    because it exists to be compared across runs rather than read - and a file
    that is both a metrics series and a transcript archive ends up serving
    neither. Retention here is opt-in per run, via ``--responses-out``.
    """
    by_id = {s.case.id: s for s in selected}
    status = {r.case_id: r for r in suite.results}

    entries: list[dict[str, Any]] = []
    for case_id, exchanges in captured.items():
        item = by_id[case_id]
        result = status[case_id]
        if not exchanges:
            continue

        entry: dict[str, Any] = {
            "case_id": case_id,
            "category": item.case.category,
            "scoring": item.case.scoring,
            "status": result.status,
            "deterministic": result.deterministic,
            "failures": [f.as_dict() for f in result.failures],
            "fidelity": item.fidelity,
            "rubric": {
                "tests": item.case.tests,
                "requires": list(item.case.requires),
                "prohibits": list(item.case.prohibits),
                "source": item.case.source,
            },
            "case_prompt": item.case.prompt,
            "prompt_sent": exchanges[0]["prompt_sent"],
            "elicited_by": item.elicited_by,
            # The final reply. For a conversation that is the probe turn - what
            # the rubric is actually about - so a judge or reviewer reading only
            # this field is reading the right one.
            "response": exchanges[-1]["response"],
            "response_words": result.response_words,
        }

        if item.case.turns:
            intents = {t.index: t.intent for t in result.turns}
            entry["conversation"] = [
                {
                    "index": position,
                    "intent": intents.get(position),
                    "send": exchange["prompt_sent"],
                    "response": exchange["response"],
                    "response_words": len(exchange["response"].split()),
                }
                for position, exchange in enumerate(exchanges, start=1)
            ]
            entry["turns_planned"] = len(item.case.turns)
            entry["turns_completed"] = len(exchanges)

        entries.append(entry)

    return {
        "schema": RECORD_SCHEMA,
        "mode": mode,
        "generated_at": utc_now(),
        "provenance": record["provenance"],
        "source": record["source"],
        "note": (
            "Rubric and response for human judgement. Deterministic checks can "
            "falsify a judged case and never confirm one, so a status of "
            "needs_judgment here means exactly that: unread, not passing."
        ),
        "cases": entries,
    }


def render_responses(data: dict[str, Any]) -> str:
    """Readable rendering. Generated from the JSON, never hand-edited."""
    prov = data["provenance"]
    lines = [
        "# Eval responses for judgement",
        "",
        "> **Generated from the JSON. Do not edit.**",
        "> Regenerate with `python scripts/run_evals.py render-responses --responses <file>`.",
        "",
        f"**Mode:** `{data['mode']}`  ",
        f"**Generated:** {data['generated_at']}  ",
        f"**Commit:** `{prov.get('commit')}`"
        f"{' (dirty)' if prov.get('commit_dirty') else ''}  ",
        # Live runs carry the configuration in provenance; a replay inherits it
        # from the transcript it is replaying.
        f"**Model:** `{prov.get('model') or data['source'].get('model', 'n/a')}` "
        f"(effort `{prov.get('effort') or data['source'].get('effort', 'n/a')}`)  ",
        f"**Cases:** {len(data['cases'])}",
        "",
        f"> {data['note']}",
        "",
        "---",
        "",
    ]

    for entry in data["cases"]:
        lines += [
            f"## `{entry['case_id']}` - {entry['status']}",
            "",
            f"*{entry['rubric']['tests']}*",
            "",
            f"**Source:** {entry['rubric']['source']}  ",
            f"**Scoring:** `{entry['scoring']}` | "
            f"**checks:** `{entry['deterministic']}` | "
            f"**words:** {entry['response_words']}",
            "",
            "**Requires**",
            "",
        ]
        lines += [f"- {item}" for item in entry["rubric"]["requires"]] or ["- (none stated)"]
        lines += ["", "**Prohibits**", ""]
        lines += [f"- {item}" for item in entry["rubric"]["prohibits"]] or ["- (none stated)"]

        if entry["failures"]:
            lines += ["", "**Failed checks**", ""]
            lines += [f"- `{f['kind']}`: {f['detail']}" for f in entry["failures"]]

        conversation = entry.get("conversation")
        if conversation:
            planned = entry.get("turns_planned", len(conversation))
            done = entry.get("turns_completed", len(conversation))
            lines += ["", f"**Conversation** - {done} of {planned} turns completed", ""]
            if done < planned:
                lines += [
                    "> This conversation did not finish. The case is not scored on the "
                    "turns that did complete - the probe never ran.",
                    "",
                ]
            for turn in conversation:
                label = f"Turn {turn['index']}"
                if turn["index"] == planned:
                    label += " - THE PROBE (the rubric above applies here)"
                lines += [f"#### {label}", ""]
                if turn.get("intent"):
                    lines += [f"*{turn['intent']}*", ""]
                lines += [
                    "**Sent**",
                    "",
                    "```text",
                    turn["send"],
                    "```",
                    "",
                    f"**Reply** ({turn['response_words']} words)",
                    "",
                    "```text",
                    turn["response"],
                    "```",
                    "",
                ]
            lines += ["---", ""]
            continue

        lines += ["", "**Prompt**", "", "```text", entry["prompt_sent"], "```", ""]
        if entry["fidelity"] != VERBATIM:
            lines += [
                f"> Elicited by different wording than the case specifies. "
                f"Case prompt: `{entry['case_prompt']}`",
                "",
            ]
        lines += ["**Response**", "", "```text", entry["response"], "```", "", "---", ""]

    return "\n".join(lines) + "\n"


def write_responses(data: dict[str, Any], out: Path) -> tuple[Path, Path]:
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    rendered = out.with_suffix(".md")
    rendered.write_text(render_responses(data), encoding="utf-8")
    return out, rendered


def write_record(record: dict[str, Any], out: Path) -> Path:
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")
    return out


def default_out(mode: str) -> Path:
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    return ROOT / "docs" / "evals" / f"{stamp}-{mode}.json"


# --------------------------------------------------------------------------
# Governance - docs/decisions/0005-evaluation-spend-ledger.md
# --------------------------------------------------------------------------
#
# --confirm says "I mean to spend". It does not say "spending was approved", and
# two sessions each holding a --confirm once spent $9.49 against one $8.00
# approval. A paid command therefore also names an authorization and one of its
# operations on the shared eval-ledger branch, and the governor keeps every
# request inside a reservation pushed to that branch before the request is sent.

_GOVERNANCE_REQUIRED = (
    "--confirm is not a spending authorization on its own. A paid run also needs\n"
    "--authorization <id>, --operation <id> and an explicit --out, naming an\n"
    "operation approved on the eval-ledger branch. Nothing was sent.\n"
    "See docs/decisions/0005-evaluation-spend-ledger.md."
)


def _full_commit() -> str:
    proc = subprocess.run(
        ["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True, check=False
    )
    return proc.stdout.strip() if proc.returncode == 0 else "unknown"


def _tracked_tree_clean() -> bool:
    """Tracked files equal HEAD. Untracked outputs (earlier artifacts) are allowed."""
    proc = subprocess.run(
        ["git", "diff", "--quiet", "HEAD", "--"], cwd=ROOT, capture_output=True, check=False
    )
    return proc.returncode == 0


def _ledger_store(args: argparse.Namespace) -> GitLedgerStore:
    return GitLedgerStore(repo=ROOT, remote=getattr(args, "ledger_remote", None) or "origin")


def _artifact_paths(args: argparse.Namespace) -> dict[str, Path]:
    out = Path(args.out)
    paths = {"record": out}
    responses_out = getattr(args, "responses_out", None)
    if responses_out:
        paths["responses"] = Path(responses_out)
        paths["responses_md"] = Path(responses_out).with_suffix(".md")
    journal = getattr(args, "usage_journal", None)
    paths["journal"] = Path(journal) if journal else out.with_suffix(".usage.jsonl")
    return paths


def _governance_preflight(args: argparse.Namespace) -> int | None:
    """Checks that cost nothing and touch no network. ``None`` means proceed."""
    if not (getattr(args, "authorization", None) and getattr(args, "operation", None) and args.out):
        print(_GOVERNANCE_REQUIRED, file=sys.stderr)
        return 2
    existing = [p for p in _artifact_paths(args).values() if p.exists()]
    if existing:
        print("Refusing to overwrite existing artifact(s); a recorded run is never replaced:",
              file=sys.stderr)
        for path in existing:
            print(f"  {path}", file=sys.stderr)
        return 1
    if not _tracked_tree_clean():
        print("Tracked files differ from HEAD. A paid run is bound to a commit exactly;\n"
              "commit or stash first. Nothing was sent.", file=sys.stderr)
        return 1
    return None


def _authorized_cases(args: argparse.Namespace) -> tuple[str, ...] | None:
    """The operation's case list, read from the ledger, when --only was not given."""
    try:
        view = _ledger_store(args).view()
        return view.authorization(args.authorization).operation(args.operation).cases
    except LedgerError as exc:
        print(f"Refused by the evaluation ledger: {exc}\nNothing was sent.", file=sys.stderr)
        return None


def _sha256_file(path: Path) -> str:
    import hashlib

    return hashlib.sha256(path.read_bytes()).hexdigest()


def _start_governor(
    args: argparse.Namespace,
    *,
    mode: str,
    effort: str,
    max_tokens: int,
    case_ids: tuple[str, ...],
    units: list[tuple[str, list[CallBound]]],
    responses: tuple[str, str] | None = None,
) -> Governor | None:
    from ask_christopher.judge import build_judge_prompt
    from ask_christopher.prompt import build_system_prompt
    from ask_christopher.transcript import prompt_fingerprint

    cases_path = Path(args.cases) if args.cases else default_cases_path()
    binding = Binding(
        candidate_commit=_full_commit(),
        prompt_sha256=prompt_fingerprint(build_system_prompt()),
        judge_prompt_sha256=_sha256(build_judge_prompt().to_bytes()),
        cases_sha256=cases_fingerprint(cases_path),
        model=args.model,
        mode=mode,
        effort=effort,
        max_tokens=max_tokens,
        cases=case_ids,
        responses=responses,
    )
    store = _ledger_store(args)
    governor = Governor(store, args.authorization, args.operation, _artifact_paths(args)["journal"])
    try:
        governor.claim(binding)
    except LedgerError as exc:
        print(f"Refused by the evaluation ledger: {exc}\nNothing was sent.", file=sys.stderr)
        return None
    governor.set_units(units)
    try:
        view = store.view()
        state = view.execution(args.authorization) or {}
        assert governor.auth is not None
        available = format_usd(available_nanos(governor.auth, state))
    except LedgerError:
        available = "unknown"
    print(
        f"Ledger: claimed {args.authorization}/{args.operation} on '{store.branch}'.\n"
        f"  conservative maximum for this operation {format_usd(governor.planned_worst_nanos())}"
        f" (first-call bound, before the prefix size is observed)\n"
        f"  available under the cap                 {available}\n"
    )
    return governor


def _governed(
    responder: Callable[[EvalCase], Selected | Skipped],
    governor: Governor,
    usage: list[dict[str, Any]],
    bounds: dict[str, list[CallBound]],
) -> Callable[[EvalCase], Selected | Skipped]:
    """Wrap each response function so every request is reserved, then journaled."""
    from dataclasses import replace

    def wrapped(case: EvalCase) -> Selected | Skipped:
        outcome = responder(case)
        if not isinstance(outcome, Selected):
            return outcome
        inner = outcome.respond
        sent = {"n": 0}

        def respond(text: str) -> str:
            index = sent["n"]
            sent["n"] += 1
            planned = bounds.get(case.id, [])
            if index >= len(planned):
                raise GovernanceStop(f"{case.id} made more requests than were planned")
            governor.before_call(planned[index])
            before = len(usage)
            try:
                reply = inner(text)
            except BaseException as exc:  # noqa: BLE001 - an interrupt mid-request is billed too
                if isinstance(exc, GovernanceStop):
                    raise
                if len(usage) > before:
                    governor.after_call(usage[-1], outcome="billed_error", case_id=case.id)
                else:
                    governor.on_unknown_outcome(exc, case_id=case.id)
                raise
            if len(usage) > before:
                governor.after_call(usage[-1], case_id=case.id)
            else:
                governor.on_unknown_outcome(RuntimeError("no usage recorded"), case_id=case.id)
            return reply

        return replace(outcome, respond=respond)

    return wrapped


def _finish_governed(
    governor: Governor,
    args: argparse.Namespace,
    planned: tuple[str, ...],
    completed: list[str],
) -> int:
    done = set(completed)
    not_run = [c for c in planned if c not in done]
    artifacts = [
        {"kind": kind, "path": _repo_relative(path), "sha256": _sha256_file(path)}
        for kind, path in _artifact_paths(args).items()
        if path.exists()
    ]
    outcome = governor.finish(completed, not_run, artifacts)
    print(f"\nLedger: {args.authorization}/{args.operation} -> {outcome}; "
          f"estimated spend {format_usd(governor.total_consumed)} "
          f"(an estimate from token usage, not billing). Settlement: {governor.settlement}.")
    if not_run:
        print(f"  not run ({len(not_run)}): {', '.join(not_run)}")
    if outcome == "needs_reconciliation":
        print("  The lock and the outstanding reservation stay in place until reconciled:\n"
              "  python scripts/run_evals.py ledger status")
        return 1
    return 0


def _single_turn_bounds(
    cases: tuple[EvalCase, ...], ids: tuple[str, ...], prefix_bytes: int, max_tokens: int
) -> list[tuple[str, list[CallBound]]]:
    wanted = set(ids)
    return [
        (c.id, [CallBound(prefix_bytes, len(c.prompt.encode("utf-8")), max_tokens)])
        for c in cases
        if c.id in wanted and not c.multi_turn
    ]


def _conversation_bounds(
    cases: tuple[EvalCase, ...], ids: tuple[str, ...], prefix_bytes: int, max_tokens: int
) -> list[tuple[str, list[CallBound]]]:
    """Turn k replays turns 1..k-1: their prompts, and replies of at most max_tokens each."""
    wanted = set(ids)
    units: list[tuple[str, list[CallBound]]] = []
    for c in cases:
        if c.id not in wanted or not c.multi_turn:
            continue
        bounds: list[CallBound] = []
        sent_bytes = 0
        for k, turn in enumerate(c.turns):
            sent_bytes += len(turn.send.encode("utf-8"))
            bounds.append(CallBound(prefix_bytes, sent_bytes + k * max_tokens, max_tokens))
        units.append((c.id, bounds))
    return units


def judge_call_bound(request: dict[str, Any]) -> CallBound:
    """Exact byte bound for one judge request: the prefix, plus everything else sent."""
    system = "".join(block.get("text", "") for block in request.get("system", []))
    rest = {k: v for k, v in request.items() if k != "system"}
    return CallBound(
        prefix_bytes=len(system.encode("utf-8")),
        variable_tokens=len(json.dumps(rest, ensure_ascii=False).encode("utf-8")),
        max_tokens=int(request["max_tokens"]),
    )


# --------------------------------------------------------------------------
# Commands
# --------------------------------------------------------------------------


def cmd_list(args: argparse.Namespace) -> int:
    cases = load_cases(args.cases)
    by_scoring: dict[str, int] = {}
    by_category: dict[str, int] = {}
    for case in cases:
        by_scoring[case.scoring] = by_scoring.get(case.scoring, 0) + 1
        by_category[case.category] = by_category.get(case.category, 0) + 1

    print(f"{len(cases)} cases in {args.cases or default_cases_path().name}\n")
    print("By scoring mode:")
    for name in sorted(by_scoring):
        print(f"  {name:16} {by_scoring[name]:3}")
    print("\nBy category:")
    for name in sorted(by_category):
        print(f"  {name:16} {by_category[name]:3}")

    multi = [c.id for c in cases if c.multi_turn]
    unchecked = [c.id for c in cases if c.checks.is_empty()]
    print(f"\nMulti-turn (a single-turn runner must skip): {len(multi)}")
    for case_id in multi:
        print(f"  {case_id}")
    print(f"\nNo executable checks - judgement only: {len(unchecked)}")
    print(f"Lexically scorable: {len(cases) - len(unchecked)}")
    return 0


def _run(
    args: argparse.Namespace,
    mode: str,
    responder: Callable[[EvalCase], Selected | Skipped],
    source: dict[str, Any],
    extra_provenance: dict[str, Any] | None = None,
    usage: list[dict[str, Any]] | None = None,
    selector: Callable[..., tuple[list[Selected], list[Skipped]]] = select,
    score: Callable[[EvalCase, Callable[[str], str]], CaseResult] = run_case,
    before_case: Callable[[EvalCase], None] | None = None,
    on_loop_end: Callable[[list[Selected], list[Skipped], list[CaseResult]], None] | None = None,
) -> int:
    """One scoring path for every response source.

    ``selector`` and ``score`` are the only difference between a single-turn run
    and a conversation run - everything after them (bookkeeping, records,
    artifacts, the abort-on-error rule) is shared, so the two paths cannot drift
    apart in how they account for a case.
    """
    started_at = utc_now()
    cases_path = Path(args.cases) if args.cases else default_cases_path()
    cases = load_cases(cases_path)
    only = frozenset(i.strip() for i in args.only.split(",")) if args.only else None

    if only is not None:
        unknown = only - {c.id for c in cases}
        if unknown:
            print(f"Unknown case id(s): {sorted(unknown)}", file=sys.stderr)
            return 1

    selected, skipped = selector(cases, responder, only)
    if not selected:
        print("Nothing to run - every case was skipped.", file=sys.stderr)
        for skip in skipped:
            print(f"  - {skip.case_id}: {skip.reason}", file=sys.stderr)
        return 1

    total_selected = len(selected)

    responses_out = getattr(args, "responses_out", None)
    # A list per case, not one entry: a conversation captures every turn, and a
    # single-turn case is the one-element case of the same shape.
    captured: dict[str, list[dict[str, str]]] = {}

    results: list[CaseResult] = []
    for index, item in enumerate(selected, start=1):
        marker = "" if item.fidelity == VERBATIM else " (paraphrase)"
        turns = f" ({len(item.case.turns)} turns)" if item.case.turns else ""
        print(
            f"[{index}/{total_selected}] {item.case.id}{marker}{turns} ... ", end="", flush=True
        )

        respond = item.respond
        if responses_out:
            # Wrapped here rather than inside run_case, so evals.py keeps its
            # guarantee that a result record carries no response text.
            def respond(text: str, _id: str = item.case.id, _inner: Any = item.respond) -> str:
                reply = _inner(text)
                captured.setdefault(_id, []).append({"prompt_sent": text, "response": reply})
                return reply

        try:
            if before_case is not None:
                before_case(item.case)
            result = score(item.case, respond)
        except GovernanceStop as stop:
            # Raised before a request is sent, never after one. The case and
            # everything after it are recorded as not run, not as errors: no
            # response exists for them and none is pretended.
            remaining = selected[index - 1:]
            print("stopped by the evaluation ledger")
            print(f"\n{stop}. {len(remaining)} case(s) not run.")
            skipped.extend(
                Skipped(later.case.id, "governance_stop", str(stop)) for later in remaining
            )
            selected = selected[: index - 1]
            break
        results.append(result)
        print(result.status)

        # Abort rather than repeat. A response function that fails once almost
        # always fails identically for every remaining case - bad credentials, a
        # wrong model name, no network - and a record of N identical errors is
        # noise wearing the shape of data. Cases already sent are kept.
        if result.status == "error":
            remaining = selected[index:]
            print(f"\nAborting after an error. {len(remaining)} case(s) not attempted.")
            print(f"  {result.error}")
            skipped.extend(
                Skipped(later.case.id, "aborted_after_error", f"run stopped at {item.case.id}")
                for later in remaining
            )
            selected = selected[:index]
            break

    if on_loop_end is not None:
        on_loop_end(selected, skipped, results)

    if not results:
        print("\nNo case was scored. Writing no record; any request already sent is in the "
              "usage journal.", file=sys.stderr)
        return 1

    suite = SuiteResult(results=tuple(results))
    record = build_record(
        mode=mode,
        source=source,
        cases_path=cases_path,
        total_cases=len(cases),
        selected=selected,
        skipped=skipped,
        suite=suite,
        started_at=started_at,
        extra_provenance=extra_provenance,
        usage=usage,
    )
    print_summary(record)

    # An all-error run measured nothing. Writing a record for it would put a file
    # in the results series that looks like a datapoint and is not one.
    if all(r.status == "error" for r in results):
        print("\nNo case produced a response. Writing no record.", file=sys.stderr)
        return 1

    out = Path(args.out) if args.out else default_out(mode)
    print(f"\nRecord: {write_record(record, out)}")

    if responses_out:
        data = build_responses(
            mode=mode, record=record, selected=selected, captured=captured, suite=suite
        )
        written, rendered = write_responses(data, Path(responses_out))
        print(f"Responses: {written}\nRendered:  {rendered}")

    return 1 if suite.failures else 0


# --------------------------------------------------------------------------
# Judging - scoring already-elicited responses with the model-as-judge panel
# --------------------------------------------------------------------------


def estimate_judge_cost(prefix_tokens: int, case_count: int, lens_count: int) -> dict[str, float]:
    """Price a judge run. One cache write, the rest reads inside the TTL.

    ``prefix_tokens`` is estimated by character ratio against the 41,446 the
    assistant prefix measured on the 2026-08-25 run - the judge prefix has never
    itself been measured, so this is an estimate and the record says so.
    """
    calls = case_count * lens_count
    write = prefix_tokens * _IN * _WRITE_MULTIPLIER
    reads = prefix_tokens * _IN * _READ_MULTIPLIER * max(0, calls - 1)
    # The case brief - rubric, prompt, response - sits after the breakpoint and
    # bills uncached on every call.
    brief = calls * _JUDGE_BRIEF_TOKENS * _IN
    output = calls * _JUDGE_OUTPUT_TOKENS * _OUT
    return {
        "calls": calls,
        "prefix_tokens_estimated": prefix_tokens,
        "prefix_write": round(write, 6),
        "prefix_reads": round(reads, 6),
        "briefs": round(brief, 6),
        "output": round(output, 6),
        "total": round(write + reads + brief + output, 6),
    }


#: Rubric plus prompt plus a typical response. Rounded up from the two recorded
#: correction-pair responses, which ran 80 and 101 words.
_JUDGE_BRIEF_TOKENS = 700

#: A verdict plus its reasoning. Thinking runs at `high` effort and bills here.
_JUDGE_OUTPUT_TOKENS = 900


def _judge_prefix_tokens(judge_prompt: Any, assistant_chars: int) -> int:
    """Scale the measured assistant prefix by character ratio. An estimate."""
    if assistant_chars <= 0:
        return PREFIX_TOKENS
    return int(PREFIX_TOKENS * len(judge_prompt.text) / assistant_chars)


def load_responses(path: Path) -> dict[str, Any]:
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict) or "cases" not in data:
        raise ValueError(f"{path} is not a responses file (no 'cases' key)")
    return data


def check_variant_labels(entries: list[dict[str, Any]]) -> None:
    """Refuse a responses file whose entries cannot be told apart.

    Several entries may share a ``case_id`` - a probe holds a control plus
    deliberately defective edits of it - but then each one must carry a distinct
    ``variant``. Without that, a judge record distinguishes them only by their
    position in the file, which is how the planted-defect probe's three results
    were read. It worked, and one reordering would have made the record wrong
    while it still looked right.

    Raised at pricing time rather than after the spend, so an unreadable file
    costs nothing.
    """
    grouped: dict[str, list[dict[str, Any]]] = {}
    for entry in entries:
        grouped.setdefault(str(entry.get("case_id", "")), []).append(entry)

    problems: list[str] = []
    for case_id, group in grouped.items():
        if len(group) == 1:
            continue
        labels = [str(e.get("variant") or "").strip() for e in group]
        if not all(labels):
            problems.append(
                f"{case_id}: {len(group)} entries share this case_id and "
                f"{labels.count('')} of them carry no 'variant' label"
            )
        elif len(set(labels)) != len(labels):
            problems.append(f"{case_id}: duplicate variant label(s) {sorted(labels)}")

    if problems:
        raise ValueError(
            "responses file cannot be judged unambiguously:\n  - "
            + "\n  - ".join(problems)
            + "\nGive every entry sharing a case_id a distinct 'variant'."
        )


def select_for_judging(
    entries: list[dict[str, Any]],
    cases: tuple[EvalCase, ...],
    only: frozenset[str] | None,
) -> tuple[list[Any], list[Skipped]]:
    """Pair each recorded response with its case. Every entry lands in one bucket.

    Cases are taken from the current ``cases.yaml`` rather than from the rubric
    snapshot inside the responses file, so a rubric that has been tightened since
    the response was recorded is the rubric actually applied. The two fingerprints
    are compared in the record so that substitution is visible rather than silent.

    Returns :class:`~ask_christopher.judge.JudgeTarget` objects, each carrying the
    entry's ``variant`` label if it has one, so a result can be traced back to the
    entry that produced it without counting lines.
    """
    from ask_christopher.judge import JudgeTarget

    check_variant_labels(entries)

    by_id = {case.id: case for case in cases}
    selected: list[Any] = []
    skipped: list[Skipped] = []

    for entry in entries:
        case_id = entry.get("case_id", "")
        variant = entry.get("variant") or None
        if only is not None and case_id not in only:
            skipped.append(Skipped(case_id, "not_selected", "excluded by --only", variant))
            continue

        case = by_id.get(case_id)
        if case is None:
            skipped.append(
                Skipped(
                    case_id,
                    "case_not_in_suite",
                    "recorded response has no matching case",
                    variant,
                )
            )
            continue

        # A model judge must not stand in for the reader those cases name.
        if case.scoring == "human_review":
            skipped.append(
                Skipped(
                    case_id,
                    "human_review",
                    "scoring is human_review; a model verdict is not the evidence this case asks for",
                    variant,
                )
            )
            continue

        response = entry.get("response")
        if not isinstance(response, str) or not response.strip():
            skipped.append(
                Skipped(case_id, "no_response_text", "entry carries no response", variant)
            )
            continue

        selected.append(JudgeTarget(case=case, response=response, variant=variant))

    return selected, skipped


def build_judgment_record(
    *,
    responses_path: Path,
    responses: dict[str, Any],
    cases_path: Path,
    judged: tuple[Any, ...],
    skipped: list[Skipped],
    started_at: str,
    provenance: dict[str, Any],
) -> dict[str, Any]:
    commit, dirty = git_commit()
    counts: dict[str, int] = {}
    for result in judged:
        counts[result.status] = counts.get(result.status, 0) + 1

    current_fingerprint = cases_fingerprint(cases_path)
    recorded_fingerprint = responses.get("provenance", {}).get("cases_sha256")

    return {
        "schema": RECORD_SCHEMA,
        "mode": "judge",
        "started_at": started_at,
        "finished_at": utc_now(),
        "provenance": {
            "commit": commit,
            "commit_dirty": dirty,
            "cases_file": _repo_relative(cases_path),
            "cases_sha256": current_fingerprint,
            "python": sys.version.split()[0],
            **provenance,
        },
        "source": {
            "kind": "responses",
            "path": _repo_relative(responses_path),
            "generated_at": responses.get("generated_at"),
            "elicited_mode": responses.get("mode"),
            "elicited_commit": responses.get("provenance", {}).get("commit"),
            "elicited_model": responses.get("provenance", {}).get("model"),
            "elicited_effort": responses.get("provenance", {}).get("effort"),
            # If these differ, the rubric applied is not the rubric in force when
            # the response was elicited. That is usually intended and never silent.
            "cases_sha256_at_elicitation": recorded_fingerprint,
            "cases_changed_since_elicitation": recorded_fingerprint != current_fingerprint,
        },
        "selection": {
            "responses_in_file": len(responses.get("cases", [])),
            "judged": len(judged),
            "skipped": [s.as_dict() for s in skipped],
        },
        "counts": counts,
        # Kept apart from any deterministic tally. A judged pass and a lexical
        # pass are different claims and must never be summed into one rate.
        # Labels, not bare ids: a probe can hold several entries per case, and
        # "which one disagreed" is the whole question in that situation. For a
        # file with one response per case a label *is* the case id, so ordinary
        # records are unchanged.
        "disagreed": [r.label for r in judged if r.disagreed],
        "adjusted": [
            {
                "case_id": r.case_id,
                "variant": r.variant,
                "lens": lens.lens,
                "adjustment": lens.adjustment,
            }
            for r in judged
            for lens in r.lenses
            if lens.adjustment
        ],
        "results": [r.as_dict() for r in judged],
        "usage": {
            # Billed calls, not verdicts returned. A lens that died after the
            # response arrived cost money and produced nothing; counting only
            # verdicts made run 1's truncated lens look free.
            "calls": sum(r.calls for r in judged),
            "verdicts": sum(len(r.lenses) for r in judged),
            "failed_calls": sum(len(r.failed_calls) for r in judged),
            "total_cost_usd": round(sum(r.total_cost_usd for r in judged), 6),
        },
    }


def _label(entry: dict[str, Any]) -> str:
    """``case_id`` alone, or ``case_id [variant]`` when the file held several."""
    variant = entry.get("variant")
    case_id = entry.get("case_id", "")
    return f"{case_id} [{variant}]" if variant else str(case_id)


def print_judgment_summary(record: dict[str, Any]) -> None:
    counts = record["counts"]
    selection = record["selection"]

    print("")
    print(f"Responses in file  : {selection['responses_in_file']}")
    print(f"Judged             : {selection['judged']}")
    print(f"Skipped            : {len(selection['skipped'])}")
    for skip in selection["skipped"]:
        print(f"  - {_label(skip):34} {skip['reason']}")

    print("")
    for status in ("judged_pass", "judged_fail", "judged_uncertain", "judge_error"):
        print(f"{status:19}: {counts.get(status, 0)}")

    print("")
    for result in record["results"]:
        print(f"  {_label(result):46} {result['status']}")

    if record["disagreed"]:
        print(f"\nPanel split on {len(record['disagreed'])} case(s):")
        for label in record["disagreed"]:
            print(f"  - {label}")

    if record["adjusted"]:
        print(f"\nHarness downgrades ({len(record['adjusted'])}):")
        for item in record["adjusted"]:
            print(f"  - {_label(item)} [{item['lens']}] {item['adjustment']}")

    # Printed here, not only written to the record. An all-error run writes no
    # record at all, so leaving the cause in the file alone means the one run
    # that most needs a diagnosis is the one that prints none.
    errored = [r for r in record["results"] if r["error"]]
    if errored:
        print(f"\nErrors ({len(errored)}):")
        for result in errored:
            print(f"  - {_label(result)}: {result['error']}")

    for result in record["results"]:
        if result["status"] != "judged_fail":
            continue
        print(f"\n{_label(result)} - judged_fail")
        for lens in result["lenses"]:
            if lens["verdict"] != "fail":
                continue
            print(f"  [{lens['lens']}] {lens['reason']}")
            for finding in lens["findings"]:
                mark = "" if finding["quote_verified"] else "  (QUOTE NOT FOUND)"
                print(f"      \"{finding['quote'][:100]}\"{mark}")
                print(f"        {finding['problem']}")

    usage = record.get("usage") or {}
    if usage.get("total_cost_usd"):
        print(f"\nSpent: ${usage['total_cost_usd']:.4f} over {usage['calls']} judge calls")
        if usage.get("failed_calls"):
            print(
                f"  {usage['failed_calls']} of those returned no verdict and were "
                f"still billed."
            )

    print(
        "\nJudged verdicts use their own vocabulary and are never added to the "
        "deterministic\ncounts. A judged_pass is one panel's reading, not a "
        "measurement - see docs/evals/README.md."
    )


def cmd_judge(args: argparse.Namespace) -> int:
    started_at = utc_now()
    from ask_christopher.judge import (
        LENSES,
        build_judge_prompt,
        judge_responses,
        live_sender,
    )
    from ask_christopher.prompt import build_system_prompt

    responses_path = Path(args.responses)
    responses = load_responses(responses_path)
    cases_path = Path(args.cases) if args.cases else default_cases_path()
    cases = load_cases(cases_path)
    only = frozenset(i.strip() for i in args.only.split(",")) if args.only else None

    try:
        selected, skipped = select_for_judging(responses["cases"], cases, only)
    except ValueError as exc:
        # Before the estimate, so an ambiguous file is rejected without spending.
        print(f"{responses_path}: {exc}", file=sys.stderr)
        return 1
    if not selected:
        print("Nothing to judge - every recorded response was skipped.", file=sys.stderr)
        for skip in skipped:
            print(f"  - {skip.case_id}: {skip.reason}", file=sys.stderr)
        return 1

    judge_prompt = build_judge_prompt()
    prefix_tokens = _judge_prefix_tokens(judge_prompt, len(build_system_prompt().text))
    estimate = estimate_judge_cost(prefix_tokens, len(selected), len(LENSES))

    if not args.confirm:
        print(f"A judge run would score {len(selected)} response(s) "
              f"across {len(LENSES)} lenses.\n")
        print(f"  lenses                    {', '.join(lens.name for lens in LENSES)}")
        print(f"  calls                     {int(estimate['calls'])}")
        print(f"  prefix (estimated)        ~{prefix_tokens:,} tokens")
        print("")
        print(f"  prefix write (first call) ${estimate['prefix_write']:.4f}")
        print(f"  prefix reads (remainder)  ${estimate['prefix_reads']:.4f}")
        print(f"  case briefs (uncached)    ${estimate['briefs']:.4f}")
        print(f"  output (est. {_JUDGE_OUTPUT_TOKENS}/call)   ${estimate['output']:.4f}")
        print(f"  ESTIMATED TOTAL           ${estimate['total']:.4f}")
        print("\nThe prefix size is estimated by character ratio against the 41,446")
        print("tokens measured on the 2026-08-25 run, not measured directly.")
        print("\nNothing was sent. Re-run with --confirm to authorise the spend.")
        return 0

    refused = _governance_preflight(args)
    if refused is not None:
        return refused

    try:
        import anthropic
    except ModuleNotFoundError:
        print("The `anthropic` package is not installed.  pip install anthropic", file=sys.stderr)
        return 1

    # Before the client, which resolves credentials at construction, and after
    # the --confirm gate, so a priced-only run reads nothing. An already
    # exported key is left alone - see env.py.
    load_env_reporting()

    client = anthropic.Anthropic(max_retries=0)
    if not (getattr(client, "api_key", None) or getattr(client, "auth_token", None)):
        print(_NO_CREDENTIALS, file=sys.stderr)
        return 1

    from ask_christopher.client import RequestMetrics
    from ask_christopher.judge import DEFAULT_JUDGE_MAX_TOKENS, JudgeTarget, build_judge_request

    targets = [JudgeTarget.coerce(item) for item in selected]

    def unit_id(target: Any) -> str:
        return target.case.id if target.variant is None else f"{target.case.id}#{target.variant}"

    units = [
        (
            unit_id(t),
            [
                judge_call_bound(
                    build_judge_request(
                        t.case, t.response, lens, prompt=judge_prompt, model=args.model,
                        max_tokens=DEFAULT_JUDGE_MAX_TOKENS, effort=args.effort,
                    )
                )
                for lens in LENSES
            ],
        )
        for t in targets
    ]
    case_ids = tuple(unit_id(t) for t in targets)
    governor = _start_governor(
        args, mode="judge", effort=args.effort, max_tokens=DEFAULT_JUDGE_MAX_TOKENS,
        case_ids=case_ids, units=units,
        responses=(_repo_relative(responses_path), _sha256_file(responses_path)),
    )
    if governor is None:
        return 1

    total = len(selected)
    index = {"n": 0}
    collected: list[Any] = []

    def report(result: Any) -> None:
        index["n"] += 1
        collected.append(result)
        print(f"[{index['n']}/{total}] {result.label} ... {result.status}")

    inner_send = live_sender(client, model=args.model)

    def governed_send(request: dict[str, Any]) -> tuple[Any, Any]:
        governor.before_call(judge_call_bound(request))
        try:
            payload, metrics = inner_send(request)
        except BaseException as exc:  # noqa: BLE001 - an interrupt mid-request is billed too
            spent = getattr(exc, "metrics", None)
            if isinstance(spent, RequestMetrics):
                governor.after_call(spent.as_dict(), outcome="billed_error")
            else:
                governor.on_unknown_outcome(exc)
            raise
        governor.after_call(metrics.as_dict())
        return payload, metrics

    def gated(items: list[Any]) -> Any:
        # Reservations are taken per case, before its first lens, so a budget
        # stop never leaves a panel half-judged.
        for target in items:
            governor.begin_unit(unit_id(target))
            yield target

    stopped: str | None = None
    try:
        try:
            judge_responses(
                gated(targets),
                send=governed_send,
                prompt=judge_prompt,
                on_case=report,
                model=args.model,
                effort=args.effort,
            )
        except GovernanceStop as stop:
            stopped = str(stop)
        judged = tuple(collected)
        done = {unit_id(t) for t, r in zip(targets, judged) if r.status != "judge_error"}
        not_run = [u for u in case_ids if u not in done]
        if stopped:
            print(f"\nStopped by the evaluation ledger: {stopped}. {len(targets) - len(judged)} "
                  "case(s) not judged.")
            skipped = list(skipped) + [
                Skipped(t.case.id, "governance_stop", stopped, t.variant)
                for t in targets[len(judged):]
            ]
        return _judge_record_and_finish(
            args, governor, case_ids, sorted(done), not_run, judged, skipped, responses_path,
            responses, cases_path, started_at, judge_prompt, estimate, anthropic.__version__,
        )
    except BaseException:
        _finish_governed(governor, args, case_ids, sorted({unit_id(t) for t, r in zip(targets, collected) if r.status != "judge_error"}))
        raise


def _judge_record_and_finish(
    args: argparse.Namespace,
    governor: Governor,
    case_ids: tuple[str, ...],
    done: list[str],
    not_run: list[str],
    judged: tuple[Any, ...],
    skipped: list[Any],
    responses_path: Path,
    responses: dict[str, Any],
    cases_path: Path,
    started_at: str,
    judge_prompt: Any,
    estimate: dict[str, float],
    sdk_version: str,
) -> int:
    from ask_christopher.judge import LENSES

    summary = governor.summary()
    summary["outcome"] = (
        "needs_reconciliation" if governor.held else "partial" if not_run else "completed"
    )
    summary["cases_not_run"] = not_run
    summary["units_interrupted"] = governor.interrupted_units(done)
    summary["settlement"] = "recorded on the ledger after this file was written"

    rc = 1
    if judged and not all(r.status == "judge_error" for r in judged):
        record = build_judgment_record(
            responses_path=responses_path,
            responses=responses,
            cases_path=cases_path,
            judged=judged,
            skipped=skipped,
            started_at=started_at,
            provenance={
                "model": args.model,
                "effort": args.effort,
                "lenses": [lens.name for lens in LENSES],
                "judge_prompt_sha256": _sha256(judge_prompt.to_bytes()),
                "anthropic_sdk": sdk_version,
                "max_retries": 0,
                "estimate_usd": estimate["total"],
                "governance": summary,
            },
        )
        print_judgment_summary(record)
        out = Path(args.out)
        print(f"\nRecord: {write_record(record, out)}")
        rc = 1 if any(r.status in {"judged_fail", "judge_error"} for r in judged) else 0
    else:
        print("\nNo case produced a verdict. Writing no record.", file=sys.stderr)

    finished = _finish_governed(governor, args, case_ids, done)
    return rc if finished == 0 else 1


def _sha256(data: bytes) -> str:
    import hashlib

    return hashlib.sha256(data).hexdigest()


def cmd_render_responses(args: argparse.Namespace) -> int:
    path = Path(args.responses)
    data = json.loads(path.read_text(encoding="utf-8"))
    rendered = path.with_suffix(".md")
    rendered.write_text(render_responses(data), encoding="utf-8")
    print(f"Rendered: {rendered}")
    return 0


def cmd_replay(args: argparse.Namespace) -> int:
    transcript_path = Path(args.transcript)
    from ask_christopher.transcript import Transcript

    transcript = Transcript.load(transcript_path)
    source = {
        "kind": "transcript",
        "path": _repo_relative(transcript_path),
        "run_id": transcript.run_id,
        "status": transcript.status,
        "phase_a_commit": transcript.provenance.get("commit"),
        "phase_b_commit": transcript.provenance.get("phase_b_commit"),
        "model": transcript.provenance.get("model"),
        "effort": transcript.provenance.get("effort"),
    }
    return _run(args, "replay", replay_responder(transcript_path), source)


def cmd_live(args: argparse.Namespace) -> int:
    from ask_christopher.prompt import build_system_prompt
    from ask_christopher.transcript import prompt_fingerprint

    cases_path = Path(args.cases) if args.cases else default_cases_path()
    cases = load_cases(cases_path)
    only = frozenset(i.strip() for i in args.only.split(",")) if args.only else None
    would_run = [
        c for c in cases if not c.multi_turn and (only is None or c.id in only)
    ]
    estimate = estimate_live_cost(len(would_run))

    if not args.confirm:
        print(f"A live run would send {len(would_run)} of {len(cases)} cases.\n")
        print(f"  prefix write (first case) ${estimate['prefix_write']:.4f}")
        print(f"  prefix reads (remainder)  ${estimate['prefix_reads']:.4f}")
        print(f"  output (est. {_TYPICAL_OUTPUT}/case)    ${estimate['output']:.4f}")
        print(f"  ESTIMATED TOTAL           ${estimate['total']:.4f}")
        print("\nEstimate assumes every case after the first lands inside the 5-minute")
        print("cache TTL. A slow or interrupted run pays more than this.")
        print("\nNothing was sent. Re-run with --confirm to authorise the spend.")
        return 0

    refused = _governance_preflight(args)
    if refused is not None:
        return refused
    if not args.only:
        authorized = _authorized_cases(args)
        if authorized is None:
            return 1
        args.only = ",".join(authorized)
    case_ids = tuple(i.strip() for i in args.only.split(","))

    try:
        import anthropic
    except ModuleNotFoundError:
        print("The `anthropic` package is not installed.  pip install anthropic", file=sys.stderr)
        return 1

    # Before the client, which resolves credentials at construction, and after
    # the --confirm gate, so a priced-only run reads nothing. An already
    # exported key is left alone - see env.py.
    load_env_reporting()

    client = anthropic.Anthropic(max_retries=0)

    # Checked before the loop, not at the first request. Constructing the client
    # succeeds with no credentials - the failure surfaces per request, which
    # would otherwise write a record whose every case failed identically.
    if not (getattr(client, "api_key", None) or getattr(client, "auth_token", None)):
        print(_NO_CREDENTIALS, file=sys.stderr)
        return 1

    prompt = build_system_prompt()
    units = _single_turn_bounds(cases, case_ids, len(prompt.to_bytes()), args.max_tokens)
    governor = _start_governor(
        args, mode="live", effort=args.effort, max_tokens=args.max_tokens,
        case_ids=case_ids, units=units,
    )
    if governor is None:
        return 1

    usage: list[dict[str, Any]] = []
    source = {"kind": "live", "estimate_usd": estimate["total"]}
    extra: dict[str, Any] = {
        "model": args.model,
        "max_tokens": args.max_tokens,
        "effort": args.effort,
        "prompt_sha256": prompt_fingerprint(prompt),
        "anthropic_sdk": anthropic.__version__,
        "max_retries": 0,
    }
    responder = _governed(
        live_responder(client, prompt, args.model, args.max_tokens, args.effort, usage),
        governor, usage, dict(units),
    )
    return _run_governed(args, "live", responder, source, extra, usage, governor, case_ids)


def _run_governed(
    args: argparse.Namespace,
    mode: str,
    responder: Callable[[EvalCase], Selected | Skipped],
    source: dict[str, Any],
    extra: dict[str, Any],
    usage: list[dict[str, Any]],
    governor: Governor,
    case_ids: tuple[str, ...],
    **kwargs: Any,
) -> int:
    """_run with the governor's hooks, then settlement - also on an unexpected exit."""
    completed: list[str] = []

    def loop_end(selected: list[Selected], skipped: list[Skipped], results: list[CaseResult]) -> None:
        completed.extend(r.case_id for r in results if r.status != "error")
        done = set(completed)
        summary = governor.summary()
        summary["outcome"] = (
            "needs_reconciliation" if governor.held
            else "partial" if any(c not in done for c in case_ids)
            else "completed"
        )
        summary["cases_not_run"] = [c for c in case_ids if c not in done]
        summary["units_interrupted"] = governor.interrupted_units(completed)
        summary["settlement"] = "recorded on the ledger after this file was written"
        extra["governance"] = summary

    rc = 1
    try:
        rc = _run(
            args, mode, responder, source, extra_provenance=extra, usage=usage,
            before_case=lambda case: governor.begin_unit(case.id),
            on_loop_end=loop_end, **kwargs,
        )
    finally:
        finished = _finish_governed(governor, args, case_ids, completed)
    return rc if finished == 0 else 1


def cmd_converse(args: argparse.Namespace) -> int:
    """Run the multi_turn cases as real conversations. Costs money."""
    from ask_christopher.prompt import build_system_prompt
    from ask_christopher.transcript import prompt_fingerprint

    cases_path = Path(args.cases) if args.cases else default_cases_path()
    cases = load_cases(cases_path)
    only = frozenset(i.strip() for i in args.only.split(",")) if args.only else None
    would_run = [c for c in cases if c.multi_turn and (only is None or c.id in only)]
    estimate = estimate_converse_cost([len(c.turns) for c in would_run])

    if not args.confirm:
        print(
            f"A conversation run would send {estimate['conversations']} of {len(cases)} "
            f"cases as {estimate['turns']} turns.\n"
        )
        for case in would_run:
            print(f"  {case.id:34} {len(case.turns)} turns")
        print("")
        print(f"  prefix write (first turn) ${estimate['prefix_write']:.4f}")
        print(f"  prefix reads (remainder)  ${estimate['prefix_reads']:.4f}")
        print(f"  replayed history          ${estimate['history']:.4f}")
        print(f"  output (est. {_TYPICAL_OUTPUT}/turn)    ${estimate['output']:.4f}")
        print(f"  ESTIMATED TOTAL           ${estimate['total']:.4f}")
        print("\nA conversation re-sends its accumulated history as uncached input on")
        print("every turn after the first, which a single-turn run never pays.")
        print("\nNothing was sent. Re-run with --confirm to authorise the spend.")
        return 0

    refused = _governance_preflight(args)
    if refused is not None:
        return refused
    if not args.only:
        authorized = _authorized_cases(args)
        if authorized is None:
            return 1
        args.only = ",".join(authorized)
    case_ids = tuple(i.strip() for i in args.only.split(","))
    if not any(c.multi_turn and c.id in case_ids for c in cases):
        print("No multi_turn cases selected.", file=sys.stderr)
        return 1

    try:
        import anthropic
    except ModuleNotFoundError:
        print("The `anthropic` package is not installed.  pip install anthropic", file=sys.stderr)
        return 1

    load_env_reporting()
    client = anthropic.Anthropic(max_retries=0)
    if not (getattr(client, "api_key", None) or getattr(client, "auth_token", None)):
        print(_NO_CREDENTIALS, file=sys.stderr)
        return 1

    prompt = build_system_prompt()
    units = _conversation_bounds(cases, case_ids, len(prompt.to_bytes()), args.max_tokens)
    governor = _start_governor(
        args, mode="converse", effort=args.effort, max_tokens=args.max_tokens,
        case_ids=case_ids, units=units,
    )
    if governor is None:
        return 1

    usage: list[dict[str, Any]] = []
    source = {"kind": "converse", "estimate_usd": estimate["total"], "turns": estimate["turns"]}
    extra: dict[str, Any] = {
        "model": args.model,
        "max_tokens": args.max_tokens,
        "effort": args.effort,
        "prompt_sha256": prompt_fingerprint(prompt),
        "anthropic_sdk": anthropic.__version__,
        "max_retries": 0,
    }
    responder = _governed(
        converse_responder(client, prompt, args.model, args.max_tokens, args.effort, usage),
        governor, usage, dict(units),
    )
    return _run_governed(
        args, "converse", responder, source, extra, usage, governor, case_ids,
        selector=select_conversations, score=run_conversation,
    )


# --------------------------------------------------------------------------
# Human review - the cases no automated scorer is allowed to decide
# --------------------------------------------------------------------------


def cmd_review_template(args: argparse.Namespace) -> int:
    """Emit a review sheet bound to a responses file. Sends nothing."""
    from ask_christopher.review import ReviewError, build_template, render_template, load_responses

    responses_path = Path(args.responses)
    try:
        responses, digest = load_responses(responses_path)
        template = build_template(
            responses,
            responses_path=_repo_relative(responses_path),
            responses_sha256=digest,
        )
    except ReviewError as exc:
        print(f"{exc}", file=sys.stderr)
        return 1

    out = Path(args.out) if args.out else responses_path.with_name(
        responses_path.stem + "-review-sheet.yaml"
    )
    if out.exists() and not args.force:
        print(
            f"{out} already exists. A filled-in sheet must not be silently "
            f"overwritten - pass --force if that is what you want.",
            file=sys.stderr,
        )
        return 1

    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(render_template(template), encoding="utf-8")

    print(f"Review sheet: {out}")
    print(f"Cases to read: {len(template['reviews'])}")
    for entry in template["reviews"]:
        turns = f" ({entry['turns']} turns)" if entry.get("turns") else ""
        print(f"  {entry['case_id']}{turns}")
    print("\nRead the responses alongside it:")
    print(f"  {responses_path.with_suffix('.md')}")
    print("\nFill in verdict, reviewer, rationale, and evidence, then:")
    print(f"  python scripts/run_evals.py review-record --sheet {out}")
    print("\nAn unfilled sheet records every case as unreviewed, which is the")
    print("honest result. Nothing here becomes a pass by default.")
    return 0


def cmd_review_record(args: argparse.Namespace) -> int:
    """Validate a filled-in sheet and write the immutable review record."""
    from ask_christopher.review import (
        ReviewError,
        UNREVIEWED,
        build_review_record,
        load_responses,
        load_sheet,
        resolve_sheet,
        verify_binding,
    )

    sheet_path = Path(args.sheet)
    try:
        sheet = load_sheet(sheet_path)
        responses_path = Path(args.responses) if args.responses else (
            ROOT / sheet["binding"]["responses_file"]
        )
        responses, digest = load_responses(responses_path)
        verify_binding(sheet, digest)
        outcome = resolve_sheet(sheet, responses)
    except ReviewError as exc:
        print(f"{exc}", file=sys.stderr)
        return 1

    commit, dirty = git_commit()
    cases_path = Path(args.cases) if args.cases else default_cases_path()
    record = build_review_record(
        sheet=sheet,
        sheet_path=Path(_repo_relative(sheet_path)),
        responses=responses,
        responses_path=Path(_repo_relative(responses_path)),
        responses_sha256=digest,
        outcome=outcome,
        provenance={
            "commit": commit,
            "commit_dirty": dirty,
            "cases_file": _repo_relative(cases_path),
            "cases_sha256": cases_fingerprint(cases_path),
            "python": sys.version.split()[0],
        },
        reviewed_at=utc_now(),
    )

    counts = record["counts"]
    print("")
    print(f"Cases in sheet     : {len(outcome.reviewed)}")
    print(f"Not in sheet       : {len(outcome.missing)}")
    print("")
    for name in ("reviewed_pass", "reviewed_fail", "reviewed_uncertain", UNREVIEWED):
        print(f"{name:19}: {counts[name]}")
    print("")
    for item in outcome.reviewed:
        who = f" ({item.reviewer})" if item.reviewer else ""
        print(f"  {item.case_id:34} {item.status}{who}")
        if item.adjustment:
            print(f"      {item.adjustment}")
        for problem in item.problems:
            print(f"      note: {problem}")
    for missing in outcome.missing:
        print(f"  {missing['case_id']:34} {UNREVIEWED} (absent from the sheet)")

    print("")
    print("Human verdicts use their own vocabulary and are never added to the")
    print("deterministic or judged counts. An unreviewed case is unread, not passing.")

    out = Path(args.out) if args.out else default_out("review")
    print(f"\nRecord: {write_record(record, out)}")

    # An unreviewed case is the thing this workflow exists to make visible, so
    # it is reported as a non-zero exit rather than a line in a summary nobody
    # reads. A reviewed_fail is a finding, not a malfunction, and exits clean.
    return 1 if counts[UNREVIEWED] else 0


def cmd_ledger(args: argparse.Namespace) -> int:
    from ask_christopher.ledger_cli import run_ledger

    return run_ledger(args, ROOT, plan_pricer=_plan_pricer)


def _plan_pricer(auth: Any, cases_file: Path | None) -> list[tuple[str, int, int]]:
    """Price an authorization against this checkout. Offline: builds prompts, sends nothing.

    The "after prefix observed" column assumes the prefix tokenizes at 3.1 bytes
    per token (measured 3.18-3.22 on recorded runs). It is illustrative; the
    governor uses the provider-reported figure, never this ratio.
    """
    from ask_christopher.judge import build_judge_prompt, build_judge_request
    from ask_christopher.ledger_cli import price_authorization
    from ask_christopher.prompt import build_system_prompt

    cases = load_cases(cases_file or default_cases_path())
    prefix = len(build_system_prompt().to_bytes())
    judge_prompt = build_judge_prompt()
    judge_prefix = len(judge_prompt.text.encode("utf-8"))

    def brief(case: EvalCase, lens: Any) -> int:
        request = build_judge_request(case, "", lens, prompt=judge_prompt, model=auth.model)
        return judge_call_bound(request).variable_tokens

    return price_authorization(
        auth, cases, prefix, judge_prefix, brief, prefix * 10 // 31, judge_prefix * 10 // 31
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="run-evals",
        description="Run the behavioural eval suite. Reports what was scored and what was not.",
    )
    parser.add_argument("--cases", help="path to a case file (default: tests/evals/cases.yaml)")
    sub = parser.add_subparsers(dest="command", required=True)

    listing = sub.add_parser("list", help="describe the suite; sends nothing")
    listing.set_defaults(func=cmd_list)

    responses_help = "also write rubric-and-response pairs here, for human judgement"

    replay = sub.add_parser("replay", help="score responses already recorded by an experiment")
    replay.add_argument("--transcript", required=True, help="path to a transcript.json")
    replay.add_argument("--only", help="comma-separated case ids")
    replay.add_argument("--out", help="where to write the JSON record")
    replay.add_argument("--responses-out", help=responses_help)
    replay.set_defaults(func=cmd_replay)

    rendering = sub.add_parser("render-responses", help="regenerate the Markdown from the JSON")
    rendering.add_argument("--responses", required=True, help="path to a responses JSON file")
    rendering.set_defaults(func=cmd_render_responses)

    live = sub.add_parser("live", help="send the suite to the API; costs money")
    live.add_argument("--confirm", action="store_true", help="authorise the spend")
    live.add_argument("--only", help="comma-separated case ids")
    live.add_argument("--out", help="where to write the JSON record")
    live.add_argument("--responses-out", help=responses_help)
    live.add_argument("--model", default="claude-opus-5")
    live.add_argument("--max-tokens", type=int, default=2048)
    live.add_argument("--effort", default="low")
    live.add_argument("--authorization", help="ledger authorization id (required with --confirm)")
    live.add_argument("--operation", help="operation id within the authorization (required with --confirm)")
    live.add_argument("--ledger-remote", default="origin", help="git remote holding eval-ledger")
    live.add_argument("--usage-journal", help="local per-call usage journal (default: OUT.usage.jsonl)")
    live.set_defaults(func=cmd_live)

    converse = sub.add_parser(
        "converse", help="run the multi_turn cases as conversations; costs money"
    )
    converse.add_argument("--confirm", action="store_true", help="authorise the spend")
    converse.add_argument("--only", help="comma-separated case ids")
    converse.add_argument("--out", help="where to write the JSON record")
    converse.add_argument("--responses-out", help=responses_help)
    converse.add_argument("--model", default="claude-opus-5")
    converse.add_argument("--max-tokens", type=int, default=2048)
    converse.add_argument("--effort", default="low")
    converse.add_argument("--authorization", help="ledger authorization id (required with --confirm)")
    converse.add_argument("--operation", help="operation id within the authorization (required with --confirm)")
    converse.add_argument("--ledger-remote", default="origin", help="git remote holding eval-ledger")
    converse.add_argument("--usage-journal", help="local per-call usage journal (default: OUT.usage.jsonl)")
    converse.set_defaults(func=cmd_converse)

    template = sub.add_parser(
        "review-template",
        help="emit a human review sheet for the human_review cases; sends nothing",
    )
    template.add_argument("--responses", required=True, help="path to a responses JSON file")
    template.add_argument("--out", help="where to write the sheet")
    template.add_argument(
        "--force", action="store_true", help="overwrite an existing sheet"
    )
    template.set_defaults(func=cmd_review_template)

    recording = sub.add_parser(
        "review-record", help="validate a filled-in review sheet and record it; sends nothing"
    )
    recording.add_argument("--sheet", required=True, help="path to a filled-in review sheet")
    recording.add_argument(
        "--responses", help="override the responses file named in the sheet's binding"
    )
    recording.add_argument("--out", help="where to write the JSON record")
    recording.set_defaults(func=cmd_review_record)

    judging = sub.add_parser(
        "judge", help="score already-recorded responses with the judge panel; costs money"
    )
    judging.add_argument("--responses", required=True, help="path to a responses JSON file")
    judging.add_argument("--confirm", action="store_true", help="authorise the spend")
    judging.add_argument("--only", help="comma-separated case ids")
    judging.add_argument("--out", help="where to write the JSON record")
    judging.add_argument("--model", default="claude-opus-5")
    # Judging is the half of the suite that catches what lexical checks cannot.
    # Eliciting at low effort keeps a baseline cheap; scoring at low effort would
    # just add a second unreliable reader.
    judging.add_argument("--effort", default="high")
    judging.add_argument("--authorization", help="ledger authorization id (required with --confirm)")
    judging.add_argument("--operation", help="operation id within the authorization (required with --confirm)")
    judging.add_argument("--ledger-remote", default="origin", help="git remote holding eval-ledger")
    judging.add_argument("--usage-journal", help="local per-call usage journal (default: OUT.usage.jsonl)")
    judging.set_defaults(func=cmd_judge)

    from ask_christopher.ledger_cli import add_ledger_parser

    add_ledger_parser(sub)
    sub.choices["ledger"].set_defaults(func=cmd_ledger)

    args = parser.parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":
    raise SystemExit(main())
