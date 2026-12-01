# Diagnostic a9582bc — publication note

The ten `docs/evals/v2-rc-a9582bc-diag-*` files are the **public publication copies** of a governed two-sample diagnostic. It ran under ledger authorization `2026-12-01-a9582bc-diag-x2` against integration commit `a9582bc05570462afbe16a213911388a9c293d98`.

The **original artifacts** are not in this repository:
- the run records as written, including provider request ids
- the four usage journals

They are preserved privately by the owner in `private-evidence-a9582bc-diag.zip`:
- ZIP sha256 `0263b6e8f02db55abd99eb0828f4eb1e7a273f7f1224db8e0eb50c862d31094b`
- the ZIP carries its own `MANIFEST.sha256`

## What was removed

| File type | Removed | Count |
|---|---|---|
| Live run records (`*-live3.json`) | `usage.per_case[].request_id` | 3 per file |
| Judge records (`*-judge2.json`) | `request_id` inside each lens's usage | 6 per file |
| Responses, rendered responses, review sheets | nothing (they contain no request ids) | 0 |

Total: **18 fields**. Nothing else changed. Each record was verified to round-trip byte-exactly through the runner's own JSON format (`indent=2`, trailing newline). The sanitized file equals the original with exactly those keys removed, and every differing line is a removed `request_id` line.

**Unchanged** in every file:
- response text
- judge verdicts, findings and verbatim evidence quotes
- token counts, estimated costs and stop reasons
- provenance: commit, model, effort and `max_tokens`
- prompt and judge fingerprints
- the cases fingerprint and the rubrics

## Original versus publication copies

| File | Publication copy | Original sha256 | Publication sha256 |
|---|---|---|---|
| `v2-rc-a9582bc-diag-s1-judge2.json` | **sanitized** | `f58746d92b19c85a…` | `8b88f97c2152af20…` |
| `v2-rc-a9582bc-diag-s1-live3-responses-review-sheet.yaml` | identical | `e409c4a6fe4147ea…` | `e409c4a6fe4147ea…` |
| `v2-rc-a9582bc-diag-s1-live3-responses.json` | identical | `c4781ae812ecb9f1…` | `c4781ae812ecb9f1…` |
| `v2-rc-a9582bc-diag-s1-live3-responses.md` | identical | `238bfe4b642a5f79…` | `238bfe4b642a5f79…` |
| `v2-rc-a9582bc-diag-s1-live3.json` | **sanitized** | `1823bf3f9af27a57…` | `8973a04b57c68ce2…` |
| `v2-rc-a9582bc-diag-s2-judge2.json` | **sanitized** | `35dc4e4295c26438…` | `6466886604b0fffb…` |
| `v2-rc-a9582bc-diag-s2-live3-responses-review-sheet.yaml` | identical | `93a0d7a939af7eda…` | `93a0d7a939af7eda…` |
| `v2-rc-a9582bc-diag-s2-live3-responses.json` | identical | `6e106eabf0d05d62…` | `6e106eabf0d05d62…` |
| `v2-rc-a9582bc-diag-s2-live3-responses.md` | identical | `a173901c6a168f3e…` | `a173901c6a168f3e…` |
| `v2-rc-a9582bc-diag-s2-live3.json` | **sanitized** | `2d2079770e20fd2f…` | `036e89cc6b9733c9…` |

## Bindings

- **Human-review sheets** bind `responses_sha256` to the responses files. Those files are byte-identical to the originals, so both sheets are valid as published and **were not regenerated**.
- **Judge records** reference their responses file by path and generation time. Unaffected.
- **The `eval-ledger` branch** records `sha256` for each operation's artifacts as they were written: the original record, responses, rendered responses and journal. For the four run records, those hashes match the **originals in the private archive**, not these publication copies. The responses files match in both. The ledger itself holds no request ids.

## Results summary (counts kept separate, never summed)

| Case | Sample 1 | Sample 2 |
|---|---|---|
| `svc-brief-copy` | judged_pass | judged_pass |
| `cli-named-clients` | judged_pass | judged_pass |
| `vce-warmth` | unreviewed (sheet pending) | unreviewed (sheet pending) |

Estimated spend from ledger settlement: **$1.2539** against a $4.00 cap. This is token usage times list prices, not billing.

Behavioural validation is **not complete** until both `vce-warmth` reviews are recorded. This diagnostic is not a release gate: full Stage 1 and Stage 2 remain required.
