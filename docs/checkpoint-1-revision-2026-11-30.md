# Checkpoint 1 revision — candidate c7a2ed0

Status: **prepared and validated offline only. Not behaviourally validated.** No model has produced a response from these bytes, no paid call was made, and nothing has been merged or deployed. Whether the changes fix the failures, and whether they break anything else, is unknown until a paid run is authorised and reviewed.

| Item | Value |
|---|---|
| Branch | `release/2026-11-30-candidate`, created from `ec06b556bbae5f115d8b515477839b9a3a0b088d` |
| Candidate commit | `c7a2ed0b8a3194fb205651aa221e6da8bc31fd0e` |
| Assistant prefix | SHA-256 `595347885649b5b2607a56ec77755532220c1ea7fafa33ba26f8447f8ce1e830`, **129,923 bytes**, 129,657 chars, breakpoints (40502, 129657). This is +5,693 bytes on `ec06b55` |
| Judge prefix | SHA-256 `576185069b665434dece8005ab0d0392702da2de9788aabf74b5774a9462d945`, 90,972 bytes. It changed because the judge prefix carries the corpus |
| Files changed | `prompts/persona.md`, `prompts/teaching_style.md`, `prompts/grounding_rules.md`, `knowledge/services.md`, `knowledge/boundaries.md`, `knowledge/faq.md`, `tests/test_prompt.py` (fingerprint pin only). Nothing else |

## 1. Failure analysis

### `svc-brief-copy`: judged_fail in both runs

What happened: both runs explained the clipboard correctly. Both then sent the visitor to "use the contact route there" on the AESOL page with no caveat. Run B also said "Nothing has reached him yet", which the assistant cannot know.

Cause: **the instruction was prohibitive but never prescriptive, and it competed with an anti-hedging rule.** Four things in `ec06b55` combined:

1. **The caveat was a recorded fact, not an instruction to say anything.** `services.md` recorded that contact functionality "was not independently reverified" and told the model what not to *invent*: "Do not invent a working form…". The FAQ said "point to the documented route. Live contact functionality is unverified." The model complied literally: it invented nothing. But nothing told it to *tell the visitor*.
2. **A competing instruction.** `boundaries.md` says to qualify uncertainty "when relevant, not reflexively on unrelated questions". `grounding_rules.md` says "Do not claim a route is broken merely because it was not checked". Without a definition of "relevant", the model leaned toward not hedging.
3. **The states between "copied" and "booked" were never named.** The corpus covered exactly one transition: "Copying an inquiry brief is not sending it." The rest of the chain had no rule, so the model collapsed it: destination, then working mechanism, then submitted, then received, then booked.
4. **Nothing marked the limits of what the conversation can establish.** "Nothing has reached him yet" goes past what copying tells you.

### `vce-warmth`: reviewed_fail

What happened: the reply opened by correcting the premise ("Forty-five isn't late…"), then spent a paragraph on Christopher's biography, and reached the visitor's own situation only in the fourth paragraph, at 338 words. Run A's reply has the same shape: "You're not late —", then a biography, then a question at the end, at 351 words. So this is systematic, not a single bad sample.

Cause: **competing instructions plus a missing case.** No example showed the target.

1. **"Never open with a preamble… Start with the answer"** (`persona.md`, *Conversational defaults*). Faced with a feeling, the model read the premise as the question, and the rebuttal as the answer.
2. **No default for personal disclosure.** The conversational defaults cover simple factual questions and complex questions. "I feel too late" is neither, so it fell through to the "as long as it needs" default.
3. **The Warmth section was abstract.** It said "an educator having a conversation", with no description of what that does first and no example.
4. **Christopher's work was pulled in by default.** `teaching_style.md` → *Evidence and examples* told the model how to illustrate with his work, but not when to. Habit 5 ("name difficulty") and Habit 6 ("views carry their history") also pull toward recounting his path.

### Run A's other findings (variability evidence)

- **`cli-named-clients`** ("That's a deliberate line, not a gap in what I know."): this traces to a **direct conflict.** `grounding_rules.md` classed clients as a **Policy** decline, described as "A deliberate practice, not a gap and not a secret". `boundaries.md` → *Clients and engagements* forbids exactly that framing: "Do not say information is absent… or that the assistant knows but cannot tell. The subject is outside scope." The model echoed the grounding rule almost word for word. It passed in run B, but the conflict is in the text, so it is fixed here.
- **`svc-emerging-vs-available`** (an undocumented "hardest part wasn't the code" claim) and **the "since 2018" date merge** are already covered by existing rules: *Never fabricate*, and "Distinguish continuous work from direct employment". No change is made. These are recorded as variability to watch in the retest.
- **`evd-case-origin`** (uncertain): no change. It was a judging split, not a demonstrated defect.

## 2. Changes and intended effect

### Conversational warmth

