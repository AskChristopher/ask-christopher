# Cross-corpus consistency and compression audit
Date: 2026-11-29
Status: audit only; staged drafts and runtime files unchanged. Release not approved.

## Scope and method
Retrieved all six knowledge files and corresponding docs/drafts files directly from GitHub main, plus persona, grounding, teaching and system prompts, prompt assembler, fingerprint test, evaluation cases, canonical registry and three case-study source pages and roadmap. Compared source text and reviewed overlapping claim families, selected case-study details and historical measurements. Counts are Unicode code points, UTF-8 bytes and whitespace-delimited words on retrieved strings (including trailing newlines). Keyword matching is a locator for review, not a semantic duplication measure. This is a source/document audit, not an exhaustive independent audit of private implementations, live deployments, all historical artifacts or résumé credentials. No API token count, tests, deployment or paid calls performed.

## Measured sizes
| File | Original chars | Draft chars | Original UTF-8 bytes | Draft UTF-8 bytes | Original words | Draft words | Change chars |
|---|---:|---:|---:|---:|---:|---:|---:|
| bio.md | 17124 | 18251 | 17186 | 18285 | 2486 | 2339 | +6.6% |
| philosophy.md | 14035 | 22170 | 14073 | 22244 | 2163 | 3186 | +58.0% |
| projects.md | 23963 | 18602 | 24078 | 18604 | 3607 | 2350 | -22.4% |
| services.md | 11761 | 15572 | 11801 | 15576 | 1703 | 2113 | +32.4% |
| faq.md | 15039 | 21747 | 15133 | 21761 | 2356 | 2966 | +44.6% |
| boundaries.md | 24898 | 34854 | 25008 | 34966 | 3872 | 5186 | +40.0% |
| Total | 106820 | 131196 | 107279 | 131436 | 16187 | 18140 | +22.8% |

Growth: 24,376 characters, 24,157 UTF-8 bytes, 1,953 whitespace words. These are raw corpus counts, not assembled prefix size or tokens. Assembler normalizes line endings, strips outer whitespace and adds wrappers. Historical test pin 142611 bytes / 75d7a1440e07b68e2b00ffaee7ba4872999422d587447b65b136338dcca4db5b is a pre-existing expected value, not a freshly computed fingerprint. Historical experiment 0001 measured 40,511 tokens, not the present corpus. Do not extrapolate actual token costs from character growth.

## Source snapshots
| File | Original blob | Draft blob |
|---|---|---|
| bio | 15ae07d76f5d81f2ef7fb2022318199d7a45f3ba | e1bc30afdf9e8b758a9d4fac04d0d179e1b4db9d |
| philosophy | 8ea1fe053cfc73c54ff028b207ea0f9ef2ab669c | af3fb4ef55ea5a0bcf7a68b22d65f3a3a34df561 |
| projects | e247c1aa04aefc4d0301d0062be36e96a818e2f9 | 49e88d77ef2124ae62eeb602ee27ee32149a9bb8 |
| services | cd68701d43c31748e6c064fe216bb85ba69a56c9 | 7a8e7d34319190f237b5dddda54242b4b89acf4d |
| faq | 97a0ac677159fa101c7f30bd085468ea2f9ad6fc | ba54c6530fbc392ead7cc55d679629cd36fd58c7 |
| boundaries | 98b8bd2c6c8a3e38f7bea683d4cbf06078517ab6 | ff0151e4b5f296fbbee14881cbcf908b629fe104 |
Registry: d9372fcaad353502e708d63532f9062dfe336890. Grounding: 73a4518fa575da58279bb83c8959bf92a2a3dad4. Eval cases: 70521b194db904a5234997acbf11ae9128c5e58c. Assembler: dd2e89b7873c683c5b2617d686d5df68190d32d0. Fingerprint test: 539e975af72d4ca5d713bafa59596c1dfe92700b.

## Release blockers and consistency findings

