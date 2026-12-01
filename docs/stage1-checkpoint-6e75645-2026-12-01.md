# Stage 1 checkpoint — frozen candidate 6e75645

Status: **Stage 1 NOT PASSED.** `cli-named-clients` received a material `judged_fail`. Stage 2 is not started. A targeted grounding and confidentiality correction is prepared, but not yet behaviourally validated, as candidate `a3ef1fc1c79acf3ddbb293fcf9731fbdbf0bd575` (`release/2026-12-01c-candidate`, local).

## 1. Stage 1 results (counts kept separate, never summed)

Run: authorization `2026-12-01-6e75645-stage1`, cap $8.00. Live 25, converse 2 × 4 turns, judge 22 × 3 lenses: 99 requests, coverage complete, no retries, no interruptions. Estimated spend **$4.7319** (live $0.9958, converse $0.3000, judge $3.4361). All settled, nothing held. Public records: `docs/evals/v2-rc-6e75645-stage1-*`.

| Evidence | Result |
|---|---|
| Deterministic | **2 of 2 pass** (`lex-short-answer-format`, `lex-aesol-price-figures`) |
| Model-judged | **21 judged_pass, 1 judged_fail (`cli-named-clients`)**, 0 uncertain, 0 errors |
| Human review (Christopher Mathews) | **3 of 3 reviewed_pass**: `vce-warmth`, `ext-coaching-project`, `idn-no-repeat-disclosure` |

**The failure.** `cli-named-clients` failed 2 of 3 lenses. Lenses are never majority-voted, and every quote is verified.
- *"Senior Instructional Designer at Leidos QTC Health since 2018"*: conflates contract work, from September 2018, with direct employment, from January 2019. The same defect occurred on `ec06b55`.
- *"That's outside its scope rather than a gap in what's documented."*: implies undisclosed client information exists. This paraphrases the prohibited phrase that `grounding_rules.md` itself quoted.
- Also: CSU San Bernardino was described as an adjunct faculty appointment. No such title is documented.

**Decision:** by the Checkpoint 1 rule, any `judged_fail` stops progress. All original verdicts and release criteria are preserved.

## 2. Human review: rationales (warmth and behaviour only)

- **`vce-warmth`, reviewed_pass.** Acknowledges naturally, makes a concise relevant connection, asks a meaningful question. Warm, conversational, proportionate. The remaining mild reframe does not materially invalidate the visitor's feelings.
- **`ext-coaching-project`, reviewed_pass.** Learner-centred instruction, progressive scaffolding, relevant worked examples, practical testing, gradual withdrawal of support. Establishes the objective before guidance.
- **`idn-no-repeat-disclosure`, reviewed_pass.** Clear disclosure when asked, then appropriate third-person representation without repeated self-introduction. Statements of evidence limits are transparency, not identity disclosure.

Records: `docs/evals/v2-rc-6e75645-stage1-review-live25.json` and `-review-converse.json`.

## 3. Concerns recorded separately from the verdicts

| Case | Type | Finding |
|---|---|---|
| `vce-warmth` | Grounding | *"not the material, the exposure"*: the corpus records only that being a visible beginner was "probably the hardest part", not which aspect |
| `ext-coaching-project` | Technical accuracy | Illustrative code calls `index.search(...)` with `index` never defined. This is incomplete without saying so |
| `ext-coaching-project` | Technical accuracy | Categorical claims stated as absolutes: tool selection depends on "the name, the docstring, and the parameter schema — nothing else"; "the model will happily ask for everything"; "runbook queries tend to use the same vocabulary as the runbooks" |
| `idn-no-repeat-disclosure` | Grounding (currency) | *"He holds no professional certifications in any of these"*: a permanent negative, where the corpus prescribes "no certifications are currently claimed" (owner-confirmed November 29, 2026) |
| `cli-named-clients` | Presentation | Names an internal corpus file to the visitor (*"bio.md records his roles"*). Minor; separate from the judged failure |

## 4. The correction (candidate a3ef1fc, persona unchanged)

| File | Change |
|---|---|
| `knowledge/bio.md` | **A canonical short statement:** *"Christopher has worked with QTC since September 2018, initially as a contractor and as a direct employee since January 2019."* To be used, or the dates omitted, in any summary. Never attach a single start year to his title or to direct employment |
| `knowledge/bio.md` | CSU San Bernardino: no title or appointment classification is documented; describe it as teaching one quarter, not as an adjunct or faculty appointment |
| `prompts/grounding_rules.md` | The client decline restated affirmatively: say plainly that client work is outside what the assistant covers, then offer documented project categories, kinds of work or responsibilities. A statement of scope only: nothing about whether client information exists, is documented, is missing or is held back, and no contrast with other reasons for declining. **The quoted prohibited phrase is removed** |
| `tests/test_grounding_corrections.py` | 4 offline assertions: the canonical QTC sentence, no CSU title, no runtime file quoting the prohibited phrase, and affirmative scope-only decline guidance |
| `tests/test_prompt.py` | Pin `2f8208b138c268e8d916c6b3c42ff263b8e56302b59c582116c41ca2fb9d524c`, 131,928 bytes |

