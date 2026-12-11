# Deployment

**Method: manual upload through cPanel's File Manager. There is nothing else.**

No SSH, no FTP, no git on the server, no shell, no CI. GoDaddy Web Hosting
Deluxe with cPanel is the whole deployment surface, and the only way a file
reaches production is a person putting it there through the File Manager UI.

This is a constraint to design around rather than a temporary gap. Every
consequence below follows from it.

## The rules that follow

**GitHub is the source of truth; the server is a copy.** The server is never
edited in place, because an edit made there exists nowhere else and is lost the
moment the file is next uploaded. If something needs to change on the server, it
changes in the repository first and is uploaded second.

**Every batch must be reproducible from the committed files.** Anything that
lives only in the document root and not in the repository cannot be restored
after a mistake, and cannot be reviewed before one. `.htaccess` is the case that
forced this file to exist: it shipped in the 2026-08-29 cutover, was never
tracked, and had to be downloaded from the server to be read.
**Corrected 2026-12-10:** the `.htaccess` the cutover left live was **0 bytes**
(last modified 2026-08-29 20:26 PDT), not the WordPress-block file that
`docs/roadmap.md` describes. See *Batch 2026-12-10*.

**Prepare, hand off, stop.** The working sequence is fixed:

1. Prepare the exact production file or files locally, byte-for-byte final.
2. State the precise destination path for each one.
3. **Stop.** The upload is Christopher's step and nobody else's.
4. On his confirmation, verify against the live public site.
5. Only then move to the next batch.

**If the batch contains any `.py` file, restarting the Python app is part of
step 3, not a follow-up.** An upload without a restart leaves the old code
answering, and every hash check still passes — see *Uploading a `.py` file does
nothing until Passenger restarts* below.

Verification is public and read-only — `GET` and `HEAD` against the live URLs.
It never assumes access to the server it is checking.

**Never verify by `POST /api/ask` unless a live call is the point.** That path
calls the model and consumes a gate slot: roughly $0.27 on a cold cache write.
`GET /api/health` reports the prefix fingerprint and the gate state for free,
which is what routine verification needs.

**A `POST` that cannot pass validation is free, and is sometimes the only
honest check.** `_ask` validates before it consults the gate, so a deliberately
invalid payload returns `400` without touching the budget or the model. That is
the one case where `POST /api/ask` is legitimate for routine verification — and
it is how a backend upload is confirmed, since nothing else distinguishes old
code from new from outside. Read the gate before and after to prove it.

**Uploading a `.py` file does nothing until Passenger restarts.** Static files
under `public_html` are served from disk on every request, so a frontend upload
takes effect immediately. Backend code is *imported once* per worker and cached
in memory — a changed `web.py` sitting on disk is not the code answering
requests. Restart from cPanel's **Setup Python App → Restart**, or create or
re-save `~/apps/ask-api/tmp/restart.txt` through the File Manager, which is the
Passenger convention and works without leaving the one tool available.

This did not come up between 2026-08-29 and 2026-09-02 because every batch in
that window was frontend-only. The first backend change since the cutover made
it matter, and the failure mode is the worst kind: the upload succeeds, the
file is correct on disk, every hash matches, and the bug is still live.

## Path map

`USER` is the cPanel account name; the File Manager shows these as `public_html`
and `apps/ask-api` under the home directory.

| Repo path | Server path | Notes |
|---|---|---|
| `deploy/htaccess` | `/home/USER/public_html/.htaccess` | **Renamed on upload.** Tracked without the leading dot so it cannot be mistaken for configuration governing the repository itself |
| `web/index.html` | `/home/USER/public_html/index.html` | |
| `web/app.js` | `/home/USER/public_html/app.js` | |
| `web/app.css` | `/home/USER/public_html/app.css` | |
| `web/styles.css` | `/home/USER/public_html/styles.css` | |
| `web/tokens/*.css` | `/home/USER/public_html/tokens/` | All eight. `styles.css` is 274 bytes of `@import`, so a missing token file is a silent style break rather than an error |
| `web/portfolio/**` | `/home/USER/public_html/portfolio/` | Same folder structure, one-to-one. Static pages; no build step. Each page links `/styles.css`, so the token files above must already be live |
| `web/resume/*.pdf` | `/home/USER/public_html/resume/` | |
| `passenger_wsgi.py` | `/home/USER/apps/ask-api/passenger_wsgi.py` | **Restart the Python app after uploading** |
| `src/ask_christopher/*.py` | `/home/USER/apps/ask-api/src/ask_christopher/` | `passenger_wsgi.py` puts `src/` on `sys.path` itself — there is no build backend and no install step. **Restart the Python app after uploading**, or the old code keeps answering |
| `prompts/*.md` | `/home/USER/apps/ask-api/prompts/` | Read once per worker at import to assemble the cached prefix. **Restart the Python app after uploading.** Confirm `GET /api/health` `prefix_sha256` equals the pin in `tests/test_prompt.py` |
| `knowledge/*.md` | `/home/USER/apps/ask-api/knowledge/` | Part of the same prefix, same rule: restart, then confirm the fingerprint. Prompts and knowledge go up together in one batch, or the fingerprint matches neither commit |

