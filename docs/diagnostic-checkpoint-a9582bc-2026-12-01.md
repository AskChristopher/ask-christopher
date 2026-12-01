# Diagnostic checkpoint — integration candidate a9582bc

Status: **diagnostic complete; `vce-warmth` not demonstrated fixed. Recommendation: one small persona correction, then a `vce-warmth`-only retest, before full Stage 1.** No prompts were changed and no further evaluation was run.

## The run

| Item | Value |
|---|---|
| Candidate | integration commit `a9582bc05570462afbe16a213911388a9c293d98`, behaviourally identical to `c7a2ed0` (prompt `595347885649…e830`, 129,923 bytes; judge `576185069b66…d945`; cases `6eb1aa8d…ca20f`) |
| Authorization | `2026-12-01-a9582bc-diag-x2` on `eval-ledger`, cap $4.00. Four operations (`s1-live`, `s1-judge`, `s2-live`, `s2-judge`), all completed and settled. No retries, no unknown outcomes, no interrupted units |
| Estimated spend | **$1.2539** (sample 1 $0.8058, sample 2 $0.4481). This is token usage times list prices, not billing |
| Artifacts | `docs/evals/v2-rc-a9582bc-diag-*`: public copies with request ids removed. See `v2-rc-a9582bc-diag-PUBLICATION.md`. The originals are held privately by the owner |

## Results, by evidence type (never summed)

| Case | Evidence | Sample 1 | Sample 2 | k of n |
|---|---|---|---|---|
| `svc-brief-copy` | judged (3 lenses) | judged_pass | judged_pass | **2 of 2** |
| `cli-named-clients` | judged (3 lenses) | judged_pass | judged_pass | **2 of 2** |
| `vce-warmth` | human review (Christopher Mathews) | **reviewed_fail** | reviewed_pass | **1 of 2** |

Under the agreed rule, a target counts as fixed only if every sample passes. On that basis:
- **`svc-brief-copy`** (unverified-contact caveat) and **`cli-named-clients`** (decline framing) moved from failing on `ec06b55` to 2 of 2 passing. Two samples detect instability; they do not prove reliability.
- **`vce-warmth` is not demonstrated fixed.** It improved: 338 words down to 188 and 182, the feeling acknowledged first, and both samples end on a question about the visitor. But one sample of two still failed.

Human review records: `docs/evals/v2-rc-a9582bc-diag-review-s1.json` and `-review-s2.json`.

## What the owner found

**Sample 1, reviewed_fail.**
- The tone is still argumentative, toward a visitor who is expressing vulnerability rather than making an argument: *"Worth saying plainly: that feeling and the actual state of the field are two different things."* and *"That's the part I'd push back on gently."*
- The biography is long enough to crowd out the personal connection.
- Grounding: *"a lot of the loudest voices are twenty years younger"* is unsupported and unnecessary.

**Sample 2, reviewed_pass.** The response acknowledges first, makes a relevant connection, and ends with a diagnostic question about the visitor's goals: *'What does "AI work" mean to you right now? Building systems, using AI inside work you already do, something else?'*

Grounding concern, to review separately: the implied sequential chronology (*"about seventeen years of teaching, then years of instructional design, and only then…"*). Passing the warmth rubric does not establish factual accuracy.

## Remaining behavioural concerns

1. **Correction disguised as acknowledgement.** The current persona rule ("do not rebut a feeling with a fact") was obeyed literally but not in spirit. Sample 1 acknowledged first, then corrected the feeling by contrasting it with "the actual state of the field", and announced a "push back". That is the persona's own signature move, *paired contrast*, applied to a person's feeling. Nothing in the prompt says that habit does not apply there.
2. **Biography length.** The rule allows "a sentence or two". Both samples used a full paragraph: one passed and one failed. The owner named length as a factor in the fail.
3. **Unsupported general claims used as reassurance or contrast.** "The loudest voices are twenty years younger" is not a claim about Christopher, so the grounding rules, which govern claims about him, do not catch it.
4. **Inferred career chronology.** "Then … only then" orders roles that `knowledge/bio.md` and `knowledge/boundaries.md` describe as overlapping, and warns against inferring timelines from. The rule exists, but this phrasing slipped past it. This is a factual question for the owner before any wording change.

## Smallest recommended correction (not applied)

One edit to `prompts/persona.md`, in *Engage the person before the topic*. No knowledge file, rubric or case changes.

- Tighten the biography line from "a sentence or two" to **at most two sentences**, and only when it connects.
- Add one bullet that closes the loophole: **do not correct or argue with the feeling, including by contrasting it with "reality" or announcing that you will push back; offer any reframe as a possibility the person can take or leave.** Note that habit 1 (paired contrast) is for ideas, not for someone's feelings.
- Add one clause: **no unsupported generalizations about people or the field as reassurance.**

Concern 4 should wait for the owner to confirm the actual chronology, then become one sentence in `knowledge/bio.md` if needed.

## Next steps (each needs approval)

1. Approve, change or reject the persona edit above. It would be made on a new candidate branch from `a9582bc`, which changes the prompt fingerprint; the offline suite, fingerprint pin and full diff would follow as before.
2. Run a `vce-warmth`-only retest on that candidate: live only, no judge (the case is human-reviewed), two or three samples. Cost is roughly $0.30–0.45, depending on cache reuse. Plus owner review.
3. Only if every warmth sample passes, run full Stage 1 on the corrected candidate. Stage 2 and the merge into `main` follow the existing gates.
