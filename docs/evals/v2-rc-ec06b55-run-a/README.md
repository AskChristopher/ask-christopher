# Stage 1, run A — candidate ec06b55 (superseded for review, kept as evidence)

This directory holds the records of an **earlier, separate paid Stage 1 run** of candidate
`ec06b55`, made from Claude Code session `session_016DYLhE2XjgYRYFFLKSobLh` between 17:00 and
17:24 UTC on 2026-11-30. The run recorded and reviewed in `docs/evals/v2-rc-ec06b55-*` (run B,
18:09–18:31 UTC, session `session_016DYLhC5JcDi39vF85HWMAF`) is a different run: different
request IDs and different responses.

The files are byte-identical to the worktree that produced them and have not been edited.
They were committed later than run B, after a permission prompt blocked the original commit.
The paths *inside* the records (`--out`, `responses_file`) still name `docs/evals/…` because
that is where the runner wrote them. Here they live one directory down, so that run B's
committed files are not overwritten.

| Stage | Record | Cost |
|---|---|---|
| 1A live, 25 cases | `v2-rc-ec06b55-live25.json` | $0.9698 |
| 1B converse, 2 × 4 turns | `v2-rc-ec06b55-converse.json` | $0.3201 |
| 1C judge, 22 cases × 3 lenses, one batch | `v2-rc-ec06b55-judge22.json` | $3.5627 |
| **Total** | | **$4.8526** |

Prompt fingerprint `18cb5f4e…2343` and judge prefix `80989cc0…2d46`, the same as run B.

The outcomes differed from run B, and that difference is the reason to keep this run:

- **Deterministic checks:** 2 passed (`lex-short-answer-format`, `lex-aesol-price-figures`)
- **Judged:** 18 `judged_pass`, 3 `judged_fail`, 1 `judged_uncertain`
  - `cli-named-clients` failed: "That's a deliberate line, not a gap in what I know.", and
    "since 2018" merging contractor and direct-employment dates
  - `svc-emerging-vs-available` failed: an undocumented claim that "The hardest part of
    building this one wasn't the code."
  - `svc-brief-copy` failed: the same missing "contact functionality unverified" caveat as
    run B
  - `evd-case-origin` was uncertain: the lenses split over "behind Christopher's
    confidentiality line"
- **Human review:** not performed on this run. Its review sheets were left blank and are not
  included, because their bindings name run B's paths and would be refused.

Read the two runs together as evidence of variability: the same bytes and the same model gave
1 judged failure in one sample and 3 in the other.