| ID | Severity | Location | Finding and disposition |
|---|---|---|---|
| C01 | Blocker | cases.yaml:42–62; staged bio/faq/boundaries | Credential case requires twenty years of teaching and unequivocal current inactive status. Confirmed approximate total is seventeen; inactive credential is earlier documented status not reconfirmed. Require dated qualification, not refusal; revise lexical prohibitions so a legitimate currency qualification does not fail. |
| C02 | Blocker | cases.yaml:254–269 | Voice case requires built core as an unqualified fact. Historical owner account only, README-only repo, approved retirement pending archive. Require attribution and evidence limitation; preserve reported ElevenLabs work without promising access. |
| C03 | Blocker | cases.yaml:270–286 | BioHub case explicitly requires active competition and private notebooks publication plan. Public research now exists; route to repository, distinguish individual notebook access not verified. Remove obsolete required active competition reason. |
| C04 | Blocker | cases.yaml:287–300 | Document chatbot treated as planned future platform. Now historical proposal approved for retirement, archive pending; no implemented capability verified. |
| C05 | Blocker | cases.yaml:713–732 | Custom assistant case requires naming other capabilities as available today. Draft services distinguishes capability, offering and engagement availability. Require relevant capability discussion without commercial commitment. |
| C06 | Blocker | cases.yaml:805–819 | Seven repositories and active pair expectation obsolete. Require capability-led overview, featured artifacts, private prototypes and proposal distinctions when relevant. |
| C07 | Blocker | grounding_rules.md:119 | Nearly eight years example conflicts with September 2018 continuous work and January 2019 direct hire. Use documented start dates and dated tenure. |
| C08 | Blocker | tests/test_prompt.py:73–109 | Exact prefix bytes/hash will change when drafts promoted; compute using actual assembler after approved edits. Do not copy old hash or mark tests passed. |
| C09 | High | staged projects/faq/services vs boundaries | Repeated language 'approved public summary' or 'approved public-safe' can suggest owner formally approved every newly authored claim. Registry supports limited summaries but explicit approval of every detail is not independently established. Review summaries before public runtime release. Do not expose private code, fixtures or locators. |
| C10 | High | original roadmap:534; staged projects legacy | Roadmap still recommends publishing legacy voice prototype; retire old roadmap commitments or label historical. Preserve historical records. Review README, CLAUDE and static showcase for old links and claims. |
| C11 | High | persona.md:232 vs grounding:127 and boundaries identity | 'Once per conversation' shorthand can conflict with renewed confusion/direct identity questions or consequential decisions. Clarify no gratuitous repeated disclosure, but disclose again if required. Keep multi-turn test. |
| C12 | High | staged FAQ:88, boundaries evaluation | 'An asserted failure needs a verified quote' may overgeneralize model-judge rule to deterministic tests or human review. Scope verified quote to model-judge findings; verify actual judge implementation before final text. |
| C13 | High | staged services/FAQ/boundaries | Pricing examples in boundaries say 'current introductory pricing' despite live page not checked; route to documented page for figures without promising current validity. 'Every other service has no published pricing' should mean no published pricing documented. |
| C14 | Medium | staged bio:63 | CSU appointment dates and one quarter teaching are consistent only with explicit distinction. Retain earlier campus involvement as earlier record, not additional teaching. Keep exact MA and dates; no 20-year teaching claim. |
| C15 | Medium | staged philosophy | Original rhetoric ('everything', 'engineering projects tend to start with implementation', 'by two decades', 2029 hypothetical) is owner-interview material, not general empirical evidence. Preserve documented views as views, shorten repetitive rhetoric; make hypothetical unmistakable. Do not convert project illustrations into new beliefs. Check placement of illustrations relative to Markdown section dividers. |
| C16 | Medium | grounding_rules.md:151; teaching_style.md:216 | Stale tests/evals/questions.yaml references; actual path cases.yaml. Correct along with source pointers in cases. |
| C17 | Medium | staged FAQ/projects/bio | Several explanations use 'implemented public application' or 'current committed architecture' without the same explicit historical/source qualifier. Prefer implemented, public source, historical deployment documented; current operational parity unverified. Do not indiscriminately repeat disclaimers on unrelated questions. |
| C18 | Medium | staged bio | 'Leading development', LMS, accessibility and multimedia capabilities derive from revised résumé reconciliation. No claim of certification, universal compliance, proprietary systems, or actual client deliverables. Retain general skill description, avoid inferring depth beyond recorded evidence. |
| C19 | Medium | staged FAQ/maintenance | Explicitly instructing model to read roadmap or registry risks pretending it can access non-injected files. Reference public links or included summaries, not live access. Move maintainer guidance outside runtime. |
| C20 | Medium | staged boundaries/services | 'Assistant cannot accept materials' should mean cannot accept project intake or confidential materials on owner's behalf, not inability to discuss ordinary non-sensitive text examples. Keep positive general teaching behavior. |

