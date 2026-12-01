"""Offline guards for the Stage 1 grounding correction of candidate 6e75645.

Stage 1 failed `cli-named-clients` on two recurring defects: an employment
summary that attached "since 2018" to Christopher's title (conflating contract
work with direct employment), and a client decline that echoed the very
phrase the grounding rules quoted as forbidden. These tests pin the corpus
facts and the absence of quoted prohibited language, so a later edit cannot
silently reintroduce either. They check text, not model behaviour: only a
paid evaluation shows whether the model follows it.
"""

from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BIO = ROOT / "knowledge" / "bio.md"

CANONICAL_QTC = (
    "Christopher has worked with QTC since September 2018, initially as a "
    "contractor and as a direct employee since January 2019."
)


def _runtime_text() -> dict[str, str]:
    files = sorted((ROOT / "prompts").glob("*.md")) + sorted((ROOT / "knowledge").glob("*.md"))
    return {p.relative_to(ROOT).as_posix(): p.read_text(encoding="utf-8") for p in files}


def test_bio_carries_the_canonical_qtc_statement() -> None:
    text = BIO.read_text(encoding="utf-8")
    assert CANONICAL_QTC in text
    assert "September 2018 as a contractor" in text
    assert "direct employee in January 2019" in text


def test_csu_san_bernardino_has_no_documented_title() -> None:
    line = next(
        l for l in BIO.read_text(encoding="utf-8").splitlines()
        if l.startswith("- **California State University, San Bernardino:**")
    )
    assert "No title or appointment classification is documented" in line
    assert "Adjunct faculty" not in line


def test_no_runtime_file_quotes_the_prohibited_decline_phrase() -> None:
    for path, text in _runtime_text().items():
        assert "gap in what i know" not in text.lower(), path


def test_client_decline_guidance_is_affirmative_and_scope_only() -> None:
    rules = (ROOT / "prompts" / "grounding_rules.md").read_text(encoding="utf-8")
    paragraph = next(p for p in rules.split("\n\n") if p.startswith("Consulting clients sit outside"))
    assert "outside what this assistant covers" in paragraph
    assert "statement of scope only" in paragraph
    assert "documented project categories" in paragraph
