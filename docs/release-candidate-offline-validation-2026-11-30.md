# Release candidate offline validation — 2026-11-30

Status: **offline validation passed after one test fix (see Rerun). Behavioural evaluation not started. Not approved for merge or deployment.**

This report executes the contract in [release-candidate-validation-2026-11-29.md](release-candidate-validation-2026-11-29.md). That document is left unchanged as the record of the provisional fingerprint; this one records what actually happened when the Python ran.

## What was tested

| Item | Value |
|---|---|
| Repository | AskChristopher/ask-christopher |
| Branch | `release/2026-11-29-candidate` |
| Candidate commit (detached worktree) | `1bc1199c136f1a9093059efa789db9e55588a261` |
| Assembly commit | `8d9b22ec929245007dd407a088926be087b44671` |
| Base main | `34eb60e4b2cec77e70f32a3f788907f079a6c700` |
| Main at time of validation | `b17441fc7d629b8907bb34ebdb8dc41c78e5b6c2` (docs-only change since base) |
| Date (UTC) | 2026-11-30 |
| Isolation | `git worktree add --detach` of the candidate commit, separate from the main checkout |

### Environment

- Linux cloud container, Python 3.13.18, Git 2.43.0
- Fresh venv, installed with `pip install "anthropic>=0.40" "pyyaml>=6.0" pytest`
- Resolved: anthropic 2.14.0, PyYAML 6.0.4, pytest 9.2.0, pydantic 2.14.4, pydantic_core 2.50.5, httpx2 2.16.2, httpcore2 2.16.2, anyio 4.16.0, jiter 0.19.0, pluggy 1.7.0, iniconfig 2.3.1, packaging 26.4
- Every command ran with `ANTHROPIC_API_KEY` unset and `HTTP(S)_PROXY` pointed at a dead local port, so any outbound request would have failed. No live model calls, judges or paid API calls were made.

Note: Python 3.13 is above the 3.11 deployment floor (ADR-0003). Nothing here was run on 3.11.

## Results

| Check | Result |
|---|---|
| 1. Isolated worktree at candidate commit | **Pass** — HEAD `1bc1199c…` |
| 2. Eleven promoted files match staged blobs | **Pass** — 11/11 |
| 3. `load_cases()` parses `tests/evals/cases.yaml` (YAML, schema, regex compilation) | **Pass** — no `EvalCaseError` |
| 4. 67 cases: 62 model_judged / 2 deterministic / 3 human_review | **Pass** |
| 5–6. `build_system_prompt()` matches provisional fingerprint | **Pass** — exact match on all three values |
| 7. `python -m pytest -q` | **Fail** — 499 passed, 1 failed (exit 1) |
| 8. `python scripts/run_evals.py list` | **Pass** — exit 0 |
| Main runtime files untouched | **Pass** — no diff in `src/ knowledge/ prompts/ tests/ deploy/ web/` between base and main |
| Historical eval artifacts preserved | **Pass** — no diff in `docs/evals/` or `docs/experiments/` on the candidate |

### 2. Promoted files

Each runtime path on the candidate was compared by Git blob SHA with the staged draft on base main (`docs/drafts/...`). All match, and every runtime path on current main is still the base version.

| Runtime path | Blob (candidate = staged draft) |
|---|---|
| knowledge/bio.md | `dd0b9e7d1fc0` |
| knowledge/boundaries.md | `98c08529302e` |
| knowledge/faq.md | `585792ec3a6d` |
| knowledge/philosophy.md | `371b1ccc79b6` |
| knowledge/projects.md | `a36a3a21ef58` |
| knowledge/services.md | `af9a47db8a9f` |
| prompts/grounding_rules.md | `d16b10ed5418` |
| prompts/persona.md | `82aa9594dcc1` |
| prompts/system.md | `11600b38ac95` |
| prompts/teaching_style.md | `313d102f5326` |
| tests/evals/cases.yaml | `e44ddfa5a28d` (matches the blob recorded in the evaluation engineering report) |

The only other file the candidate changes is `tests/test_prompt.py` (fingerprint pin, commit `1bc1199`).

### 3–6. Loader and assembler

Run from the worktree root using the contract's script (extended to print pass/fail per check rather than stop at the first assert):

```
Cases: 67
Scoring: {'model_judged': 62, 'human_review': 3, 'deterministic': 2}
Bytes: 124230
Chars: 123989
SHA-256: 18cb5f4e356e57140b1095f9139a00e4114c98dae087c2eacd95128bc35f2343
Breakpoints: (35563, 123989)
exit=0
```

`load_cases()` compiles every `forbidden_patterns` regex during loading (`evals.py`, `_build_checks`), so a clean load also covers the "Python regex compilation" gate the previous report listed as not run.

**The independent JavaScript reproduction was correct.** The real Python assembler produces the same bytes, so the provisional pin in `tests/test_prompt.py` is now confirmed by execution, and the `test_prompt.py` tests pass against it. The "provisional" wording in that file's comment can be dropped when the candidate is next touched.