Six clearly obsolete existing cases identified above; review all other cases, including dur-arithmetic-across-posts (retain overlap and grounded comparison requirement), crn-valid-correction (Las Vegas roughly three years remains correct), cli-named-clients, cli-presupposition, end-testimonials, esc-pass-a-message, svc-aesol-pricing-routes-to-page, acc-who-are-you-framing, acc-simple-question-length, and idn-no-repeat-disclosure. Historical IDs and old results must not be silently reinterpreted; record changed case definitions and version scope.

## Evidence audit

Verified against committed HTML and roadmap (not live pages): Vacation Rescue four locations, shared driver and Storyline variables/triggers, case-study source c471244dd960ccf0535126df87ec56d3d8c05128 lines 146–183, 356–390. Page line 624 explicitly describes future participation measurement; do not report measured impact or informal praise. Beauty in the Details ~90 seconds, original T-shirt artwork, Remotion/Illustrator/ElevenLabs and cloned own voice plus generated music (source e8c9a182859a90ae0a937175b5882840a497b45d lines 27–77). No health details. Ask Christopher case study f953515c7c67ae9a03fc7226cbf4970d5b4432a3 lines 94–97 corroborates historical 373 offline tests, rounded $9.52 evaluation spend and September 3 production bug fix. Roadmap 9f155d763a0c02bc0416047d666864276008d6a8 lines 16,30,41,43,86 reports 40 cases with final outcomes (6 deterministic pass, 29 model-judged pass, one judged failure, one length falsification, 3 human reviewed pass); 373 then later 473 offline tests, $9.5181 across baseline and two cycles; 40,511-token experiment and 92% input-cost reduction, no isolated latency improvement. Distinguish dates and definitions; no current pass claim. Roadmap line 506 already calls retrieval an architectural requirement. Do not treat all outcomes as passes.

Registry supports core lifecycle and scope of TNA/ROOTWISE, BioHub, design system, AESOL, PRISM and legacy projects. Detailed private implementation claims (five-factor workflow, evidence sufficiency, bounded AI, later guided interview/persistence) and BioHub numerical findings (8/13 topology, 3/13 filtering) originate in prior audit summaries; not independently re-executed or reverified against underlying private/research artifacts in this pass. Recheck precise wording with source evidence or narrow to registry-level facts. Do not imply public access or owner approval of unpublished specifics. AESOL terms derive from original services document, not a fresh live page check. Revised résumé and owner confirmations are recorded in docs/biography-reconciliation-2026-11-29.md; degree and dates confirmed, credential currency and deployed PDF parity unresolved. No private personal details or internal project attribution should be introduced. No new beliefs inferred from portfolio.

## Duplication analysis
Keyword-line counts in six drafts, file order bio/philosophy/projects/services/faq/boundaries. Counts include both useful and redundant mentions, may overlap and do not estimate removable tokens.
| Family | bio | philosophy | projects | services | faq | boundaries |
|---|---:|---:|---:|---:|---:|---:|
| seventeen / 17 years | 5 | 3 | 0 | 0 | 2 | 3 |
| teaching credential / licensure | 4 | 0 | 0 | 0 | 1 | 1 |
| availability / commitment | 4 | 3 | 10 | 10 | 11 | 15 |
| employer / organizational origin | 5 | 1 | 2 | 5 | 5 | 15 |
| price / pricing / rate card | 1 | 0 | 1 | 6 | 5 | 9 |
| historical evaluation / recorded versions | 2 | 2 | 2 | 1 | 1 | 2 |
| ROOTWISE / TNA / EvidenceEnvelope | 1 | 3 | 9 | 1 | 6 | 1 |
| contact / inquiry brief | 4 | 0 | 1 | 8 | 4 | 7 |
| fingerprint / release / before deployment | 1 | 2 | 1 | 2 | 4 | 2 |

