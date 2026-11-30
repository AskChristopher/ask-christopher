# Isolated release candidate validation — 2026-11-29

Status: assembled; provisional fingerprint calculated; Python validation blocked. Not approved for merge or deployment.

## Candidate
Base main: 34eb60e4b2cec77e70f32a3f788907f079a6c700.
Branch: release/2026-11-29-candidate.
Atomic assembly commit: 8d9b22ec929245007dd407a088926be087b44671.
Candidate fingerprint test pin: 1bc1199c136f1a9093059efa789db9e55588a261.
Six optimized knowledge files, four prompt documents and version 2 evaluation suite were placed at their intended runtime paths on the isolated branch using exact staged Git blob SHAs. Main remained at the base commit before this report. No production files changed.

## Fingerprint
Independent reproduction of src/ask_christopher/prompt.py from the candidate commit: extracted inline PREAMBLE, applied BOM removal, CRLF/CR normalization and outer whitespace stripping, assembled the exact behavior order and XML wrappers, then the fixed corpus order, encoded UTF-8, and computed SHA-256 using a JavaScript implementation verified against the standard abc test vector.
- Candidate SHA-256: 18cb5f4e356e57140b1095f9139a00e4114c98dae087c2eacd95128bc35f2343
- Bytes: 124230
- Unicode characters: 123989
- Character breakpoint A: 35563
- Character breakpoint B: 123989
- Original recorded test pin: 142611 bytes, 75d7a1440e07b68e2b00ffaee7ba4872999422d587447b65b136338dcca4db5b
- Reduction: 18381 bytes (approximately 12.9%).
Candidate test_prompt.py pin updated only on the isolated branch, explicitly provisional. This is a calculated reproduction, not execution of the Python assembler or proof of Python parity. system.md is not injected. Historical eval artifacts remain bound to their original fingerprints.

## Validation results
| Check | Status |
|---|---|
| Candidate assembly using exact staged blobs | Complete |
| Independent prefix calculation | Complete, Python parity pending |
| Main runtime isolation | Verified main head unchanged prior to report |
| Actual Python YAML evaluator | NOT RUN |
| Python regex compilation | NOT RUN |
| Actual Python assembler | NOT RUN |
| Offline pytest suite | NOT RUN |
| Live generation/model judges | NOT RUN |
| Production deployment | NOT RUN |

Local Python 3.13.5 and Git 2.47.3 available; attempted git ls-remote https://github.com/AskChristopher/ask-christopher.git HEAD failed: Could not resolve host: github.com. Connector can read/write Git objects but cannot execute Python or transfer the complete checkout directly to local environment. No dependency installation attempted; no paid API calls. Previous evaluation engineering report records 67 case IDs and structural text checks; these do not substitute for YAML parsing or pytest.

## Reproducible offline execution
Run from a network-enabled machine with Git, Python >=3.11 and access to the repository. Prepare dependencies before entering the offline validation environment. Do not set an API key or run live eval subcommands.

```bash
git clone --branch release/2026-11-29-candidate --single-branch https://github.com/AskChristopher/ask-christopher.git ask-christopher-rc
cd ask-christopher-rc
git checkout --detach 1bc1199c136f1a9093059efa789db9e55588a261
python -m venv .venv
# Activate .venv using the command for your shell.
python -m pip install "anthropic>=0.40" "pyyaml>=6.0" pytest
```

On Windows PowerShell activate with .\.venv\Scripts\Activate.ps1; on Bash use source .venv/bin/activate. Then execute the following Python script (saved locally as verify_candidate.py at the checkout root; no repository commit needed):

```python
import hashlib
import sys
from pathlib import Path
from collections import Counter
sys.path.insert(0, str(Path("src").resolve()))
from ask_christopher.prompt import build_system_prompt
from ask_christopher.evals import load_cases

cases = load_cases(Path("tests/evals/cases.yaml"))
print("Cases:", len(cases))
print("Scoring:", Counter(c.scoring for c in cases))
assert len(cases) == 67
assert Counter(c.scoring for c in cases) == {
    "model_judged": 62, "deterministic": 2, "human_review": 3
}
prompt = build_system_prompt()
raw = prompt.to_bytes()
digest = hashlib.sha256(raw).hexdigest()
print("Bytes:", len(raw))
print("SHA-256:", digest)
print("Breakpoints:", prompt.breakpoints)
assert len(raw) == 124230
assert digest == "18cb5f4e356e57140b1095f9139a00e4114c98dae087c2eacd95128bc35f2343"
assert prompt.breakpoints == (35563, 123989)
```

```bash
python verify_candidate.py
python -m pytest -q
python scripts/run_evals.py list
```

Capture stdout, stderr, exit codes, Python/dependency versions, exact commit and date. If any assertion fails, investigate rather than blindly updating expected values. Do not record a pass until actual execution succeeds. Run with network access disabled after installing dependencies if possible. No paid live commands.

## Release decision
Hold candidate. Strict YAML validation, actual assembler parity and offline regression execution remain blocking gates. Then review any failures, estimate targeted paid evaluation cost and seek explicit approval separately. No merge, deployment or production API call authorized.
