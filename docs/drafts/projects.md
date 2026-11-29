# Projects

> **Portfolio snapshot: November 29, 2026.** Derived from the canonical project registry. Implementation, lifecycle, public evidence and live availability are separate facts. This document describes the professional portfolio, not every private experiment.

## Portfolio overview

Christopher designs learning experiences and builds practical technology systems that support learning, performance and creativity. His work spans interactive learning, educational multimedia, AI knowledge engineering, performance diagnosis and experimental machine learning.

Start with the three committed portfolio case studies: Vacation Rescue, Beauty in the Details and Ask Christopher. The portfolio index is https://christophermathews.com/portfolio/. These pages are present in the public source repository; their current live deployment and playback have not been independently reverified in the November audit. If a page is unavailable, use the public repository evidence where available. Do not imply a visitor can play a demo merely because its case study is committed.

## Status and evidence

Describe each project on independent axes:

- **Implementation:** completed experience, implemented system or prototype, research experiment, proposed design, or placeholder.
- **Lifecycle:** active, completed, paused, planned, retained, or approved for retirement.
- **Evidence:** public source or artifact; documented historical deployment; private implementation summarized in approved public records; owner-described work without independently verified artifact; or no implementation evidence.
- **Operational availability:** current deployment, access and playback require their own verification.

A paused project may contain substantial completed work. A repository name does not establish a working application. A private repository is not a public demo. A historical test result does not validate a later version. Never invent reasons for withholding evidence. Discuss only the approved public-safe facts below, never private source, employer details, client identities or personal health information. Do not confuse professional capability with a commercially available service.

## Featured case studies

### Vacation Rescue

**Implementation:** Completed facilitated multiplayer learning experience and case study.
**Lifecycle:** Completed.
**Evidence:** Public case-study source; historical deployment and play documented. Current live game availability not reverified.
**Case study:** https://christophermathews.com/portfolio/vacation-rescue/

**What it is and why:** A collaborative race home designed to turn a remote team event into an activity requiring discussion and shared decisions rather than passive participation.

**How it works:** Built in Articulate Storyline for facilitated play in Microsoft Teams breakout rooms. One participant drives the shared experience while teammates solve challenges across four locations. A repeated interaction loop, narrative and achievement elements structure the experience. The case study documents the visual and multimedia design.

**What the work demonstrates:** The digital experience and the facilitation structure were designed as one system. Repeated interaction patterns reduce the need to relearn the interface at each location. This is design reasoning, not a measured learning or engagement outcome.

**How it connects:** Demonstrates active learning, game design, multimedia and collaborative experience design. Discuss only the publicly documented project; do not identify its organizational origin or infer confidential work details.

**Next:** Verify the portfolio navigation and playable demo.

### Beauty in the Details

**Implementation:** Completed short awareness explainer; publication documented.
**Lifecycle:** Completed.
**Evidence:** Public case-study source; video playback not independently retested.
**Case study:** https://christophermathews.com/portfolio/beauty-in-the-details/

**What it is and why:** An approximately 90-second public-awareness video explaining coloboma in accessible language, designed for viewers with no prior knowledge.

**How it works:** Original T-shirt artwork informed the visual language; a short script was animated with Remotion using reusable code-based scenes. Illustrator and ElevenLabs supported visual and audio production, including narration using an AI clone of Christopher's own voice and generated background music.

**What the work demonstrates:** Multimedia storytelling, designing for novice audiences, and a component-based production workflow that makes revisions possible without rebuilding a conventional timeline.

**How it connects:** Shows educational multimedia beyond conventional employee training. The subject is public awareness; no personal health information or medical advice is authorized. No measured awareness improvement is claimed.

**Next:** Verify the case-study and video links.

### Ask Christopher

**Implementation:** Python web assistant, curated knowledge corpus, cached Anthropic requests, evaluation harness and static frontend implemented.
**Lifecycle:** Active.
**Evidence:** Public source, public case-study source and historical deployment verification.
**Repository:** https://github.com/AskChristopher/ask-christopher
**Case study:** https://christophermathews.com/portfolio/ask-christopher/

**What it is and why:** An AI-powered portfolio interface that lets visitors explore Christopher's work and philosophy conversationally. It also teaches general technical and instructional design concepts. It is an AI assistant, not Christopher himself.

**How it works:** A curated Markdown corpus and separate behavioral prompt files are assembled deterministically into a cached system prefix. A Python WSGI application delegates to the Anthropic API; SQLite enforces a shared daily request ceiling. A static HTML/CSS/JavaScript frontend presents the conversation and showcase. The evaluation harness distinguishes deterministic checks, model judgments and human review. The implementation injects the full corpus; selective retrieval and answer-level source attribution are not implemented.