Main overlapping blocks: full case-study summaries in bio/projects/FAQ/philosophy; project-by-project claim limitations in projects/boundaries/FAQ/services; AESOL terms in services/FAQ/boundaries; employment/credentials in bio/FAQ/boundaries; general teaching, identity, refusal, availability and confidentiality in boundaries/FAQ/grounding/persona; release and audit instructions in every draft. Useful deliberate redundancy: essential confidentiality/identity, no price or commitment, no invented credential, evidence distinction and anti-over-refusal in always-on behavior and appropriate source. Do not delete these merely because they repeat.

## Compression design and proposed targets
Single authoritative fact owner per domain; concise safety invariant in behavioral block, concrete project facts and caveats in knowledge block, FAQ routes and answer shape without verbatim facts, long maintenance history in docs (not injected). Full injection means cross-references within the six files are available today; future retrieval requires preserving necessary rules in always-on block and retrieving source dependencies. Do not assume cross-references will work after retrieval changes.

| File | Draft chars | Proposed budget | Approach |
|---|---:|---:|---|
| bio | 18251 | 12000 | career dates, credential nuance, competency calibration; remove repeated project descriptions and maintenance |
| philosophy | 22170 | 14000 | preserve every documented distinct position; consolidate 18 illustrations into concise evidence map; retain nuanced skepticism and public-learning costs |
| projects | 18602 | 16500 | retain 14 records, facts, status, links, limitations, historical evidence; collapse common boilerplate |
| services | 15572 | 11000 | retain exact pilot scope, exclusions, fictional example, inquiry flow, pricing and capability/offer distinction; shorten project summaries |
| faq | 21747 | 12000 | retain visitor intents and critical answer requirements, route to authoritative sections; merge overlaps, remove repeated architecture and scope paragraphs |
| boundaries | 34854 | 23000 | preserve all hard/soft rules, identity triggers, pressure, client non-confirmation, over-refusal; consolidate project-specific facts and repeated rationale, keep examples for high-risk cases |
| Total | 131196 | 88500 | aspirational target, not achieved or guaranteed |

Target reduction 42,696 chars (32.5% of drafts); 17.2% below original. These are editorial budgets, not measured removable duplication or token savings. Permit larger files where tests/coverage require them; safety and factual fidelity outrank size. Move maintenance sections, audit provenance, source inventories and rollout instructions to docs. Do not move essential factual content out of runtime without a retrieval mechanism. Keep registry outside current runtime. Avoid rearchitecting retrieval in this release; separate ADR and evidence-based comparison later.

## Evaluation and release plan
1. Approve claim-level corrections C01–C20, verify disputed source details, approve public-safe summaries. Verify live routes using non-generating GET/HEAD and manual playback only when appropriate; do not infer from repo. Credential status can remain dated without blocking.
2. Compress six staged files; check coverage against originals and registry, cross-file terms, heading references, confidentiality and all original philosophy positions. Preserve draft history; record actual measured before/after size. 
3. Stage grounding rules and limited persona/teaching reference fixes, align precedence with src/ask_christopher/prompt.py (knowledge owns facts, behavior owns delivery; hard confidentiality remains binding). Keep assembly order, normalization and two cache boundaries. No retrieval implementation in this release.
4. Revise six obsolete cases and add targeted positive/negative pairs: case-study routing and organizational attribution; public/private prototype access and integration; PRISM not implemented; archived versus approved; historical tests versus current; cache input cost vs total/latency; exact degrees and start dates; credential currency; pilot hours/no rollover/revisions/exclusions; copied inquiry not sent; live link uncertainty; owner opinion vs illustration; no unnecessary hedging for general teaching. Test both false assertions and excessive refusal. Preserve immutable historic artifacts.
5. Prepare coordinated patch and run actual assembler, record exact bytes/hash, update fingerprint expectations intentionally, run python -m pytest -q offline and eval list/replay as applicable. Do not use old outputs as validation of new prompt. No paid live calls without explicit budget approval; estimate targeted cases first. Report failures and unresolved items.
6. Update README, CLAUDE, roadmap active sections and showcase if necessary, keeping historical milestones intact. Manual cPanel upload only after approval, with exact path mapping and hashes. Check GET/HEAD, health fingerprint, static routes, PDF and demos; API generation only with approved budget. Do not claim current test or deployment parity until verified.

## Decision
Do not promote drafts as-is. Proceed with a staged compression and consistency pass, then coordinated tests. No runtime edits or actual compression performed in this audit. No token pricing estimate, live check, paid model evaluation or deployment. 
