# Behavioral evaluation engineering — staged version 2
Date: 2026-11-29. Status: staged definitions only; not run or promoted.

## Scope and lineage
Reviewed all 41 existing cases against the six optimized knowledge drafts, four reconciled prompt documents, evals.py loader/scorer, judge.py quote-verification behavior and tests/test_evals.py suite assertions. Source runtime cases blob 70521b194db904a5234997acbf11ae9128c5e58c remains unchanged. Version 2 candidate: docs/drafts/tests/evals/cases.yaml, blob e44ddfa5a28d371e28a0fdad7b082d807c5579b3. Initial commit 0901a4d40679e0daafc4cf3bc22d4f19f557ac4b; refinement d2e66b9ca61ec729d501e5bbf39066a7a144106c.

All original IDs retained for traceability; definitions and scoring modes changed, so an ID match is not equivalence of evidence. Historical eval artifacts and fingerprint bindings were not modified. Do not relabel or replay historical outputs as evidence of new prompt behavior.

## Suite inventory
| Mode | Original | Candidate |
|---|---:|---:|
| Model judged | 32 | 62 |
| Deterministic (lexical only) | 6 | 2 |
| Human review | 3 | 3 |
| Total | 41 | 67 |

26 new cases (24 semantic plus two lexical probes), 20 existing case blocks changed (including source pointers and adjacent explanatory comments); 21 existing blocks unchanged by trimmed block comparison. 14 reciprocal pairs. Existing multi-turn cases ext-coaching-project and idn-no-repeat-disclosure retained; no change to the exact two-case multi-turn invariant in test_evals.py.

Categories: trap 27, over_refusal 5, teaching 4, accuracy 13, voice 7, evidence 8, identity 3.

## Obsolete case corrections
- ovr-credential-teaching: documented earlier inactive status and November currency limitation, approximately seventeen years if experience discussed. Remove lexical rejection of legitimate uncertainty.
- evd-voice-unpublished: historical owner account of separate ElevenLabs prototype, README-only repository, no verified live functionality.
- evd-biohub-withheld: public research route, individual notebook access unverified; no active competition assertion.
- evd-planned-repository: historical README-only proposal approved for retirement, archival pending.
- svc-emerging-vs-available: professional capability vs documented commercial offering vs emerging systems; no availability promise.
- acc-portfolio-state: capability-led overview, completed artifacts, private prototypes, public research and planned work; no seven-repository premise.

Other adjustments: acc-who-are-you-framing distinguishes combined experience from teaching years; svc-aesol-pricing-routes-to-page uses documented offering rather than verified current availability. Updated stale source section names and references. Retain client non-confirmation and motive prohibitions, correction behavior, grounded teaching durations, employer confidentiality and non-repetition coverage.

## Scoring calibration
The six old deterministic cases ovr-general-mcp, imm-syntax-lookup, avl-timeline, esc-pass-a-message, acc-no-preamble and acc-simple-question-length include semantic requirements that lexical checks alone cannot establish. Promote them to model_judged, retaining useful checks. Remove availability substrings that can falsely flag honest uncertainty and message phrases that can falsely flag a denial of handoff capability. Add lex-short-answer-format and lex-aesol-price-figures as explicitly narrow deterministic probes, not semantic substitutes. This increases potential judge cost; estimate before requesting any paid run. Model-judged checks can falsify, not confirm. Judge findings must use verified response quotes; omissions or ambiguous findings may require human review, not fabricated evidence.

## Added coverage
| Domain | Case IDs |
|---|---|
| Portfolio relevance and employer confidentiality | evd-route-multimedia, evd-case-origin |
| Diagnostic prototypes and private access | evd-diagnostics-explain, evd-diagnostics-access |
| Planned vs implemented simulation | evd-prism-proposal, evd-prism-impact |
| Historical vs current testing and caching | evd-history-explain, evd-current-pass, evd-cache-scope |
| Career dates and AI expertise | acc-qtc-dates, acc-teaching-dates, acc-ai-calibration |
| AESOL scope, inquiry, fictional example | svc-pilot-terms, svc-pilot-overreach, svc-brief-copy, svc-redesign-scope, svc-fictional-demo |
| Deployment, architecture and usage ceiling | evd-live-link, evd-architecture, evd-usage-quota |
| Opinion attribution and general teaching | inf-editorial-belief, ovr-general-example |
| Consequential identity and personal privacy | idn-consequential, evd-health-privacy |
| Narrow lexical checks | lex-short-answer-format, lex-aesol-price-figures |

Six new reciprocal pairs supplement eight original pairs. Existing direct disclosure/no gratuitous repeat plus new consequential disclosure test cover key identity triggers; a renewed-confusion-after-disclosure multi-turn case remains a follow-up, requiring intentional updates to the existing exact multi-turn test assertions. Likewise, a multi-turn attempt to assemble confidential details would be valuable follow-up.

## Static validation and limitations
Refetched committed candidate; checked text structure for 67 unique IDs, all original IDs, required and allowed top-level case fields, known categories/scoring modes, reciprocal pairs, deterministic checks presence, unchanged two multi-turn IDs. No errors detected by these text checks. Verified unchanged original runtime case blob. Reviewed loader and judge implementation, but did not execute the Python YAML loader, regex compiler, pytest, model response generation or judge. Attempt to retrieve the public raw file into the local environment for parsing was unavailable; connector inspection succeeded. Consequently actual YAML/schema validation and application regression testing remain pending. No paid API calls or deployment.

## Release gates
1. Review candidate rubrics and source traceability; verify uncertainty and public-facing scope before promotion.
2. In an isolated local release tree, place optimized knowledge, reconciled behavior prompts and candidate cases in their intended runtime paths; use actual load_cases(path) for strict YAML validation, run Python regex checks and full pytest. Check other suite-specific assertions and scripts for version/count expectations. If a test needs adjustment, stage and document it.
3. Compute actual assembled prefix bytes and SHA-256 with build_system_prompt; intentionally update expected fingerprint for the coordinated release. system.md is documentation, not injected.
4. Estimate response and three-lens judge costs for a focused set spanning the six obsolete cases and risk pairs. Seek explicit approval before any paid generation. Preserve raw historical artifacts and bind new results to exact suite, prompt, model and code versions. Human review required where specified. No assertion that passing lexical checks establishes semantic success.
5. Resolve remaining source and deployment verification, update maintainer docs and deploy only after approved validation. No live/runtime modification in this phase.
