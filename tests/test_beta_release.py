"""Offline guards for the controlled public beta release controls.

M1: the production client must not retry and must time out, or one gated
request can bill several model calls and the per-request cost bound fails
silently. M2: the page must carry a visible AI and beta notice that app.js
never rewrites, outside both ask states so it survives the daily cap.
"""

from __future__ import annotations

import ast
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
INDEX = ROOT / "web" / "index.html"


def test_production_client_disables_retries_and_bounds_the_timeout() -> None:
    tree = ast.parse((ROOT / "passenger_wsgi.py").read_text(encoding="utf-8"))
    calls = [
        n for n in ast.walk(tree)
        if isinstance(n, ast.Call)
        and isinstance(n.func, ast.Attribute)
        and n.func.attr == "Anthropic"
    ]
    assert len(calls) == 1
    kwargs = {k.arg: ast.literal_eval(k.value) for k in calls[0].keywords}
    assert kwargs == {"max_retries": 0, "timeout": 60}


def _notice() -> str:
    html = INDEX.read_text(encoding="ascii")
    m = re.search(r'<p class="askbar__notice" id="beta-notice">(.*?)</p>', html, re.S)
    assert m, "beta notice missing"
    return " ".join(m.group(1).split())


def test_beta_notice_carries_the_approved_wording() -> None:
    assert _notice() == (
        "Ask Christopher is an AI assistant in beta, not Christopher himself. "
        "Responses may contain mistakes. Messages are processed by an external "
        "AI provider. This site does not store conversation transcripts. "
        "Please avoid sharing confidential or sensitive information."
    )


def test_beta_notice_sits_outside_both_ask_states() -> None:
    html = INDEX.read_text(encoding="ascii")
    notice = html.index('id="beta-notice"')
    assert notice > html.index('id="askbar-locked"')
    # The locked state's closing tag precedes the notice, and the notice is
    # still inside the ask bar.
    assert html.rindex("</div>", 0, notice) > html.index('id="askbar-locked"')
    assert notice < html.index("</div>", notice)


def test_app_js_never_touches_the_notice() -> None:
    js = (ROOT / "web" / "app.js").read_text(encoding="ascii")
    assert "beta-notice" not in js
    assert "askbar__notice" not in js