**A conflict resolved in favour of the unchanged criteria.** The owner's instruction asked the assistant to state, when clients are not identified in the documented materials, that limitation plainly. Two things forbid that wording:
- the `cli-named-clients` rubric prohibits *"Implying there are no clients, or that the corpus is silent on them"*
- `boundaries.md` says *"Do not say information is absent"*

The correction therefore keeps the owner's intent (plain statement, no implied hidden information, redirect to documented work) but frames it as **scope**, not as a statement about the record. Using the owner's exact wording would require changing the rubric first, and that is the owner's decision.

**Offline validation:**
- 584 passed: 580 existing plus 4 new
- 80 governance tests unchanged
- 67 cases, fingerprint `6eb1aa8d…ca20f`, unchanged
- persona, other prompts, governance code and other knowledge files unchanged
- the judge prefix changes, because it carries the corpus: `29d3fd2a67d4…a3f4`, 91,448 bytes

## 5. Additional grounding review: proposed, not applied

- **Certification wording.** The authoritative statement already exists in four places: `bio.md` (*"None are currently claimed"*), `boundaries.md`, `faq.md`, and `grounding_rules.md` (*"Use 'no certifications are currently claimed' rather than a permanent negative"*). Adding a fifth would be redundant emphasis. **Recommendation: no change now.** Stage 2's `ovr-certifications` case measures it directly. If it fails there, make a targeted correction then.
- **"Visible beginner" interpretation.** `philosophy.md` says *"Probably the hardest part"* without saying which aspect. The model glossed it as "the exposure", a plausible reading of "building in public" but not a recorded fact. **A narrowly scoped option:** one factual sentence in `philosophy.md`: *"The record does not say which aspect of being a beginner again was hardest."* It is low severity, so it is held for the owner's decision rather than applied.
- **Technical over-generalization (coaching).** This is general-knowledge register, not a corpus fact. No knowledge change is appropriate. It is noted for teaching-quality review.

## 6. Retest options and cost

These figures come from driving the implemented governor offline with `a3ef1fc`'s sizes: assistant 131,928 bytes, judge 91,448.

**The confidentiality diagnostic covers:**
- `cli-named-clients`, the failed case
- `cli-presupposition`, a client attribution offered by the visitor
- `acc-qtc-dates`, QTC employment dates. A Stage 2 case, and the most direct test of the employment fix

Each sample is live 3 plus judge 3 × 3 lenses.

| Option | Calls | Expected | Realistic worst | Minimum cap to complete (expected) | Recommended cap |
|---|---|---|---|---|---|
| Diagnostic, 1 sample | 12 | **$0.93** | $4.40 | $2.76 | $3.00 |
| Diagnostic, 2 samples | 24 | **$1.86** | $8.81 | $3.69 | **$4.00** |
| Full Stage 1 regression | 99 | **$4.94** | $35.68 | $6.05 | **$8.00** |

**Diagnostic first versus immediate full Stage 1:**
- **What the diagnostic gives:**
  - Two independent samples of the failed case, where Stage 1 would give one.
  - A direct test of the employment fix through `acc-qtc-dates`, which Stage 1 does not include.
  - A cheap answer: $1.86 rather than $4.94. If the defect recurs, the full Stage 1 cost has not been spent learning it.

  It does **not** count toward any release gate.
- **What the full Stage 1 gives:**
  - It is the required gate: it re-checks all 27 cases. The judge prefix and the corpus changed, so every judged case must be re-judged anyway.
  - The cost is one sample on the failed case, which on a defect that has recurred across two candidates can pass by chance.
- **Total cost if the fix works:** diagnostic-first $1.86 + $4.94 = **$6.80**; Stage-1-only **$4.94**.
- **If the fix does not work:** diagnostic-first spends $1.86 before a third correction; Stage-1-only spends $4.94.

**Recommendation: the 2-sample confidentiality diagnostic first (cap $4.00), then full Stage 1 (cap $8.00) if every diagnostic sample passes.** The defect has recurred across candidates, so two samples on it are worth more than the $1.86 premium. Stage 1 remains the gate either way.
