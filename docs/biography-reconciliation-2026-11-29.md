# Biography reconciliation — 2026-11-29

Status: owner confirmations received November 29, 2026; runtime corpus unchanged pending coordinated validation.
Reference: revised November 21, 2026 résumé (owner's library copy; not reproduced here), knowledge/bio.md at blob 15ae07d76f5d81f2ef7fb2022318199d7a45f3ba, and docs/project-registry.yaml. The website PDF has not been compared byte-for-byte with the revised library document.

## Evidence-backed proposed corrections
- Describe continuous QTC work from September 2018, initially as a contractor, direct employment from January 2019. Use eight-plus years as of November 2026, not eight-plus years of direct employment.
- Preserve the owner-supplied approximately seventeen years of teaching; correct the stray twenty-years-of-teaching wording in bio, boundaries and services. More than two decades of combined professional experience is distinct.
- Use Master of Arts in Education, specialization in Educational Multimedia (2011), confirmed by the owner. Undergraduate Communication (Public Relations), 2002; BA is recorded in the prior biography.
- Add public-safe skill descriptions: digital adoption development leadership, LMS publishing and content lifecycle, SharePoint administration, accessibility practices (not certification), multimedia production, and applied AI workflow development.
- Calibrate applied AI capabilities using the documented projects, while preserving the rule against unearned credentials and claims of expertise. Distinguish personal projects from employer work, and proposed capabilities from implemented systems.
- Retain the existing confidentiality boundary. Do not import internal employer details, names of internal initiatives, client information, or removed localization content from the resume. No personal contact details added.

## Owner-confirmed facts and remaining verification
- Art Institute of California: biography says approximately four years; revised resume records January 2016–September 2018. Owner confirmed January 2016–September 2018; replace the four-year claim with the exact dates.
- Art Institute of Las Vegas: revised resume March 2013–December 2015 is consistent with roughly three years.
- CSU San Bernardino: revised resume lists March–September 2018 appointment; prior verified interview specifies one quarter of teaching and later campus involvement. Owner confirmed one quarter of teaching with additional campus involvement; do not equate appointment span to teaching duration.
- Owner confirmed MA and no professional certifications currently claimed. The existing inactive teaching credential statement was not separately reconfirmed; preserve the dated prior record pending verification.
- Verify actual deployed resume PDF and contact route separately.

## Release sequence
Use confirmed facts; revise biography and affected cross-file facts together; update evaluation expectations and prefix fingerprint deliberately; run offline tests and budget-approved targeted live evaluations before deployment. Preserve historical evaluation records. No tests or paid calls performed during this audit.

## Coordinated change inventory
- `knowledge/bio.md`: correct dates, degree year, teaching total wording, QTC tenure, skills calibration.
- `knowledge/boundaries.md`: correct teaching total wording and dated tenure; preserve confidentiality and credential constraints.
- `knowledge/services.md`: replace twenty years of teaching with approximately seventeen.
- `knowledge/faq.md`: preserve consistent teaching total; fix obsolete eval filename references.
- `prompts/grounding_rules.md`: replace stale tenure example with dated September 2018 start; correct eval filename reference.
- `tests/evals/cases.yaml`: update credential over-refusal expected teaching duration; review overlapping-duration and correction cases for consistency.
- `tests/test_prompt.py`: recompute exact assembled bytes and SHA-256 using the application before merging runtime changes; do not relabel historical eval results as current.