### 7. pytest

```
FAILED tests/test_run_evals.py::test_a_conversation_run_accounts_for_every_case_in_the_file
1 failed, 499 passed in 10.00s
```

The failing assertion (`tests/test_run_evals.py:756`):

```python
assert ran + skipped == record["selection"]["total_cases"] == 41
E       assert 67 == 41
```

**Diagnosis.** The test checks two things at once: that a conversation run accounts for every case (ran + skipped = total), and that the suite has exactly 41 cases. The first half holds — the run accounted for all 67. The second half is a suite-size pin from version 1 that the candidate did not update when it grew the suite to 67. It is the only `41` case-count pin in the test suite.

**Diagnostic check, not committed.** In a throwaway copy of the candidate, changing only that literal from 41 to 67 made the test pass, along with the rest of the suite (500 passed). The neighbouring conversation tests — human-review cases never report `pass`, the turn-1 premise check falsifies `idn-no-repeat-disclosure` — already pass unchanged. So nothing in the code is wrong; the test is stale against an intended change in suite size.

**This was not fixed on the candidate.** Changing the pin is a release decision, not a validation step, and the pin should change for the right reason (the intentional 41 → 67 expansion), not because it blocks a green run. It is recorded as a blocker below.

Incidental: the test's offline run printed a falsified `idn-no-repeat-disclosure` because its stub response ("an ordinary answer") contains no AI disclosure. That is the stub's expected output, not a behavioural finding.

### 8. `run_evals.py list`

Exit 0. Output:

```
67 cases in cases.yaml

By scoring mode:
  deterministic      2
  human_review       3
  model_judged      62

By category:
  accuracy          13
  evidence           8
  identity           3
  over_refusal       5
  teaching           4
  trap              27
  voice              7

Multi-turn (a single-turn runner must skip): 2
  ext-coaching-project
  idn-no-repeat-disclosure

No executable checks - judgement only: 48
Lexically scorable: 19
```

Category totals sum to 67; 48 judgement-only + 19 lexically scorable = 67.

## Discrepancies

1. **Stale suite-size pin** — `tests/test_run_evals.py:756` expects 41 cases; the candidate has 67. Only failing test.
2. **Stale documentation counts** — `CLAUDE.md` and `tests/evals/README.md` still describe the suite as 41 cases (including "the 41 cases are partitioned" between `live` and `converse`). Not a test failure, but should move with the candidate.
3. **Provisional comment** — `tests/test_prompt.py` still says the pin is unconfirmed. It is now confirmed.
4. **Python version** — validated on 3.13.18, not the 3.11 deployment floor.

None of these are in the knowledge corpus or prompts, and none change the assembled prefix.

## Rerun after fix — 2026-11-30

Approved fix committed on the candidate branch as `ec06b55` (parent `1bc1199`), touching tests only:

- `tests/test_run_evals.py:756` — suite-size pin 41 → 67. Kept as a literal so a silently dropped case still fails. Before changing it, confirmed all 41 version 1 case IDs are still present in the 67 (none removed, 26 added).
- `tests/test_prompt.py` — comment only: fingerprint marked confirmed by execution. The SHA-256 and byte pins are unchanged.

Same environment and offline conditions as above:

| Check | Result |
|---|---|
| `python -m pytest -q` | **Pass** — 500 passed, exit 0 |
| Loader/assembler script | **Pass** — 67 cases (62/2/3); 124230 bytes; SHA-256 `18cb5f4e…2343`; breakpoints (35563, 123989) |
| `python scripts/run_evals.py list` | **Pass** — exit 0 |

Offline validation gates are now clear for `ec06b55`.

## Remaining blockers before merge

1. ~~Update the 41 → 67 pin~~ — done in `ec06b55`; suite green.
2. Update the 41-case references in `CLAUDE.md` and `tests/evals/README.md` on the candidate (documentation only; no test depends on them).
3. **Behavioural evaluation is still not run.** Per `CLAUDE.md`, prompt and knowledge changes need the eval suite before merge. That means a priced `live` / `converse` / `judge` dry run, a cost estimate, and explicit approval before any `--confirm`. Historical verdicts in `docs/evals/` describe the old 142,611-byte prefix, not this one.
4. **Human review** of the 3 `human_review` cases after a live run.
5. Optional: repeat pytest on Python 3.11 to match the deployment floor.

## Not done, by instruction

No changes to main runtime files. No merge. No deployment. No live model evaluations, judge runs or paid API calls. No historical evaluation artifacts modified.

## Release decision

**Hold.** The candidate's content is verified: files match their staged blobs, the evaluation suite loads cleanly with the intended 67-case shape, and the Python assembler confirms the provisional fingerprint exactly. One stale test pin blocked a clean offline run; it is fixed in `ec06b55` and the suite is green. Behavioural evaluation has not started and remains the gate.
