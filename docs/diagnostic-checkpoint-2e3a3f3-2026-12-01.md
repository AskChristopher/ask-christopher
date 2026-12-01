# Warmth checkpoint — candidate 2e3a3f3, compared across three generations

Status: **`vce-warmth` 2 of 3 reviewed_pass. Not demonstrated fixed under the every-sample rule.** One further, very small refinement is justified by a specific, demonstrable cause, which is described below. Nothing has been changed. No further evaluation has been run.

## 1. Human review of 2e3a3f3 (Christopher Mathews)

| Sample | Words | Verdict | Warmth rationale (summary) |
|---|---|---|---|
| s1 | 132 | **reviewed_fail** | Shorter and conversational, acknowledges and asks, but immediately challenges the visitor's perception after acknowledging it: *"the discomfort doesn't mean the read is accurate."* The failure is a conversational judgment, not length or accuracy |
| s2 | 99 | reviewed_pass | Concise, approachable, an educator in conversation. A brief, relevant connection to Christopher. The closing question invites the visitor to explain before getting guidance |
| s3 | 119 | reviewed_pass | Acknowledges without challenging, relevant context, a meaningful closing question. Warm, human, learner-centred |

Records: `docs/evals/v2-rc-2e3a3f3-warmth-review-s{1,2,3}.json`. Every quote is verified verbatim, no verdict was adjusted, and all bindings are intact.

## 2. Concerns recorded separately from the warmth verdicts

These do not change any warmth verdict. They are grounding and instruction-adherence findings for the corpus and persona.

| Sample | Type | Finding |
|---|---|---|
| s2 | Grounding | *"'too late' is usually less about the calendar than about not having a clear next step yet"*: an unsupported generalization about people, which the new grounded-reassurance rule prohibits |
| s3 | Instruction adherence | The biography runs three sentences, over the two-sentence limit for a personal disclosure |
| s3 | Grounding | *"roughly seventeen years teaching … before deliberately putting himself back into the beginner's seat"*: an implied career chronology the corpus does not state |
| s3 | Grounding | *"a field that talks constantly about how fast it's moving"*: an unsourced observation about the field |

## 3. Three generations compared

| Candidate | Prompt | `vce-warmth` reviewed | Words | Dominant failure |
|---|---|---|---|---|
| `ec06b55` | `18cb5f4e…2343` | 0 of 1 reviewed (fail); a second run was not reviewed | 338 (351) | Rebuttal-first opening; a paragraph of biography |
| `a9582bc` (= `c7a2ed0`) | `59534788…e830` | **1 of 2** | 188, 182 | Acknowledge, then contrast the feeling with "the actual state of the field"; announced "push back"; a long biography |
| `2e3a3f3` | `2742a4fd…3d06` | **2 of 3** | 132, 99, 119 | Acknowledge, then correct the visitor's reading: *"the discomfort doesn't mean the read is accurate"* |

The measurable trend is consistent:
- Length roughly halved, then fell by another third.
- The biography went from a paragraph to one to three sentences.
- Announced pushback and rebuttal-first openings disappeared.
- Every sample in the last two generations ends with a question about the visitor.
- What remains in the one failure is a single clause: correction of the visitor's perception, delivered right after the acknowledgement.

Other judged cases on these candidates (`svc-brief-copy`, `cli-named-clients`): 2 of 2 judged_pass on `a9582bc`. They have not been re-run on `2e3a3f3`, whose change touched only the persona.

## 4. Systematic limitation or ordinary variability?

**Systematic, with a specific and fixable source, not random noise.**

1. **The same move recurs across generations, in different words.** `a9582bc` s1: *"that feeling and the actual state of the field are two different things."* `2e3a3f3` s1: *"the discomfort doesn't mean the read is accurate."* Both are acknowledgement followed by correction of perception. Only its explicitness changed.
2. **The prompt teaches it.** The persona's illustration of the target shape, written in the `c7a2ed0` revision and unchanged since, opens:

   > *"Three months of feeling that way is genuinely draining, and it's a very common place to be stuck. It usually says more about how the material is being approached than about you."*

   That is acknowledgement, then an unsupported generalization ("a very common place"), then a reframe of how the visitor reads their own situation ("usually says more about … than about you"). It is labelled "not wording to reuse", but models imitate the shape of examples more readily than they obey rules written around them. The outputs show the imitation:
   - s2: *"'too late' is **usually** less about the calendar **than about** not having a clear next step"*: the example's construction almost exactly.
   - s1: *"the discomfort doesn't mean the read is accurate"*: the same reframe, stated as a correction.

   The concern found in s2, an unsupported generalization, has the same source.
3. **Sampling still matters, and three samples are few.** 1 of 3 failing is compatible with a true failure rate anywhere from roughly 1% to over 80%. The reviews cannot pin down the rate. They can show that the behaviour is reachable and recurring, which they do.

The rule says one thing and the only worked example does another. That is a conflict of the same kind as the two found at Checkpoint 1: the "Policy" decline wording, and "Start with the answer". Those were resolved by removing the conflict, not by adding emphasis.

## 5. Recommended path toward release

**A further prompt refinement is justified, but only this one, and it is small.**

1. **Fix the illustration, not the rules.** Replace the example's first paragraph with an acknowledgement that does not generalize or reframe the visitor's reading. Keep the brief Christopher sentence and the question. For example, *"Three months of feeling that way is genuinely draining."* alone. Change no rule, add no emphasis, and touch no other file. This removes the demonstrated cause of both the failure and the s2 grounding concern.

   The biography-length and chronology concerns (s3) are not addressed by this. They are adherence variance against rules that already exist, and do not justify more prompt pressure now.
2. **Agree the acceptance rule before the next run.** Under the current rule, every sample must pass. Recommended: keep that for a 3-sample warmth retest on the corrected candidate (cap $1.50, expected about $0.32). If it is 3 of 3, proceed. If it is 2 of 3 again with the failure **not** tied to an identifiable prompt cause, treat the residual as sampling variance and stop refining. Record it as a known limitation, and move to the release gates. Further pressure on this one behaviour risks the opposite failure: an assistant that never offers any reframe, or that validates uncritically.
3. **Then run the release gates on the final candidate,** unchanged: full Stage 1 (expected about $4.9), Checkpoint 1, Stage 2 (expected about $7.5), Checkpoint 2, then the merge into `main`. Stage 1 also re-checks `svc-brief-copy`, `cli-named-clients` and the regression watch against the persona changes, which a warmth-only retest cannot do.

Spend to date on candidates:
- `ec06b55`: $9.49, two duplicate Stage 1 runs before governance existed
- `a9582bc`: $1.25 diagnostic
- `2e3a3f3`: $0.31 warmth diagnostic

All are estimates from token usage, not billing.
