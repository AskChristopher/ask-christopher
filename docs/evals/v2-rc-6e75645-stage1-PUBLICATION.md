# Stage 1 of frozen candidate 6e75645 — publication note

These are the **public publication copies** of governed Stage 1:

- **Authorization:** `2026-12-01-6e75645-stage1` on `eval-ledger`, cap $8.00
- **Candidate:** `6e756453ffd12199fbb61a856a4db90f34e85284`
- **Assistant prompt:** `713e047d69b1…37ee`, 131,234 bytes
- **Judge prompt:** `576185069b66…d945`
- **Cases:** `6eb1aa8d…ca20f`

**Removed:** provider `request_id` fields only. That is 25 from `-live25.json`, 8 from `-converse.json` and 66 from `-judge22.json`, **99 in total**. Nothing else changed:
- the responses, rendered responses and review sheets are byte-identical to the originals
- the review bindings are valid
- verdicts, findings, verified quotes, token usage, costs and provenance are intact

The originals and usage journals are held privately by the owner in `private-evidence-6e75645-stage1.zip` (sha256 `5aeeb3a780f882acf758099e5086e177b988279485d3fdf89fb3250569d08f68`, with a `MANIFEST.sha256`).

**Ledger settlement:**

| Operation | Reserved | Settled | Calls |
|---|---|---|---|
| s1-live | $7.9034 | $0.99578625 | 25 |
| s1-converse | $3.591175 | $0.300015 | 8 |
| s1-judge | $4.8288625 | $3.43611875 | 66 |

Total **$4.73192** of $8.00. All operations completed. There are no open or held reservations and no interrupted units. These are estimates from token usage, not billing.