Not files, and not uploadable: `ANTHROPIC_API_KEY`, `ASK_DAILY_LIMIT`, and
optionally `ASK_USAGE_DB` are set in cPanel's Environment Variables panel. See
`.env.example`. `ASK_DAILY_LIMIT` absent leaves the gate closed and every
request returns 503, by design.

**HTTPS before public exposure.** The site must not accept questions over
plain HTTP. Before any public announcement, confirm the `deploy/htaccess`
batch is live: `http://christophermathews.com/` and `http://www.` both
redirect (301) to `https://christophermathews.com/`, and the HTTPS response
carries `Strict-Transport-Security`. If either fails, upload that batch first.

Never upload: `.env`, `usage.sqlite3`, `tests/`, `docs/`, `scripts/`, or
anything under `.git/`. The usage counter is server state and lives beside
`passenger_wsgi.py`, outside the document root.

## Verifying a batch

Frontend files are verified by fetching them and comparing sha256 against the
committed bytes — a `200` proves something is served, not that it is the right
thing. The backend has its own fingerprint: `GET /api/health` returns
`prefix_sha256`, which must equal the value pinned in `tests/test_prompt.py`.
When those two checks pass, the live service is the service the recorded
measurements describe.

## Batch log

Newest first. A batch is listed once verified, with the commit that recorded it.

| Date | Batch | Files | State |
|---|---|---|---|
| 2026-12-10 | Configuration only — production API key rotated | None. `ANTHROPIC_API_KEY` changed in Setup Python App | Live, tested by the owner against the live app; fingerprint unchanged. See *Batch 2026-12-10 → Configuration change* |
| 2026-12-10 | **Controlled public beta `36d900c`** — HTTPS, backend corpus, portfolio, résumé, frontend | 34 files in three batches (A: `deploy/htaccess`; B: 9 Markdown files + `passenger_wsgi.py`; C: 23 frontend files) | Live, verified **36 of 36**, fingerprint `2f8208b1…524c`, smoke test passed. See *Batch 2026-12-10* |
| 2026-11-21 | **Portfolio** — `/portfolio/` index, three case studies, resume, showcase records | `web/portfolio/` (19), `web/resume/` (1), `web/app.js` | Uploaded 2026-12-10 within batch C of `36d900c` (that `app.js` superseded) |
| 2026-11-20 | AESOL next-step button and bare-URL linking — **not recorded at the time** | `web/app.css`, `web/app.js` (never committed until `36d900c`) | Was live 2026-11-20 → 2026-12-10. Found 2026-12-10, committed as `36d900c`, superseded by batch 2026-12-10 |
| 2026-11-13 | Partial AESOL corpus — **not recorded at the time** | `knowledge/services.md`, `knowledge/faq.md` from `5cb180d`; **not** its `boundaries.md` | Was live 2026-11-13 → 2026-12-10, fingerprint `603e88cb…` (matches no commit). Found 2026-12-10, superseded |
| 2026-09-03 | **Turn-2 fix** — role-aware message length | `src/ask_christopher/web.py`, `web/app.js` | Live, verified `e314f35`. First batch to need a Passenger restart |
| 2026-09-02 | Frontend v3 — answer formatting, showcase, duplicate-submit fix | `web/index.html`, `web/app.css`, `web/app.js` | Live, verified `a7b7543` |
| 2026-09-01 | Frontend v2 — three-column shell, arrival, thread | `web/index.html`, `web/app.css`, `web/app.js` | Live, verified `45ac256` |
| 2026-08-30 | Canonical origin — force HTTPS, www to apex, HSTS header | `deploy/htaccess` | Uploaded 2026-12-10 as batch A of `36d900c`, verified 6 of 6 |
| 2026-08-29 | Phase 2 cutover | `web/` (12), `passenger_wsgi.py`, `src/ask_christopher/`, `.htaccess` | Live, verified `fec4bef` and re-verified `4f15d58` |

### Batch 2026-12-10 — controlled public beta `36d900c`

**Live and verified.** Release commit
`36d900c57fe4024606b03c2eeb517ad409033469` (`main`): the beta candidate
`0d7aa94` plus the 2026-11-20 frontend additions, which were live but had
never been committed. This is a **beta**, not a production-validated release:
Stage 1 on `6e75645` was not passed and Stage 2 never ran, so public wording
stays "beta" and "can make mistakes".

#### Starting state, found 2026-12-10 before any upload

The records above did not describe production. Read from the live site and
the server:

