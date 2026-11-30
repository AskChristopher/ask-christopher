# Staged corpus optimization results — 2026-11-29

Status: six optimized drafts committed; runtime corpus unchanged; release validation pending.
Source plan: docs/corpus-consistency-compression-audit-2026-11-29.md, commit a4556d0af0791dfad0296580a7e1be873360bbd2. All edits are confined to docs/drafts and this report.

## Measured results

Counts are Unicode code points, UTF-8 bytes and whitespace-delimited words, measured from retrieved GitHub file contents, including trailing newlines. After measurements were obtained by fetching the committed files again. Excludes behavior prompts, assembly wrappers and conversation history. Not a token count or model cost measurement.

| File | Previous draft chars | Optimized chars | Target chars | Optimized bytes | Optimized words | Commit |
|---|---:|---:|---:|---:|---:|---|
| bio.md | 18251 | 13389 | 12000 | 13417 | 1728 | 2b6480d2ea4af8b60f039bd723add912762fd3b0 |
| philosophy.md | 22170 | 16401 | 14000 | 16439 | 2478 | 6084b5fbdf4e0756ca6532ac738130f54e931132 |
| projects.md | 18602 | 16817 | 16500 | 16823 | 2102 | b29dffefc387082664cbb51142ceb89fc8f0fcd2 |
| services.md | 15572 | 9657 | 11000 | 9661 | 1290 | 014a40d97759d03eb0222258a8b319634b3a51bb |
| faq.md | 21747 | 10802 | 12000 | 10810 | 1519 | a831b6a535e8ed53da1aebd174e01e42255d4bf2 |
| boundaries.md | 34854 | 21012 | 23000 | 21064 | 3018 | e61479ac677763291ce235751e8a05c8dc4b4adc |
| Total | 131196 | 88078 | 88500 | 88214 | 12135 | |

Original runtime corpus: 106820 characters, 107279 bytes, 16187 words. Previous drafts: 131196 characters, 131436 bytes, 18140 words. Optimized drafts: 88078 characters, 88214 bytes, 12135 words. Removed 43118 characters (32.86%) from prior drafts; 18742 characters (17.55%) below original; 422 characters under total target. Removed 43222 bytes and 6005 whitespace words from prior drafts. Per-file budgets flexible: bio, philosophy and projects exceed individual budgets to preserve detail; services, FAQ and boundaries compensate.

## Changes and preservation

- Bio: consolidated introductory framing, role description, career transitions, portfolio overview and business summary. Preserved owner-confirmed MA, dates, degree years, seventeen-year total, overlapping posts, dated credential status, absence of claimed certifications, skill calibration, general accessibility and LMS experience. Changed ambiguous GitHub Copilot attribution to Copilot rather than infer a particular product.
- Philosophy: preserved original distinct positions and structure, removed distributed project illustrations and consolidated them into one eight-row evidence map. Preserved four instructional-design habits, affirmative case and skepticism about AI, AI and jobs, five costs/benefits of building publicly. Shortened career-duration rhetoric and clarified future growth example as hypothetical. Editorial examples do not constitute additional owner-confirmed beliefs.
- Projects: retained 14 project records, lifecycle, evidence limits, case-study links, historical measurements and next steps. Centralized common rules; replaced claims of formally approved public summaries with documented public-facing summaries. Narrowed ROOTWISE/TNA technical specifics and BioHub numerical results pending source confirmation; historical detail remains in earlier draft and audit. No private locators or source added.
- Services: centralized professional skill inventory in bio, project status in projects, retained three-category distinction and exact AESOL pilot terms: up to eight hours, one request, no rollover, scoped turnaround target, one-time revision limit, editable PowerPoint, scope exclusions, fictional demonstration, pricing route and copy-only inquiry tool. No commitment.
- FAQ: retained 31 visitor intents and context-aware routing, moved duplicated details to authoritative files. Clarified repeat identity disclosure when required, scoped evaluation evidence rule, credential currency, unverified availability, general teaching and no commitments.
- Boundaries: consolidated confidentiality, client non-confirmation, evidence/lifecycle, evaluation and deployment rules, hard and soft limits, decline reasons, pressure handling, over-refusal, identity and escalation. Clarified that no gratuitous repeated disclosure is different from disclosure required again. No implication of live source access, pricing validity, private information or received inquiry. Non-sensitive general examples allowed. Maintainer instructions removed from injected drafts and retained in audit/report history.

## Disposition of original findings

| Finding | Disposition |
|---|---|
| C01–C06 | Corpus-side facts/qualifications retained and aligned; six obsolete runtime evaluation definitions still require coordinated edits. No claim that these blockers are closed. |
| C07 | Drafts use confirmed dated employment facts; runtime grounding tenure example unchanged, pending prompt stage. |
| C08 | Fingerprint remains unchanged; must compute from actual assembled release after promotion. |
| C09 | Removed assertions of formally approved new private summaries and narrowed unverified specifics; explicit owner review/source verification still required before deployment. |
| C10 | Drafts treat legacy work as historical, retirement approved/archive pending; roadmap, README, CLAUDE and showcase reconciliation pending. |
| C11 | FAQ and boundaries clarify repeat disclosure when required; runtime persona shorthand still pending. |
| C12 | Verified-quote wording limited to model-judge findings in boundaries, not all test types; judge source review pending. |
| C13 | Pricing route phrased as documented; current validity not guaranteed. No other published pricing documented. |
| C14 | CSU quarter and appointment distinction retained; dated career and credentials preserved. |
| C15 | Philosophy illustrations consolidated and labeled editorial; future comparison explicitly hypothetical, chronology rhetoric shortened. Original beliefs retained, not new empirical claims. |
| C16 | Runtime grounding/teaching stale path references remain pending; draft maintenance text moved out. |
| C17 | Project source/historical/live distinctions retained and FAQ uses qualified source wording. Live checks remain pending. |
| C18 | General skill claims retained with credential and confidentiality limitations; no new source verification of résumé details. |
| C19 | Maintenance sections removed; references to non-runtime material are not live tools. |
| C20 | No project intake or confidential data collection; general non-sensitive examples permitted. |

## Static verification performed

Refetched all six optimized files and measured them. 81 targeted regular-expression presence checks (bio 11, philosophy 14, projects 22, services 10, FAQ 8, boundaries 16) returned no missing patterns. These checks establish retention of selected anchors, not semantic correctness, complete factual coverage or live model behavior. FAQ retains 31 question headings. Searched all optimized files for selected obsolete phrasing (approved public summary, current introductory pricing, twenty years of practice, nearly eight years, removed numerical BioHub claims, five-factor, once per conversation, obsolete questions.yaml); no matches. All six runtime knowledge blobs separately refetched and matched the original audit hashes exactly. No runtime prompts, evaluation definitions, assembler, fingerprint or deployment changed. No offline pytest, model evaluations, token counts or paid API calls performed.

## Next phase

Review source-specific uncertainty and public-safe scope; reconcile grounding/persona/teaching prompts and update behavioral cases as staged changes. Prepare coordinated promotion and actual assembler fingerprint, run offline tests, estimate live evaluation cost and request approval before paid execution. Keep immutable historical evaluation records. Do not deploy on the strength of text checks alone.