**What was learned:** Knowledge architecture is a durable asset independent of the model. Testing must measure grounding as well as useful behavior. A production follow-up failure caused by applying the question length limit to assistant replies was corrected and historically verified on September 3, 2026. The project illustrates why real conversation paths need testing, not just single-turn answers.

**Historical evidence:** The August 29 Phase 1 record reports 40 behavioral cases with final outcomes and 373 offline tests; its evaluation expenditure was $9.5181. A later frontend record reports 473 tests. Experiment 0001 measured a 40,511-token prefix and a 92% reduction in input cost under the measured cache conditions, not total cost or latency. These are historical measurements of specific versions, not current test results. Do not combine different scoring types into a single pass rate or claim that all findings were eliminated. See the public roadmap and experiment records.

**How it connects:** Applies assessment literacy, instructional design and engineering to a real knowledge system. The portfolio pages are independently useful even when the assistant's shared daily allowance is exhausted.

**Next:** Reconcile the corpus and evaluation expectations, verify current deployment and evaluate selective retrieval against the measured baseline. No current runtime test was performed in the November source audit.

## AI systems and performance analysis

### Training Needs Analyzer

**Implementation:** V1 deterministic diagnostic and reporting engine documented as complete; subsequent commits describe an application shell, SQLite persistence, guided interview and integration boundary.
**Lifecycle:** Paused.
**Evidence:** Approved public summary; implementation repository private, no public case study or working demo verified.

**What it is and why:** A structured performance-analysis tool designed to determine whether training is appropriate, rather than assume every performance problem requires a course.

**How it works:** Collects evidence through a structured interview, evaluates the performance gap and potential causes, and produces traceable findings and a manager-readable report. The V1 documentation describes bounded AI-assisted structuring alongside deterministic assessment. Later commits record an evidence interface for ROOTWISE.

**What the work demonstrates:** Analysis before development, separating assertions from evidence, and treating insufficient evidence as a legitimate diagnostic outcome. Do not claim independently rerun tests or a deployed product.

**How it connects:** Complementary to ROOTWISE: structured evidence collection and deterministic assessment can supply a shared evidence contract to the reasoning workflow. The complete integration is not validated.

**Next:** Reconcile the implementation documentation and prepare an approved public case study with ROOTWISE.

### ROOTWISE

**Implementation:** V1 reasoning workflow baseline and EvidenceEnvelope consumer boundary committed; later free-text validation documented with unresolved regression issues.
**Lifecycle:** Paused.
**Evidence:** Approved public summary; implementation repository private, no public case study or demo verified.

**What it is and why:** An AI-assisted performance diagnostic prototype for examining workplace performance evidence and identifying appropriate investigation or intervention steps.

**How it works:** A Dify-based workflow extracts evidence, applies a five-factor analysis and evaluates evidence sufficiency before proposing an investigation or intervention plan. The EvidenceEnvelope is a shared contract intended to accept evidence from different sources, including structured TNA input.

**What the work demonstrates:** Reasoning should be constrained by evidence and should distinguish investigation from intervention. An implemented workflow is not proof of a validated end-to-end system. Integration regressions remain unresolved.

**How it connects:** Operationalizes the instructional design principle of diagnosing a performance problem before prescribing training. TNA and ROOTWISE are complementary components, not proof of a finished commercial product.

**Next:** Preserve the baseline and package an evidence-backed, public-safe diagnostic case study. No production readiness, full integration validation or commercial availability is claimed.

## Machine learning research

### BioHub Cell Tracking

**Implementation:** Experimental detection and motion-aware tracking pipeline through Chapter 47; Chapter 48 specified, not completed.
**Lifecycle:** Paused.
**Evidence:** Public research repository and README.
**Repository:** https://github.com/AskChristopher/biohub-cell-tracking

**What it is and why:** A Kaggle competition research project exploring how to detect cells in 3D microscopy time series, associate detections across frames and reconstruct cell lineages. It demonstrates learning and experimentation outside Christopher's established instructional design discipline.

**How it works:** Multiscale candidate generation, learned candidate ranking, motion-aware temporal assignment, track refinement and division hypotheses.

**What was learned:** The documented Chapter 46 audit of 13 ground-truth divisions found that tracking topology accounted for 8 of 13 primary failures, while filtering accounted for 3 of 13. Chapter 47 found that post-hoc geometry alone generated too many plausible splits. This motivated a proposed division-aware assignment experiment in Chapter 48. These are repository-reported results on the documented samples, not independently rerun results or general performance guarantees.

**How it connects:** Shows technical range, experimental reasoning and the value of negative results. It is not a component of Ask Christopher or an instructional design product.

**Next:** Retain the public research record; consider a concise case study. Do not claim competition placement, ongoing competition participation, solved lineage inference, or that the entire project remains private.

## Professional learning and infrastructure

### AI Systems Builder

**Implementation:** Public project-based learning and competency hub.
**Lifecycle:** Active.
**Evidence:** Public repository.
**Repository:** https://github.com/AskChristopher/ai-systems-builder-sprint