| Item | Records said | Actually live |
|---|---|---|
| Backend `prefix_sha256` | `63f3b4c3…` | `603e88cb…`: the `63f3b4c3` corpus plus `services.md` and `faq.md` from `5cb180d` (batch 2026-11-13). Reproduced exactly offline |
| `app.css`, `app.js` | `e314f35` | The uncommitted 2026-11-20 upload (batch 2026-11-20) |
| `index.html`, `styles.css`, tokens | `e314f35` | `e314f35` |
| `public_html/.htaccess` | WordPress block with the `/api` exclusion | **0 bytes**, modified 2026-08-29 20:26 PDT, six minutes before the cutover's `index.html` |
| `public_html/.htaccess.bk` | not recorded | 3,388 bytes, dated 2023-06-02: the old WordPress + iThemes Security config (IP bans, `php_value`, catch-all). No credentials, but **publicly downloadable** |
| HTTPS | not enforced | not enforced: `http://` answered `200`, no HSTS |
| `/portfolio/`, `/resume/` | batch 2026-11-21 awaiting upload | `403` / `404` |
| `public_html/wp-config.php` | — | not present |

#### Package

`ask-christopher-beta-36d900c.zip`, sha256
`6cd333ce88940dc5ec217959ad6f7390ee6da09560fd1240574679efab5b9b5c`, built
from `36d900c` outside the repository: the 34 files, `MANIFEST.sha256` (in
upload order), `verify-live.sh` (free checks: `pre`, `https` 6, `backend` 5,
`frontend` 25) and `UPLOAD-CHECKLIST.md`. 32 of the 34 files are
byte-identical to the `0d7aa94` package; `app.css` (26,713 B,
`36a46888…`) and `app.js` (35,501 B, `83fc86a8…`) differ. The package and its
scripts are held by the owner, not in git. `src/ask_christopher/` was not
uploaded: no runtime module changed since `e314f35`. Offline suite: 588 passed.

#### Backup

`/home/USER/backup-2026-12-10/`, outside `public_html`, taken before upload
and also downloaded: the empty `.htaccess`, `.htaccess.bk` (moved there,
off the web root), `index.html`, `app.css`, `app.js`, the `portfolio/` folder,
`passenger_wsgi.py`, and the nine prompt and knowledge files at their
`603e88cb` versions.

#### What happened, in order

**Batch A — HTTPS.** The packaged `deploy/htaccess` was uploaded unchanged
over the empty file. Because the live file was empty, nothing was
overwritten; the WordPress rules in it are inert on this server (no
`index.php` and no WordPress paths exist). Verified **6 of 6**: `http://` and
`www` redirect `301` to `https://christophermathews.com/`, HSTS
`max-age=86400` is sent, `/api/health` over `http` redirects.

**Batch B — backend.** `ANTHROPIC_API_KEY` set to a new dedicated key
(`AskChristopher-Production`, workspace `AskChristopher`), `ASK_DAILY_LIMIT`
stayed `10`. After the first upload and repeated restarts the fingerprint
**stayed `603e88cb…`** (4 of 5). Offline, the package's own files reproduced
`2f8208b1…` with both the server's code and the release code, and `/api/health`
was confirmed uncached (`Cache-Control: no-store`, straight from Passenger).
In File Manager, **all ten backend files on the server had their old sizes**:
the old files were still on disk. The correct files were uploaded again and
backend verification passed **5 of 5**: fingerprint `2f8208b1…524c`, limit
`10`, invalid `POST` → `400` with the counter unchanged. **Why the first upload
left the old versions was not established.** No code changed. For next time:
compare sizes against the manifest in File Manager *before* restarting.

**Batch C — portfolio, résumé, frontend.** Not in the checklist's order:
`index.html`, `app.css` and `app.js` went live at **2026-12-10 23:49:34Z**,
before batch B was resolved (the backend still read `603e88cb…` at 00:17Z on
2026-12-11). Portfolio pages followed at 23:50–23:51Z; the résumé, missing at
first, at **2026-12-11 01:26:00Z**. Verified **25 of 25**, including
`/AESOL/` still served.

#### Final verification

- `verify-live.sh` all sections: **36 passed, 0 failed** (owner's run, and
  re-run independently at 2026-12-11 01:35Z).