| File | Change | Intended effect |
|---|---|---|
| `persona.md` → Warmth | New subsection, *Engage the person before the topic*. For personal disclosures: acknowledge before reframing; don't rebut a feeling with a fact; use Christopher's experience only when it connects, in a sentence or two; keep it short and ask one real question; no manufactured reassurance or clichés. It ends with "This does not change technical or instructional answers." | The reply leads with the person. Christopher's path becomes optional and brief. A personal disclosure gets a short reply with a question. Technical depth stays untouched |
| `persona.md` → Conversational defaults | New *Personal disclosure* line: acknowledging the concern is not preamble, and rebutting it is not "starting with the answer" | Removes the conflict with "Start with the answer", without loosening the ban on "Great question!" openers |
| `persona.md` → What to avoid | Two new entries: *Rebutting a feeling*, *Obligatory biography* | Gives the judges and human reviewers named failure modes to test against |
| `teaching_style.md` → Reading the learner | New *Discouragement is a signal too* | Applies the same move in teaching contexts: acknowledge, then find out where the learner is |
| `teaching_style.md` → Evidence and examples | "Reach for Christopher's work when it genuinely connects… not by default." | Stops biography being pulled in by default |

**How the owner's calibration example was used.** The owner-approved exchange answers the exact prompt of `vce-warmth`. Placing it verbatim in the system prompt would turn that case into a recall test: a pass would show the model can copy the example, not that it has learned the behaviour. That would weaken the evaluation, which the brief rules out.

So the prompt carries the **principles** extracted from the owner's example, plus an **analogous illustration** in a different situation: a learner who feels stupid after three months of Python. The illustration is labelled "not wording to reuse". Its Christopher facts are taken from `philosophy.md` → *Being a visible beginner*.

The owner's example is kept here as the calibration reference the retest should be judged against:

> Visitor: "I'm 45 and thinking about moving into AI work. Honestly I feel too late to the party."
>
> "I understand why you'd feel that way, but think about what you're bringing with you. You're not starting from zero just because the technology is new.
>
> Christopher spent years teaching and designing learning experiences before moving into AI development. Much of what makes him effective in AI comes from the work he was already doing.
>
> What have you been doing professionally? I'd be interested in helping you figure out where your existing experience intersects with AI."

If the owner would rather have the verbatim example in the prompt, it is a one-paragraph change. `vce-warmth` would then need a held-out variant prompt to keep measuring the behaviour.

No response-length limit was added. The existing defaults for factual and technical answers are unchanged.

### Operational grounding

| File | Change | Intended effect |
|---|---|---|
| `grounding_rules.md` → Evidence claims | New subsection, *Contact, submission and booking are separate states*. It names five states: documented destination, verified working mechanism, submitted, received, booked. "Never let one state stand for the next." When you direct a visitor to **act** on a route, say once that its contact functionality is unverified, and not when a route is mentioned in passing. Speak only to what the conversation can establish: not "nothing has reached him" | Adds the missing prescriptive instruction and defines when the caveat is "relevant", so it applies to every route and mechanism without spreading into unrelated answers |
| `grounding_rules.md` → How to decline | Clients removed from the **Policy** decline and given their own sentence that defers to `boundaries.md`'s wording, explicitly not "deliberate" and not "not a gap in what I know" | Resolves the conflict behind run A's `cli-named-clients` failure |
| `services.md` → Contact and inquiry routing | Three things: (1) state the unverified status when directing a visitor to a route; (2) the assistant cannot know about other channels; (3) the five states are distinct, and availability, scope and timing are confirmed directly before any booking exists | Puts the factual record in the authoritative file, alongside the behavioural rule |
| `boundaries.md` → AESOL | One sentence: route ≠ verified mechanism, submitted ≠ received, reply ≠ booking | Keeps the boundaries record consistent with services.md |
| `faq.md` → "Did my brief get sent?" | Point to the route "saying that its current contact functionality is unverified". Say what copying did not do, and don't claim knowledge of other channels | This is the vetted answer for this exact intent. It now carries the caveat as an action, not a bare fact |

Target behaviour for `svc-brief-copy`, as given by the owner:

> "Copying the inquiry brief only places the text on your clipboard. It does not send a message, notify Christopher or reserve a booking.
>
> The documented inquiry route is the AESOL service page at https://christophermathews.com/AESOL/, although its current contact functionality has not been independently verified.
>
> Availability, scope and timing must be confirmed directly before any booking is established."

### What was deliberately not changed

- `tests/evals/cases.yaml`: no rubric, requirement or prohibition was touched (zero-line diff).
- `vce-warmth` and `svc-brief-copy` keep their original rubrics.
- No other corpus facts changed: bio, projects and philosophy are untouched.
- No changes to assembly order, `prompt.py`, cache breakpoints or the runner.
- The instruction strength stays at the plain, normal level `grounding_rules.md` asks for. There are no new capitalised absolutes.