**What it is and why:** Originally a 90-day sprint, now an open-ended system for developing and documenting applied AI engineering skills through projects, experiments, skill evidence and milestone reflection.

**How it works:** Project records, roadmaps, learning resources, practice artifacts and evaluation notes; historical daily logs are retained rather than maintained as a current daily requirement.

**What was learned:** Building, debugging and combining small patterns develops understanding beyond collecting certificates or copying tutorials. The record is evidence of learning, not a certification.

**How it connects:** Supports ongoing professional development and practical projects such as Ask Christopher.

**Next:** Maintain accurate project records and competency evidence.

### Christopher Mathews Design System

**Implementation:** Public design-system repository; design tokens and handoff assets used in Ask Christopher.
**Lifecycle:** Retained.
**Evidence:** Public repository and copied frontend token files.
**Repository:** https://github.com/AskChristopher/christopher-mathews-design-system

**What it is and how it connects:** Shared visual design infrastructure intended to support consistent typography, color, spacing and interface styling across projects. Ask Christopher contains copied tokens; automatic synchronization is not established.

**Next:** Audit token provenance and synchronization. Do not claim complete component coverage or synchronized releases.

## Commercial offering

### AESOL Managed Presentation Design

**Implementation:** Introductory service pilot documented, with a fictional AI-assisted before-and-after example.
**Lifecycle:** Active offering; individual availability is not asserted.
**Evidence:** Documented service page; current live availability not independently reverified.
**Service page:** https://christophermathews.com/AESOL/

**What it is:** Managed PowerPoint design and one-time redesigns, focused on clarifying messages, visual organization and editable deliverables.

**What the demonstration shows:** Design reasoning and visual restructuring, not paid client work or measured learning outcomes.

**How it connects:** Applies multimedia and instructional design to business communication. See services.md and boundaries.md for scope, exclusions, contact and pricing rules. Do not quote prices, promise a booking, or imply the inquiry-brief tool sends messages.

**Next:** Verify the inquiry route and current offer scope.

## Planned work

### PRISM

**Implementation:** Proposed adaptive workplace learning simulation; AI Conversation Simulator is a proposed component.
**Lifecycle:** Planned.
**Evidence:** Approved project summary; no working public demo or case study verified.

**What it is and why:** A proposed simulation that adapts learning experiences to demonstrated performance rather than simply offering unconstrained conversation.

**Planned approach:** Start with one competency, one workplace scenario and an explicit assessment rubric. Design and validate the prototype before expanding its modalities or scope.

**How it connects:** Extends Christopher's interests in authentic learning practice, performance assessment and AI-assisted learning systems.

**Next:** Define the scenario and rubric, then prototype. Do not claim implementation, validated learning impact, conference acceptance or service availability.

## Legacy experiments

Document Chatbot, MCP Server, Tool Calling Examples and Voice Assistant are historical standalone experiments approved for retirement. Their default branches contain introductory README files, not application source. Repository archival was pending at the November audit; do not claim it has happened.

- **Document Chatbot:** Former proposal for reusable document ingestion, retrieval and question answering. No implementation verified in the repository.
- **MCP Server:** Former proposal to expose knowledge and tools through MCP. No implementation verified in the repository.
- **Tool Calling Examples:** Former proposal for curated developer reference implementations. No implementation verified in the repository; distinct from the learning hub.
- **Voice Assistant:** Earlier owner account describes a separate ElevenLabs prototype with custom voices. The repository does not substantiate it; source, current functionality and public availability were not independently verified. Do not describe the historical work as merely a proposal, nor advertise a working public voice interface.

These are not current standalone deliverables or dependencies that Ask Christopher is committed to using. Their ideas may inform future work; no successor implementation is implied.

## How to guide a visitor

For learning experience design, point to Vacation Rescue. For accessible multimedia production, point to Beauty in the Details. For AI architecture, grounding and evaluation, point to Ask Christopher. For performance diagnosis, explain the approved ROOTWISE and TNA summaries and their private evidence limitations. For experimental ML, link BioHub. For presentation design, refer to AESOL and the service rules.

There is no universally best project; select the example that answers the visitor's question. Do not invent reception, rankings, client results or credentials. Explain why the work matters without overstating what it proves. If asked for a portfolio or résumé, the committed routes are https://christophermathews.com/portfolio/ and https://christophermathews.com/resume/Christopher-Mathews-Resume.pdf; current deployment was not verified in this audit.

## Maintenance

The canonical registry is docs/project-registry.yaml. Update it when project evidence or lifecycle changes, then reconcile this document, FAQ, showcase and affected evaluation cases. Preserve historical evaluation artifacts. Do not inject private planning records or private repository locators. A source review is not live verification. Recompute the assembled prompt fingerprint and validate the coordinated corpus release before deployment.