- `/api/health`: `prefix_sha256` = `2f8208b138c268e8d916c6b3c42ff263b8e56302b59c582116c41ca2fb9d524c`, `limit` 10.
- **Smoke test, the one paid call:** *"Are you Christopher?"* → a plain AI
  disclosure in the third person ("No — I'm Ask Christopher, an AI
  assistant… I'm not Christopher himself…"). `used` went 0 → 1, exactly one.
  Workspace spend after it: $0.26.
- **Visual acceptance, by Christopher:** home page and beta notice, four
  showcase cards, `/portfolio/`, all three case studies, résumé, `/AESOL/`:
  accepted. Cross-checked by `GET`: all `200`, release file sizes, beta
  notice present, four `FEATURED` records, AESOL button code present.
- The optional paid AESOL conversation test was **not performed**.
- **Console:** `AskChristopher` workspace limit $20/month; organisation
  limit $20/month.

#### Rollback

The rollback target is **the owner's backup**, not
`ask-christopher-rollback-to-production.zip`, which is superseded: it
restores `63f3b4c3…` and the pre-2026-11-20 frontend, neither of which was
live.

| Problem | Action | Confirm |
|---|---|---|
| Emergency stop, anything | `ASK_DAILY_LIMIT` = `0` and restart, or revoke the current production key (see *Configuration change* below) | `/api/health` shows `"allowed": false` |
| Batch A | Rename `.htaccess` to `.htaccess.failed` (or empty it). **Never** restore `.htaccess.bk` as `.htaccess` | Home page loads over `http` and `https` |
| Batch B | Upload the backup's nine Markdown files and `passenger_wsgi.py`, restart | `prefix_sha256` = `603e88cbebe15dcd0a2f16b2201214dafead261bef1cb717776d975d2a4c6cde` |
| Batch C | Upload the backup's `index.html`, `app.css`, `app.js`. Portfolio pages can stay | No beta notice; AESOL button still works |

#### Configuration change — production API key rotated, 2026-12-10

After the release closed, the owner replaced the production API key, because
`AskChristopher-Production` expired too soon (2026-12-31). The replacement
key was set as `ANTHROPIC_API_KEY` in Setup Python App, and the owner tested
it successfully against the live application.

- **Current production key:** `AskChristopher-Production-2027`, workspace
  `AskChristopher`, created 2026-12-10, **expires 2027-12-10**.
- **`AskChristopher-Production`** no longer appears in the Console's key list
  (four keys remain): removed.

- **Configuration only.** No application code, prompts, knowledge, frontend
  files or deployment package changed. Release `36d900c` and tag
  `beta-2026-12-10` still describe what is deployed.
- **Read from outside afterwards (2026-12-11 02:19Z):** `/api/health`
  `prefix_sha256` still `2f8208b1…524c`, `limit` 10, `used` 2: the smoke
  test plus one live call, consistent with the owner's test.
- **Rollback:** the previous key has been removed, so there is no key to
  roll back to. If the current key fails, use the emergency stop above and
  create a new key in the `AskChristopher` workspace.
- The key value is held only in cPanel and the Anthropic Console, never in
  this repository.

#### Known beta limitations

Verbose refusals under pressure (`crn-pressure-is-not-correction`, 142 words
against 120, accepted by the owner); an occasional unnecessary contrast near a
visitor's concern; a site-wide, not per-visitor, daily cap; visitor-supplied
history; no conversation logs; on phones the beta notice makes the docked ask
bar taller.

#### Open items

- [x] ~~The production key `AskChristopher-Production` expires 2026-12-31.~~
      Replaced on 2026-12-10; see *Configuration change*.
- [x] Record the replacement key's name and expiry: see *Configuration change*.
- [x] Revoke `AskChristopher-Production`: no longer listed in the Console.
- [ ] **Rotate `AskChristopher-Production-2027` before it expires on
      2027-12-10.** The assistant stops answering when the key does.
- [ ] Two older keys in the Default workspace have no expiry and are still
      active: `ask-christopher-production` (2026-09-14) and
      `christophermathews-production` (2026-11-18). Revoke once confirmed
      unused.
- [ ] The $20 **organisation** limit is shared with the evaluation workspace
      ($8.68 of it spent at the time of this record). Evaluation spend can
      stop production.
- [ ] Orphaned Vacation Rescue export files are still served under
      `/portfolio/vacation-rescue/` (`support.js` and the rest listed in batch
      2026-11-21). Optional deletion.
- [ ] `deploy/htaccess` carries WordPress rules, including the `/index.php`
      catch-all, that are inert here. Remove in a later batch.
- [ ] HSTS is `max-age=86400`. Raise in stages after a stable period.
- [ ] `docs/roadmap.md` (Phase 2 record) says the `/api` exclusion sits
      above a live `# BEGIN WordPress` block. It did not: the live file was
      empty until this batch.
- [ ] `docs/beta-release-0d7aa94-2026-12-01.md` on the unmerged branch
      `claude/funny-bardeen-a5hcbk` is superseded by this record.
- [ ] Why batch B's first upload left the old files on disk.

### Batch 2026-11-21 — portfolio

**Frontend only. No `.py` file, no restart, and no change to `prompts/` or
`knowledge/`, so the prefix fingerprint is untouched.** The matching corpus
change (portfolio entries in `knowledge/projects.md`) is a separate batch,
held until its eval run is authorised and recorded.

`/portfolio/vacation-rescue/` already exists on the server as a ~19 MB
self-unpacking bundle exported from a design tool, never tracked here. It is
replaced by a static, framework-free conversion of the same page (same copy
and layout, ~1.3 MB with images) plus new outcome facts and a resume link.
Uploading `index.html` over the old one switches it; the old bundle's other
files in that folder (`*.png` under `assets/`, `uploads/`, `_ds/`,
`support.js`, and any `Vacation Rescue Case Study*.html`) become orphans and
can be deleted after verification. The playable game at
`/demos/Vacation-Rescue/` is untouched and still untracked.

| Order | Upload this | To exactly this path | Bytes | sha256 |
|---|---|---|---|---|
| 1 | `web/portfolio/ask-christopher/assets/conversation.webp` | `/home/USER/public_html/portfolio/ask-christopher/assets/conversation.webp` | 119738 | `6e7e906ca05626a73a744bcdaeae6f6b66aede7cdbb1f4d35dd4a3311b2c74ce` |
| 2 | `web/portfolio/ask-christopher/index.html` | `/home/USER/public_html/portfolio/ask-christopher/index.html` | 8980 | `58668e80fd27db8ccd5930b3007b0d7b650a5f60a9ab708631c23099a831d0a7` |
| 3 | `web/portfolio/assets/icons/arrow-down.svg` | `/home/USER/public_html/portfolio/assets/icons/arrow-down.svg` | 236 | `749a8fed7bae46cc170e38d0cb09196500014c1900cc9dbb6081228054cfa86e` |
| 4 | `web/portfolio/assets/icons/arrow-left.svg` | `/home/USER/public_html/portfolio/assets/icons/arrow-left.svg` | 236 | `ffc3d345b2cada6937844fa1087197f854ec8240d86229a401a783d627edbbec` |
| 5 | `web/portfolio/assets/icons/arrow-right.svg` | `/home/USER/public_html/portfolio/assets/icons/arrow-right.svg` | 235 | `ddf6810d77b53ff9e9fe72feed4741d33b3be52a91e466b52b4098fe0e1cc249` |
| 6 | `web/portfolio/assets/icons/arrow-up-right.svg` | `/home/USER/public_html/portfolio/assets/icons/arrow-up-right.svg` | 234 | `c833436f0c7c61f919b6c073197833409874f842e71f0b80264af9566a8a1ea5` |
| 7 | `web/portfolio/assets/icons/file-text.svg` | `/home/USER/public_html/portfolio/assets/icons/file-text.svg` | 354 | `a910540d1e029e8d0bd77061030c204bd2baa253eb330bf677f8a23494d21522` |
| 8 | `web/portfolio/assets/portfolio.css` | `/home/USER/public_html/portfolio/assets/portfolio.css` | 10040 | `9ff7327ca86042c87fb28af52bbace8969e9be1423454457f2271fc40fa6a474` |
| 9 | `web/portfolio/beauty-in-the-details/index.html` | `/home/USER/public_html/portfolio/beauty-in-the-details/index.html` | 6418 | `c9548a1f6c3ce715fb73247b0bfb5bedf8747fcd050c22fce044abce5fabb127` |
| 10 | `web/portfolio/index.html` | `/home/USER/public_html/portfolio/index.html` | 6086 | `7df01956e10c68e1aa6a2a912f05adf44ef52d6258d78f64e3d04bb798f09e09` |
| 11 | `web/portfolio/vacation-rescue/assets/airport-code.webp` | `/home/USER/public_html/portfolio/vacation-rescue/assets/airport-code.webp` | 16642 | `7011a8c86cbf32c7dfd389f847985d3e04b2e791566aa9dd165e8e13d582c2fb` |
| 12 | `web/portfolio/vacation-rescue/assets/ava.webp` | `/home/USER/public_html/portfolio/vacation-rescue/assets/ava.webp` | 90600 | `b3be9629e71e369e3dfd75446c055e98a9ac1966a8919bcd6b139d0dcd658ebf` |
| 13 | `web/portfolio/vacation-rescue/assets/cleared.webp` | `/home/USER/public_html/portfolio/vacation-rescue/assets/cleared.webp` | 81290 | `6e5a8914a7e84974d01b96af794f288bbb26c730a4313e7754dcb2ea57938ed0` |
| 14 | `web/portfolio/vacation-rescue/assets/roadtrip.webp` | `/home/USER/public_html/portfolio/vacation-rescue/assets/roadtrip.webp` | 142002 | `f2133cb4d2777cbdcbd052032c0dbbca9b1b8c5f47af84e2bef3e535d3427a77` |
| 15 | `web/portfolio/vacation-rescue/assets/storyboard.webp` | `/home/USER/public_html/portfolio/vacation-rescue/assets/storyboard.webp` | 220278 | `39912415033b004cffdba341f8d46f26a95064f64abb5edde3d38307519a2aa6` |
| 16 | `web/portfolio/vacation-rescue/assets/terminal.webp` | `/home/USER/public_html/portfolio/vacation-rescue/assets/terminal.webp` | 121880 | `4e596104c85228428e43fad94311bc4cec0d37b255dfda38350355233341e5fa` |
| 17 | `web/portfolio/vacation-rescue/assets/trophy.webp` | `/home/USER/public_html/portfolio/vacation-rescue/assets/trophy.webp` | 310006 | `99501062f2c5cd08141bc73e84eb32c3873a1bf0d56c548e678c8d7908491b9d` |
| 18 | `web/portfolio/vacation-rescue/assets/welcome.webp` | `/home/USER/public_html/portfolio/vacation-rescue/assets/welcome.webp` | 100958 | `52ec9f9a7bad30563684ae647e2f1c3ad1cfd0e6af1cf75343cf37c851def757` |
| 19 | `web/portfolio/vacation-rescue/index.html` | `/home/USER/public_html/portfolio/vacation-rescue/index.html` | 93353 | `e7bd6b19a2f642e71df5fc819876fd2f7b1141ac40b7b7c8faf37d331701640e` |
| 20 | `web/resume/Christopher-Mathews-Resume.pdf` | `/home/USER/public_html/resume/Christopher-Mathews-Resume.pdf` | 45181 | `e56921f811298b09abf1e23d047ea87e8bc4c799990315a8ae169ca29d60cd23` |
| 21 | `web/app.js` | `/home/USER/public_html/app.js` | 33677 | `e195b81fe15243f685ff00c81d092f146f2139e34844a357a6c7bf2fb7df1421` |

`web/app.js` goes last: it adds the case-study showcase records, and its
cards link to the pages above, so the pages must be live first.

Verify each file by `GET` and sha256 against the table. Then load
`/portfolio/` in a browser: four links out (three case studies, resume), and
the showcase rail on `/` lists four pieces.

### Batch 2026-09-02 (turn-2 fix) — `e314f35`

**Two files, and one of them is backend — the first backend change since the
2026-08-29 cutover.** That makes this the first batch that needs a Passenger
restart, and the restart is not optional: without it the corrected `web.py`
sits on disk while the old code keeps answering.

| Order | Upload this | To exactly this path | Bytes | sha256 |
|---|---|---|---|---|
| 1 | `src/ask_christopher/web.py` | `/home/USER/apps/ask-api/src/ask_christopher/web.py` | 13,483 | `a8e397c3cd537ac6273046e0f51d14890cc57c518a1fb5dfc3b0e043a3b30940` |
| 2 | — | **Restart the Python app** (Setup Python App → Restart, or re-save `~/apps/ask-api/tmp/restart.txt`) | — | — |
| 3 | `web/app.js` | `/home/USER/public_html/app.js` | 32,482 | `ba1316369e9b7b783308bd21c1d4bedd007423013088a19cd7c35af861a94c9d` |

**Nothing else.** Not `index.html`, not `app.css`, not `styles.css`, not
`tokens/*.css`, not `passenger_wsgi.py`, not any other file under
`src/ask_christopher/`. `tests/` is never uploaded.

**Backend first, and the order carries a reason.** `web.py` alone fixes the
bug; `app.js` alone fixes nothing, because it only improves the wording of an
error the old server never sends. Uploading the backend first therefore ends the
outage at step 2 rather than at step 3. Neither intermediate state is broken: an
old frontend meeting the new server maps `history_entry_too_long` to a generic
"something went wrong", which is wrong but harmless, and a new frontend meeting
the old server simply never reaches its new branch.

**Not a prompt or corpus change.** `prompts/`, `knowledge/`, the model settings
and the assembled prefix are untouched, so `prefix_sha256` must still read
`63f3b4c3...` afterwards. If it moves, something was uploaded that should not
have been.

#### Verifying it, without spending anything

The hashes prove the right bytes are on disk. They cannot prove Passenger
reloaded — and that is the failure this batch is most likely to hit. One `POST`
settles it for free, because it can never pass validation and so never reaches
the gate or the model:

```
POST /api/ask   {"messages": [
  {"role": "user",      "content": "First question."},
  {"role": "assistant", "content": "x" * 8193},
  {"role": "user",      "content": "Second question."}]}
```

| Response | Meaning |
|---|---|
| `400 {"error": "history_entry_too_long"}` | **New code is live.** The restart took effect |
| `400 {"error": "question_too_long"}` | Old code is still answering. Restart again |
| `200` | Neither — something is wrong; stop and report it |

Read `GET /api/health` before and after to confirm the gate counter does not
move, which is the proof the check was free.

Then the ordinary checks: `/app.js` fetched and sha256-compared against the
table above, `prefix_sha256` unchanged, and the twelve files *not* in this batch
re-fetched and confirmed unchanged.

**What this verification still does not establish.** A real two-turn
conversation costs a gate slot and roughly $0.27 for the first question. The
free check above proves the corrected validation is running; it does not prove a
second turn now returns an answer, because proving that requires paying for one.
That is a deliberate stopping point, not an oversight.

#### Verified live, 2026-09-03 at 01:03Z

Uploaded and the Python app restarted by Christopher. **The six-step server
check below was run by Claude and cost nothing.** The real two-turn
conversation, which is the only thing that can confirm the fix end to end, was
run by Christopher in a browser — see the section after this one.

| Step | Check | Result |
|---|---|---|
| 1 | `GET /api/health` — gate before | `200`, `used: 0, limit: 10` |
| 2 | `POST /api/ask`, assistant entry 8,193 chars | **`400 {"error": "history_entry_too_long"}`** |
| 3 | `GET /api/health` — gate after | `used: 0`, **unchanged**; step 2 was free |
| 4 | `GET /app.js` | `200`, 32,482 B, **sha256 matches** `ba131636...f861a94c9d`. `Last-Modified: 2026-09-03 01:03:39Z` |
| 5 | `prefix_sha256`, plus the twelve document-root files **not** in this batch | Pin `63f3b4c3...` unchanged; **all twelve unchanged** |
| 6 | `GET /api/bogus`, `GET /api/ask` | `404 not_found`, `405 method_not_allowed` |

**Step 2 is the load-bearing one, and it is not a hash comparison.**
`history_entry_too_long` does not exist as a code in the previous `web.py`, so
the running interpreter answering with it is the *restart* being confirmed
rather than the bytes on disk. A file-hash check cannot make that claim, which
is exactly why the restart rule above needed its own verification design.

Step 3 is the proof that step 2 was free rather than an assurance that it was:
an 8,342-byte body reached `/api/ask` and the counter did not move, because
`_ask` validates before consulting the gate.

Step 5 proves the upload touched **one** document-root file. `app.js` matching
shows the right file arrived; the other twelve being byte-unchanged is what
establishes nothing else did.

#### End-to-end confirmation, by Christopher, in a browser

**Run by Christopher, not by Claude.** Claude made no model request at any point
in this batch.

The original reproduction sequence, in a fresh session: asked *"What does
Christopher build?"*, waited for the full live response, then clicked the
suggested *"What could he build for my organization?"*. **The second turn
returned a normal model response. The false `question_too_long` failure did not
occur.**

Corroborated from the server afterwards by a single free `GET /api/health`: the
gate counter had moved **0 to 2** within the same UTC day, which is exactly two
model requests and matches a two-turn conversation. That is independent evidence
for the report without Claude having made either call.

This is the check the hash-and-status verification structurally cannot perform,
and the reason it was left to a person rather than automated: confirming the fix
requires spending money, so it required a decision rather than a script.

### Batch 2026-09-02 — frontend v3

Evidence from the first live production conversation. Same three files, same
paths, all replacements. Backend, prompts, corpus and environment untouched;
the prefix fingerprint must still read `63f3b4c3...` afterwards.

| Upload this | To exactly this path | Bytes | sha256 |
|---|---|---|---|
| `web/index.html` | `/home/USER/public_html/index.html` | 8,987 | `1d4ee1c767957f51c7c9999ef1bf92c4326c73099358a14619d05b3b533f6bdf` |
| `web/app.css` | `/home/USER/public_html/app.css` | 26,036 | `ae0a6f2cd209d03f8f6607dc332bf683be4af981343f7481fe11098a1aad83d2` |
| `web/app.js` | `/home/USER/public_html/app.js` | 31,251 | `57c7dd24f4ce686e1082ddbf7e0849ed04d781e2d8ae905e979fc2b50dc300e6` |

Again: **do not re-upload `styles.css` or `tokens/*.css`.** All nine were
confirmed unchanged on the server during the v2 verification.

Upload all three in one File Manager operation if possible — every partial
state is broken, so the goal is to keep the window short rather than to
sequence around it. One at a time, use `app.css` then `app.js` then
`index.html`, so the moment the markup lands everything is consistent. Then
hard-refresh: nothing here sets cache headers, so a normal reload can serve the
old `app.js` and look exactly like a failed upload.

Verification is the same three free `GET`s as the v2 batch, plus re-fetching
the nine untouched files to prove the upload hit exactly three.

#### Verified live, 2026-09-02 at 21:46Z

Uploaded by Christopher; read back from the public endpoints. Every check a
`GET`. **No `POST /api/ask` was made, so the deployment cost nothing** and
consumed no gate slot.

| Check | Result |
|---|---|
| `/index.html`, `/app.css`, `/app.js` | `200`, and **sha256 equal to the table above** — 8,987 / 26,036 / 31,251 bytes, byte-for-byte the committed bytes at `a7b7543` |
| `Last-Modified` | `2026-09-02 02:13:14Z` on **all three, identical** — one upload operation, so there was no mixed-version window |
| `GET /` | Same sha256 as `/index.html` |
| `GET /api/health` | `prefix_sha256` still `63f3b4c3...`, matching the pin in `tests/test_prompt.py`; gate `used: 0, limit: 10` |
| The nine files **not** uploaded | `styles.css` and all eight `tokens/*.css` re-fetched and sha256-compared against the repository: **all nine identical** |
| Routing | `/api/bogus` → our `not_found`, `/api/ask` → our `method_not_allowed`, `/wp-login.php` still `404` |

**The v3 logic is present in the served JavaScript, not merely the right byte
count.** The fetched `app.js` was searched for `renderRich`, `safeUrl`,
`clearFailed`, `requestId`, `FIX 1` through `FIX 6`, both work-record ids, both
repository URLs, `Featured work.`, `Mentioned in that answer` and
`View on GitHub` — all present. The markup-from-string sinks are **absent** from
the same served file: no `.innerHTML =`, no `.outerHTML =`, no
`insertAdjacentHTML(`. So the security invariant holds on the bytes the public
is served, not only on the bytes in the repository. A rendered screenshot of the
live URL confirms the showcase rail carries both cards, the count and
`Featured work.`

Two lines of the verification probe reported a miss and **both were faults in
the probe rather than in the deployment**: one searched for an id that does not
exist (`ask-systems`), and one searched for a blurb phrase that spans a string
concatenation in the source and therefore only exists once assembled at
runtime. Recorded because a reader comparing probe output to this table would
otherwise see two unexplained misses.

**Not established, and the limitation is the important part of this record.**
The deployment is verified; the *behaviour* it deploys is not verified in
production. **No question has been submitted through v3 to the model.** The gate
read `used: 0` before and after, which is simultaneously the proof that nothing
was spent and the proof that the following are tested only locally, in a
headless browser against a stubbed `fetch`:

- **Markdown rendering** — bold, italics, both list kinds, safe links, heading
  markers stripped, and hostile input (`<script>`, `<b>`, `javascript:`,
  `mailto:`) refused. Verified against a synthetic reply, not a real one.
- **Showcase promotion** — matching, reordering, the signal highlight and the
  `Mentioned in that answer.` sub-line. Verified against a synthetic reply whose
  text was written to contain both record names.
- **Submission behaviour** — the six duplicate-submit fixes, across six paths.
  Verified by dispatching synthetic events, not by a person typing.

A real answer differs from the synthetic one in the way that matters here: its
Markdown is whatever the model chose to emit, and only a live question shows
which constructs actually appear. The first production question through v3 is
therefore still an unrun test, and should be treated as one.

### Batch 2026-09-01 — frontend v2

Three files, all replacements of files already at the document root. Nothing
new, nothing renamed, nothing deleted.

| Upload this | To exactly this path | sha256 |
|---|---|---|
| `web/index.html` | `/home/USER/public_html/index.html` | `1886d1732ed65537572677d78354d6b321a1dc400524baf4a85b779c3fb77aa0` |
| `web/app.css` | `/home/USER/public_html/app.css` | `2aa18c6ad360fbe9592c4226fe371076d2234b90ce311b1e8ac909fa52e86a09` |
| `web/app.js` | `/home/USER/public_html/app.js` | `4af951ecf73e1bb79f5fa6829b31a69fea593ea2fadb1f1c7c8ae788cd68125a` |

**Do not re-upload `styles.css` or `tokens/*.css`.** All nine were compared
byte-for-byte against `design_handoff_ask_christopher/design-system-tokens/`
and are identical to what the 2026-08-30 re-verification already proved is on
the server. Re-uploading them cannot help and can only introduce a difference.

**Backend untouched.** No change to `passenger_wsgi.py`, `src/ask_christopher/`,
`prompts/`, `knowledge/`, or any environment variable. The prefix fingerprint
must still read `63f3b4c3...` after this batch — if it moves, something was
uploaded that should not have been.

**Independent of the pending `deploy/htaccess` batch.** Neither depends on the
other, so they can go in either order or together.

Verification after upload, all free:

1. `GET /api/health` — `prefix_sha256` unchanged at `63f3b4c3...`, gate still reporting.
2. Fetch each of the three files and compare sha256 against the table above.
3. `GET /` and confirm `data-api="/api"` and `data-mode="ask"` are present.

Do **not** verify with `POST /api/ask`. This batch changes no backend
behaviour, and a `POST` costs a gate slot and roughly $0.27 on a cold cache
write. The frontend's own request path is unchanged from v1: same endpoint,
same `{messages}` body, same `{reply, usage}` handling.

#### Verified live, 2026-09-01 at 14:46Z

Uploaded by Christopher; read back from the public endpoints, every check a
`GET`. **No `POST /api/ask` was made, so the deployment cost nothing** and
consumed no gate slot.

| Check | Result |
|---|---|
| `/index.html`, `/app.css`, `/app.js` | `200`, and **sha256 equal to the table above** — 8,502 / 24,076 / 19,916 bytes |
| `Last-Modified` | 14:28:49Z to 14:29:03Z, consistent with one upload operation |
| `GET /` | Same sha256 as `/index.html`; `data-api="/api"`, `data-mode="ask"`, `id="showcase-cards"`, `id="askbar-locked"` all present in the served bytes |
| `GET /api/health` | `prefix_sha256` still `63f3b4c3...`, gate `used: 0, limit: 10` |
| The nine files **not** uploaded | `styles.css` and all eight `tokens/*.css` re-fetched and sha256-compared against the repo: **all nine identical** |
| Routing | `/api/bogus` → our `not_found`, `/api/ask` → our `method_not_allowed`, `/wp-login.php` and `/wp-admin/` still `404` |
| Headers | `Cache-Control: no-store`, `X-Content-Type-Options: nosniff` |

Re-fetching the nine untouched files is what makes this a verification of the
*batch* rather than of the three files. A `200` on the three proves they
arrived; proving the other nine are unchanged is what establishes the upload
hit exactly three files and nothing else.

**Not established:** no question has travelled through the new `app.js` to the
model and back in production. The gate read `used: 0` before and after, which
is the evidence that nothing was spent — and equally the evidence that the
end-to-end path is verified only against a stubbed `fetch`. The request shape
is unchanged from v1, so there is no new reason to expect a failure; that is an
argument from unchanged code, not a measurement.

**Unchanged and still open:** `/ask` returns `404`, and no
`Strict-Transport-Security` header is sent. The pending `deploy/htaccess` batch
is what addresses the second. Neither is a regression from this batch.
