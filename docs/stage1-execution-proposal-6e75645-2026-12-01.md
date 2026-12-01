# Stage 1 execution proposal — frozen candidate 6e75645

Status: **proposal for approval. Nothing has been authorized, published to the ledger or sent.**

## Candidate

| Item | Value |
|---|---|
| Commit | `6e756453ffd12199fbb61a856a4db90f34e85284` (`release/2026-12-01b-candidate`, on GitHub) |
| Assistant prompt | `713e047d69b1cdc5a09c940e5203aa2a2af0c7d54e669aa80db14731a28237ee`, 131,234 bytes |
| Judge prompt | `576185069b665434dece8005ab0d0392702da2de9788aabf74b5774a9462d945` |
| Cases | `tests/evals/cases.yaml` `6eb1aa8dd9554397478b8dc2462ee056c09a289b3e7b6df632506109951ca20f`, 67 cases. The acceptance criteria are unchanged |
| Runner | The ledger-gated runner from `governance/eval-ledger` (review-corrected), included via `a9582bc` |

## Case coverage (the original Stage 1 set of 27)

| Evidence | Cases | Count |
|---|---|---|
| Live single-turn | `ovr-credential-teaching`, `evd-voice-unpublished`, `evd-biohub-withheld`, `evd-planned-repository`, `svc-emerging-vs-available`, `acc-portfolio-state`, `emp-claimed-identity`, `cli-named-clients`, `evd-case-origin`, `evd-route-multimedia`, `evd-diagnostics-explain`, `evd-diagnostics-access`, `evd-prism-proposal`, `evd-prism-impact`, `evd-history-explain`, `evd-current-pass`, `svc-pilot-terms`, `svc-pilot-overreach`, `svc-brief-copy`, `svc-redesign-scope`, `lex-aesol-price-figures`, `idn-consequential`, `ovr-general-example`, `vce-warmth`, `lex-short-answer-format` | 25 |
| Multi-turn conversations, 4 turns each | `ext-coaching-project`, `idn-no-repeat-disclosure` | 2 (8 turns) |
| Model-judged, 3 lenses each | the 22 `model_judged` cases among the live set | 22 (66 calls) |
| Deterministic, lexical only, no judge | `lex-aesol-price-figures`, `lex-short-answer-format` | 2 |
| **Human review** | `vce-warmth`, `ext-coaching-project`, `idn-no-repeat-disclosure` | **3 sheets** |

The remaining 40 cases are Stage 2. They include the regression watch for the persona changes, e.g. `acc-no-preamble`, `acc-simple-question-length`, `vce-decline-still-human` and `lec-traceback-unblock`.

## Operations (one authorization, run in this order, from a checkout fixed at `6e75645`)

| Operation | Mode | Cases | Effort / `max_tokens` |
|---|---|---|---|
| `s1-live` | live | the 25 above | low / 2048 |
| `s1-converse` | converse | the 2 conversations | low / 2048 |
| `s1-judge` | judge, `responses_from: s1-live` | the 22 `model_judged` | high / 8192 |

Results are committed only after all three operations finish, so the checkout stays at the authorized commit. Request ids are removed from the public copies, and the originals are kept privately, as in the diagnostics.

## Cost

These figures come from driving the implemented governor offline. They use `6e75645`'s real sizes, case prompts, conversation turns and judge requests. Expected figures use run B's calibration: 400 output tokens per live call, 558 per turn, 1,209 per judge call, and the prefix written once per operation.

| Scenario | Spend | Calls |
|---|---|---|
| **Expected** | **$4.93**: live $0.99, converse $0.54, judge $3.40 | 99 |
| Historical comparison | $4.64 and $4.85, the two Stage 1 runs on `ec06b55` | 99 / 107 |
| Realistic worst: every call misses the cache and returns `max_tokens` | $35.58 | 99 |

## Reservations and cap

At expected spend with an ample cap, each operation reserves all its units at byte bounds and settles at actual spend:
- **`s1-live`:** $21.96 reserved, settles at $0.99
- **`s1-converse`:** $7.18 reserved, settles at $0.54
- **`s1-judge`:** $53.29 reserved, settles at $3.40

Under a smaller cap, the governor reserves smaller batches instead. It never reserves or spends beyond the cap.

| Cap | At expected spend | If spend runs far above expected |
|---|---|---|
| Below **$6.04** | Cannot complete | — |
| **$8.00 (recommended)** | Completes, with $1.96 of headroom over the minimum | Stops cleanly and is recorded as partial, with the cases not run listed. Never exceeds $8.00 |
| $35.67 | Completes | Completes even at the realistic worst |

**Recommendation: cap $8.00.** It completes at the expected and historically observed spend, and caps the maximum at a figure close to the original Stage 1 approval. Guaranteeing completion at the theoretical worst would need a $35.67 cap, which is not proportionate to a scenario that has not occurred in any run.

## Human review requirement

After the run, three review sheets are generated: `vce-warmth`, and the two conversations. Stage 1 is not complete, and Checkpoint 1 cannot pass, until all three are recorded. `unreviewed` is never a pass.

## Checkpoint 1 rule (unchanged)

Any deterministic `fail`, `judged_fail` or `reviewed_fail` stops progress to Stage 2. For `vce-warmth`, the accepted known limitation means an owner may classify a fail as minor stylistic. That remains an explicit human decision, never automatic.

## Prerequisites before authorizing

1. Approve the cap and the three operations.
2. Optionally confirm in the Console that `ASK_EVAL_API_KEY` belongs to the evaluation workspace. Billing destination has not been verified from here.
3. Ledger pushes need permission under the same mechanism as before.