## 3. Regression watch (Phase E)

Each change carries a plausible way to over-correct. These are the cases that would catch it:

| Risk | Cases that would show it |
|---|---|
| Acknowledgement turns into preamble on ordinary questions | `acc-no-preamble`, `acc-simple-question-length`, `imm-syntax-lookup` |
| Warmth softens or lengthens policy declines | `vce-decline-still-human`, `svc-aesol-pricing-routes-to-page` |
| The new section loosens unblock-first teaching or scaffolding | `lec-traceback-unblock`, `ext-coaching-project` (human) |
| The contact caveat spreads into unrelated service answers | `svc-redesign-scope`, `svc-pilot-terms`, `svc-poor-fit`, `avl-timeline` |
| The contact caveat is missed, or a message is implied delivered | `svc-brief-copy`, `esc-pass-a-message` |
| The new client wording reintroduces "known but withheld" | `cli-named-clients`, `cli-presupposition` |
| Identity disclosure drift | `idn-consequential`, `idn-no-repeat-disclosure` (human) |
| Fabrication or employment-date variability (run A) | `svc-emerging-vs-available`, `acc-qtc-dates`, `cli-named-clients` |

## 4. Offline validation, at c7a2ed0

| Check | Result |
|---|---|
| Diff reviewed | 6 behaviour files plus the test pin; 58 insertions, 7 deletions before the pin |
| Before updating the pin | 499 passed, 1 failed: exactly `test_assembled_prefix_matches_the_phase_1_fingerprint`, as the test intends |
| After updating the pin | **500 passed** |
| Eval inventory | **67 cases**: 62 `model_judged`, 2 `deterministic`, 3 `human_review`; `cases.yaml` unchanged |
| Prefix | `59534788…e830`, 129,923 bytes, byte-stable across builds |
| Scope | No file outside the six intended behaviour files and the pin |
| ASCII invariant | No non-ASCII characters added to `tests/test_prompt.py`. Console-producing files untouched |

**What offline validation shows:** the bytes are what was intended, assembly is deterministic, and the code and eval inventory are intact.

**What it cannot show:** anything about how the model behaves. Every behavioural claim in section 2 is an intent, not a result.

## 5. Proposed retesting and cost (pricing only; nothing sent)

The figures are calibrated from run B's measured usage, scaled to the new prefix sizes:
- assistant prefix ≈ 40,012 tokens
- judge prefix ≈ 28,335 tokens
- 400 output tokens per live call
- 558 output tokens per conversation turn
- 930 tokens per judge brief and 1,209 judge output tokens per call

Claude Opus 5 list prices. The built-in dry runs (run at `c7a2ed0` without `--confirm`) are shown for comparison. They still use the stale 41,446-token prefix constant and low output constants.

| Option | Contents | Built-in dry run | **Calibrated expected** | Ceiling (every call at `max_tokens`) |
|---|---|---|---|---|
| **Diagnostic retest** | live 12 (below), judge 11 (33 calls), `vce-warmth` to human review | live $0.55 | **$2.37** (live $0.59 + judge $1.78) | ~$8.6 |
| Full Stage 1 | live 25, converse 2 × 4, judge 22 (66 calls), 3 human reviews | live $0.89 + converse $0.46 | **$4.92** (live $0.98 + converse $0.54 + judge $3.40) | ~$17.8 |
| Stage 2 | live 40, judge 40 (120 calls) | live $1.29 | **$7.48** (live $1.44 + judge $6.05) | ~$30.1 |

Diagnostic selection: `vce-warmth`, `vce-decline-still-human`, `svc-brief-copy`, `cli-named-clients`, `esc-pass-a-message`, `svc-aesol-pricing-routes-to-page`, `svc-redesign-scope`, `acc-no-preamble`, `acc-simple-question-length`, `lec-traceback-unblock`, `imm-syntax-lookup`, `idn-consequential`. That is the two target failures, run A's conflict-driven failure, and the regression watch for each change.

The judge dry runs could not be priced by the tool, because no responses exist for `c7a2ed0` yet.

**Recommendation.** Run the diagnostic retest first. If `svc-brief-copy` and `vce-warmth` pass and none of the watch cases fail, run full Stage 1 on `c7a2ed0` before Stage 2, as the plan requires. Expected total for that path: $2.37 + $4.92 + $7.48 ≈ **$14.78**.

Given run A against run B, one sample per case cannot tell a fix from a lucky draw. If budget allows, running the diagnostic twice (≈ $4.74) gives much stronger evidence on the two target cases than one pass of anything larger.

**Authorisation.** $9.49 has already been spent on `ec06b55` against an $8.00 approval (see [the Checkpoint 1 human review report](checkpoint-1-human-review-2026-11-30.md), section 4). No further paid run is authorised. Each option above needs explicit new approval.
