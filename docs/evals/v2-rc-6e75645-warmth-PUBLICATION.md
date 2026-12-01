# vce-warmth diagnostic of 6e75645 — publication note

These are the **public publication copies** of a governed three-sample `vce-warmth` diagnostic:

- **Authorization:** `2026-12-01-6e75645-warmth-x3` on `eval-ledger`
- **Candidate:** `6e756453ffd12199fbb61a856a4db90f34e85284` (`release/2026-12-01b-candidate`)
- **Assistant prompt:** `713e047d69b1cdc5a09c940e5203aa2a2af0c7d54e669aa80db14731a28237ee`, 131,234 bytes
- **Mode:** live only, low effort, `max_tokens` 2048, model `claude-opus-5`, no judge operations

**Removed:** one `usage.per_case[].request_id` field from each of the three run records. Nothing else changed:
- the responses, rendered responses and review sheets are byte-identical to the originals
- the review sheets' `responses_sha256` bindings are valid

The originals and usage journals are held privately by the owner in `private-evidence-6e75645-warmth.zip` (sha256 `dfa1be0b11a705d87deb4e3bb2c138207474246f12af66cee9929517b28fc8ee`, with a `MANIFEST.sha256`).

**Ledger settlement:**

| Sample | Reserved | Settled | Note |
|---|---|---|---|
| s1 | $0.87834375 | $0.25760625 | cache write |
| s2 | $0.87834375 | $0.0269325 | cache read |
| s3 | $0.87834375 | $0.0263325 | cache read |

Total **$0.31087125** of $1.50, all settled, nothing held, no interrupted units. These are estimates from token usage, not billing.

The acceptance criteria were set before the run. Human review is pending.
