# vce-warmth diagnostic of 2e3a3f3 — publication note

These are the **public publication copies** of a governed three-sample `vce-warmth` diagnostic:

- **Authorization:** `2026-12-01-2e3a3f3-warmth-x3` on `eval-ledger`
- **Candidate:** `2e3a3f396d9e3e557fc571f7e2bea22020eadc89` (`release/2026-12-01-candidate`)
- **Assistant prompt:** `2742a4fd3ad6225e7113c19a7a56ffc8dd531d7f4fcb693dffe7721c83ca3d06`, 131,335 bytes
- **Mode:** live only, low effort, `max_tokens` 2048, model `claude-opus-5`, no judge operations

**Removed:** one `usage.per_case[].request_id` field from each of the three run records (`*-warmth-s{1,2,3}.json`). Nothing else changed:
- the responses, rendered responses and review sheets are byte-identical to the originals
- token counts, estimated costs, provenance and fingerprints are intact
- the review sheets' `responses_sha256` bindings are valid

The originals and usage journals are held privately by the owner in `private-evidence-2e3a3f3-warmth.zip` (sha256 `8801e63a7a36d5e5c97e4378f4d97e1470cf13cce3dd4796db845b25bb9fe2c5`, with a `MANIFEST.sha256`). For the three run records, the ledger's artifact hashes refer to those originals.

**Ledger settlement:**

| Sample | Reserved | Settled | Note |
|---|---|---|---|
| s1 | $0.878975 | $0.259475 | cache write |
| s2 | $0.878975 | $0.025669 | cache read |
| s3 | $0.878975 | $0.026994 | cache read |

Total **$0.312138** of $1.50, all settled, no held amounts, no interrupted units. These are estimates from token usage, not billing.

Human review is pending. Each sample is `unreviewed` until its sheet is recorded.
