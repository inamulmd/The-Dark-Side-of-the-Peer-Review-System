# PeerLens AI

**Explainable Reviewer Recommendation Under Conflict and Workload Constraints for Human-Led Academic Peer Review**

B.Tech major project · Md Inamul Haque · Haldia Institute of Technology

[Implementation status](PROJECT_STATUS.md) · [Design](ARCHITECTURE.md) · [Requirements](docs/requirements/SRS.md) · [Research protocol](EXPERIMENTS.md)

## Start here

**Phase 12 · Local release and academic materials** · [Delivery guide](docs/DEPLOYMENT.md) · [Report, paper, slides and viva](docs/final/README.md)

Open `docs/final/Start.html` in a browser for a five-step example. It works offline without signing in. The fictional example reached acceptance after two rounds. Your own submitted manuscript stays in the editorial queue until an editor handles it.

For an installed copy with a production build, run the following command from the project root. On a new machine follow the [first installation instructions](docs/DEPLOYMENT.md#first-installation-or-upgrade) first.

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File infrastructure/scripts/preview.ps1 -Action Start
```

Open [PeerLens](http://127.0.0.1:3000/login). Use `-Action Status` to check readiness or `-Action Stop` before switching to development mode. The full opt-in [rehearsal and recovery drill](docs/DEPLOYMENT.md#repeat-the-23-step-check) runs on a disposable database and requires the local review model.

## What works locally

PeerLens uses Next.js, FastAPI, PostgreSQL with pgvector and a local Mailpit inbox. Authors submit private PDFs. Administrators route papers by ID. Editors can compare four reviewer rankings, investigate conflicts, check similarity against permitted excerpts and invite reviewers. Reviewers can search their assigned version, assess optional local suggestions and submit a signed-off review. Editors can compare reviews, request revisions, release decisions and track their assigned papers.

**Development only.** Use fictional data. Anyone with access to the local Mailpit dashboard can read its verification and reset links. Loopback HTTP and the shared development mailbox are unsuitable for confidential submissions or public deployment.

### Phase 11 · See evaluation results

After first-time setup, open PowerShell in the project root and run `uv run --directory backend --locked python ../research/experiments/phase11/run.py check`. Open the printed HTML report in a browser. This basic check uses synthetic examples and the local encoder. It does not require an account or a submitted manuscript.

See [evaluation commands](research/experiments/phase11/README.md) for timing, three local review modes, independent ranking panels and replay verification. The [experiment register](EXPERIMENTS.md) records observed results and limitations.

## First run on Windows

Use Docker Desktop with Linux containers, Git, uv and Node 22 with npm. From the repository root in PowerShell, verify the tools and create the environment once. The script generates random database credentials and preserves an existing `.env`. Keep the file private. The Compose database volume survives restarts and uses the original passwords.

```powershell
docker version
uv --version
node --version
npm.cmd --version
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\infrastructure\scripts\setup.ps1
docker compose up -d --wait db inbox
uv sync --directory backend --locked
uv run --directory backend --locked python -m app.ai.embeddings
docker build -t peerlens-parser:phase4 -f backend/Dockerfile.pdf backend
uv run --directory backend alembic upgrade head
npm.cmd --prefix frontend ci
```

If the installed npm fails to resolve dependencies with an `edgesOut` error, run `npm.cmd exec --yes --package=npm@11 -- npm ci` inside `frontend`. This keeps npm 11 local to the command. Use the committed lockfiles for normal setup.

### Start the application

Keep two PowerShell terminals open at the repository root. In the first run the following commands.

```powershell
docker compose up -d --wait db inbox
uv run --directory backend --locked uvicorn app.main:app --host 127.0.0.1 --port 8000 --no-access-log
```

In the second run the web interface.

```powershell
npm.cmd --prefix frontend run dev
```

Open [PeerLens](http://127.0.0.1:3000). Use that exact origin for cookie and form security. The web server proxies `/api/v1` to the local API. [API docs](http://127.0.0.1:8000/docs) show the implemented endpoints. The [contract proposal](docs/api/V1.md) describes the longer roadmap.

1. Choose **Create an account** and enter a test email, name and password of at least 12 characters.
2. Open [the local inbox](http://127.0.0.1:18025). Follow the newest verification link, including its URL fragment, and choose **Verify email**. No message leaves the laptop.
3. Sign in, edit the academic profile and save a domain and institution. Reload to check that the dashboard uses the saved records.
4. Use **Forgot password?** for a single-use local reset link. Verification and reset links expire after 30 minutes. A reset revokes active sessions.
5. To test administration, bootstrap the first verified operator below. Use a separate fictional account to exercise grants and denials.

### First administrator

Use this one-time command as the developer who owns the local database. Substitute the verified address you control. No administrator or default password is seeded.

```powershell
uv run --directory backend --locked python -m app.bootstrap operator@example.org
```

Sign in again and select **Administrator** from the workspace selector. In **User access**, find a second verified account and grant Reviewer or Editor. Saving access ends the affected account's sessions. That person signs in again and chooses their workspace. An administrator cannot change their own privileges. The bootstrap command refuses to create a second administrator.

### Try a manuscript

1. Use three distinct verified test accounts for author, administrator and editor. Assign the editor role from **User access**. Have the editor sign in again after the grant.
2. In the author workspace open **Manuscripts → New manuscript**. Save a title, abstract, comma-separated keywords, ordered authors with their affiliations and email addresses, and at least one domain. Include the signed-in author.
3. Choose a searchable PDF of at most 20 MiB and 50 pages. Select **Upload PDF** and wait for validation. Check the PDF and its checksum. A rejected replacement leaves the last valid file selected. **Confirm submission** freezes that copy and the metadata.
4. As administrator, open **Editor routing** and assign a verified editor who is independent of the author list. The page lists IDs without manuscript titles or files.
5. As the assigned editor, open **Manuscripts**, choose the paper, check eligibility and start screening. Confirm that the format and permission to process have been checked. Select **Extract text**. Inspect the page, line coordinates, detected tables and warnings against the original.
6. Authors can propose corrections to extracted metadata. Editors can verify and apply them. The original extraction remains available. Withdrawal cancels pending work, removes editor access and keeps the author's history.

The API worker requires a running Docker engine with Linux containers. Rebuild the parser after changes to the parser code or lockfile. If a job reports an unavailable parser, check `docker image inspect peerlens-parser:phase4` and run the build command above. Upload a rejected file again after fixing the cause. Editors can retry a failed extraction. An image-only PDF requires a searchable replacement, and this build has no OCR. For an unusable frozen original, withdraw and create a new draft.

### Phase 10 · Run a review and release a decision

For an existing checkout, stop the app servers, keep Docker running and use PowerShell from the repository root. Then restart both servers with the commands above.

```powershell
uv sync --directory backend --locked
uv run --directory backend --locked alembic upgrade head
```

1. **Editor** · Choose the review mode when screening a submitted paper. For double-blind review, extract the paper and choose **Prepare anonymous copy**. Check the summary and text for names, institutions, self-citations and other clues. Choose **Generate preview**, read the PDF and use **Approve reviewer copy** only if it is safe and complete. Approval locks this version. The text-only copy can lose figures, symbols and layout. Keep invitations on hold if reviewers would lack essential evidence.
2. **Editor** · Check conflicts and invite eligible reviewers. Open review requires consent to share the reviewer's name on released feedback. Under **Overview**, select **View report** to inspect workload, deadlines, conflicts and outcomes for your assigned papers. Use the date and status filters before exporting.
3. **Editor** · After the reviewers submit their reviews, open **Editorial decision**. Resolve outstanding invitations and assignments first. A revision needs one valid review. Acceptance and rejection need two distinct valid reviewers. Choose an outcome, write the author message, select feedback and choose **Record private decision**.
4. **Editor** · Read the private preview. Check the identities and wording, confirm and select **Release to author**. If the review panel changes, cancel the private decision and reassess. Released decisions are permanent. The editor can archive accepted or rejected papers.
5. **Author** · Open the manuscript after notification. Use **Download decision** to keep a copy. If a revision is requested, reply to the editor and each shared comment, then create a revised draft. Upload the new PDF and submit it for the next round.

### Review analysis and revisions

1. **Editor** · Open an extracted paper. Under **Editorial analysis**, choose **Reporting checklist**. Set the study profile first. For a paper describing a future experiment, try **Conceptual proposal**. Open a row to inspect a source page or record a correction. The score estimates reporting completeness only.
2. **Reviewer** · Accept an eligible single-blind invitation and open the review workspace. With the local model installed, choose **Three-role review** and **Generate suggestion**. Inspect the run details and verify the quote before deciding whether to use the feedback. Manual reviews still work offline.
3. **Editor** · Open **Review differences** after two independent reviews. Expand the summaries and compare criterion gaps. Recording a preference for another opinion does not send an invitation. Follow the link to check conflicts and invite someone eligible.
4. **Editor** · Under **Editorial decision**, choose **Minor revision** or **Major revision** and follow the release steps above. The author receives the message and selected comments. Scores and private notes stay with the editorial team.
5. **Author** · Reopen the paper. Respond to the editor and choose **Create revised draft**. Keep the author emails unchanged, upload the revised PDF and submit again. The editor cannot access the new draft until submission.
6. **Editor** · Screen and extract the submitted revision. Select **Compare versions**, inspect the letter, text changes and matched passages, then record a judgment with a reason. The version selector opens older reports read-only. Every new round needs its own index and assignments.

An empty comparison needs a second extracted version. A withheld suggestion needs manual review. Restart the API after migrating if new endpoints are unavailable. For synthetic verification use the test setup below, including `uv run --locked pytest -q -s tests/test_analysis.py` inside the test backend and `npm.cmd run test:e2e` in the frontend with the test API stopped.

### Try semantic search and reviewer profiles

1. With an extracted manuscript open as its assigned editor, choose **Build search index**. Wait for the index status, then enter a phrase in **Search this version**. Compare the quoted text with the original page. Inspect the keywords and domain descriptions. The scores express similarity and carry no judgment about manuscript quality.
2. Approve a change to the title, abstract or keywords. The old search index expires. Build it again to use the correction. Repeating an unchanged request through the API returns the current job.
3. Grant a separate verified account the reviewer role. Sign in as that reviewer, select **My expertise**, save research interests, tags and domains, then add a publication with permission to use its abstract. Choose **Build search index** to encode saved material. A publication is self-reported and carries no automatic verification.
4. Choose positive capacity and **List me in the editor directory** to share the profile. Switch to a separate editor account and open **Reviewer directory**. Search by a name or expertise tag. Turning availability off removes the profile from directory reads.

The first provisioning command downloads about 91 MB of model files into the ignored `model-cache` folder. It uses `curl.exe` on Windows and verifies all four SHA-256 digests. If indexing reports an unavailable model, rerun `uv run --directory backend --locked python -m app.ai.embeddings`. After installation, the model loads from local files. Run `uv run --directory backend --locked python -m app.ai.embeddings.measure` in a fresh terminal to measure an isolated CPU run on four synthetic strings. See [the engineering log](EXPERIMENTS.md).

### Try reviewer recommendations

1. Give the reviewer a current affiliation in **Edit profile** and use a distinct author, reviewer and handling editor. Missing affiliations, a possible author name match and a shared institution put a reviewer on hold.
2. In **Reviewer directory** an independent editor can open **View publications → Verify authorship**. Check the source and enter the verification reference. Only verified, dated work published before the submission day can contribute. A reviewer can qualify through interests or expertise tags alone.
3. Open the assigned, extracted paper as the editor. Build its search index. Under **Reviewer shortlist**, request 1–50 names. Optionally adjust the percentages to total 100 with positive weight on content. Choose **Rank reviewers**. Switching methods compares the same pool without submitting another job.
4. Expand **How this reviewer scored** to check the signal values, effective weights, arithmetic and sources. Compare the number requested with the number returned. Review exclusions and holds separately. **Export full scores** downloads private JSON for the handling editor. Keep it outside source control.
5. Rerun ranking after a change to profile evidence, workload or publication checks. Rebuild the index first after editorial metadata changes. Capacity now includes pending invitations and active assignments. With no history the starting timeliness is 0.5. Ranking alone sends no invitation.

Run `uv run --directory backend --locked python ../research/experiments/ranking/run.py` from the repository root for the [synthetic comparison](research/experiments/ranking/README.md). It reads no application accounts or manuscripts.

### Check conflicts and invite a reviewer

After a Phase 6 installation, run `uv sync --directory backend --locked` and `uv run --directory backend --locked alembic upgrade head`. Restart both services. Use synthetic accounts and content.

1. In the editor workspace, open a single-blind submission and build its index. Under **Conflicts and invitations**, choose **Inspect reviewer**. Look at every finding and its sources. The proposed `COAUTHOR_YEARS` setting defaults to three inclusive calendar years. Changing this policy invalidates existing offers and assignments on the next check.
2. To test a hold, choose **Add relationship evidence**. Select a submitted author, record a shared project and its source, and save. Inspect the path. After checking the evidence, document a decision to clear the hold or confirm a conflict. Confirmed conflicts cannot be cleared here. An unverified fact needs investigation.
3. For an indirect connection, add a verified reviewer work and a verified author work with distinct work identifiers, dates, sources and the same verified collaborator ID. The path is advisory. Names alone are insufficient to link people.
4. Rank reviewers again after any changes. Select an eligible reviewer, open **Invite this reviewer**, enter a future response time and a later review deadline, and send. Use an additional reviewer or atomically replace an existing reviewer. **Revoke access** closes an offer or assignment. Double-blind invitations require an approved copy for the current version.
5. In the recipient's reviewer workspace, open **Review invitations**. Decline, declare a conflict or attest to no known conflict and accept. Only an active assignment opens the submitted PDF. Try **Declare a conflict** after acceptance and verify that the file is no longer accessible. Refresh checks in the editor workspace. Notifications appear in the application. No email invitation is sent.

### Write a review

1. Accept a single-blind invitation, then select **Open review workspace**. Reopening the same assignment restores the saved draft. The editor cannot see work in progress.
2. Under **Manuscript evidence**, search a phrase and optionally choose a section. **Highlight on page** checks the quote against the extracted page. **Open page** opens the original PDF at the page number in supporting browsers. Use **Add observation about this passage** or write an independent note. Choose an audience for each note.
3. Optionally select a topic and **Generate suggestion**. Keep writing while the CPU runs. Check both the source and the proposed improvement. Quote verification cannot establish the validity of a criticism. Accepting includes the description and improvement. Editing includes your text. Rejected or pending items stay out of the submitted review.
4. Complete your summary, seven ratings from 1 to 5 and recommendation. Enter a confidential editor note if needed. **Save draft**, check the included feedback and attest before selecting **Submit review**. Submission locks the review and closes PDF access. The editor can refresh checks and open **View submitted review**. A reviewer can use the same view to report a late conflict and invalidate the review.

#### Optional offline generation on Windows x64

The locked Windows CPython 3.12 environment includes the CPU runtime. With an internet connection, download and verify the [Qwen2.5 1.5B Instruct GGUF](https://huggingface.co/Qwen/Qwen2.5-1.5B-Instruct-GGUF) Q4_K_M file once. Allow about 1.12 GB for weights in the ignored `model-cache` directory. This command downloads public weights only.

```powershell
uv run --directory backend --locked python -m app.integrations.providers
```

Generation runs locally on explicit request with a 115-second process timeout. Missing weights or runtime leave the human form available. To disable generation, set `REVIEW_AI=false` and restart the API. Search uses the separate MiniLM setup above. A failed generation or insufficient evidence gives no suggestion. Check the source manually and keep writing. Use synthetic manuscripts during development.

### Compare passages

In **Passage comparison**, provide a short excerpt from a separate work you have permission to store, compare and export. Record the source, section, page and permission. Up to 20 excerpts of 15–2,400 characters each can be used per editor and version. Never paste a confidential paper as a comparison source.

Choose **Compare passages**. Check the highlighted word sequences, semantic and lexical scores, citation cues and original page. Only the supplied material is searched. **Download comparison report** saves private JSON with the source excerpts. **Revoke source permission** removes a source from future comparisons and prevents reading reports that depended on it. Local downloads remain on disk. The system retains restricted database history. Human inspection is needed for every match.

### Stop and restart

Use Ctrl+C in each foreground terminal, then `docker compose stop db inbox`. Restart using the two terminal commands above. After new migrations, run `uv run --directory backend alembic upgrade head` before starting FastAPI. Never delete a database volume to solve a password mismatch. Restore the matching private environment file.

## Environment and storage

| Setting or service | Development default |
|---|---|
| `POSTGRES_PASSWORD` | Generated migration credential. Reserved for Alembic and operator bootstrap. |
| `PEERLENS_PASSWORD` | Generated login for the non-owner service role `peerlens_api` |
| `WEB_ORIGIN` | `http://127.0.0.1:3000` |
| `DB_PORT` and `SMTP_PORT` | PostgreSQL on 55432, Mailpit SMTP on 11025, inbox on 18025 |
| `SESSION_HOURS` | 12 hours with server-side revocation |
| `NLP_BATCH_SIZE` | 4 passages per CPU batch, configurable from 1 to 12 |
| `NLP_MAX_CHUNKS` | 160 passages per manuscript, configurable from 1 to 512. Results disclose truncation. |
| `REVIEW_CHUNK_TOKENS` and `REVIEW_OVERLAP` | 192 encoder tokens per review passage (64–192) and 32 overlapping tokens (0–32) within a page and section. |
| `REVIEW_AI` | Defaults to true. Generation requires the local runtime and verified weights. The model integration test skips when unavailable. |
| `PEERLENS_TEST=1` | Selects `peerlens_test` on 55433, SMTP 11026, inbox 18026, API 8100 and web 3100 under Playwright |
| Data | Named development database volume. Test PostgreSQL runs in temporary memory. Both inboxes are local. Redis is reserved for the future `jobs` profile. |

The web client never needs database passwords. Do not prefix them with `NEXT_PUBLIC_`. The dev/test servers assume loopback and distinct ports. Run `docker compose ps` to diagnose dependencies and [check readiness](http://127.0.0.1:8000/api/v1/health) before debugging a form. A 403 after switching browsers usually warrants checking the exact origin and signing in again. If an edit returns 412, reload the current profile before saving.

## Verification

Tests use isolated services and synthetic accounts. Start them with the following PowerShell commands. Run from the root. Stop a running Next development server before Playwright to avoid a development build lock.

```powershell
docker build -t peerlens-parser:phase4 -f backend/Dockerfile.pdf backend
docker compose --profile test up -d --wait test-db test-inbox
Push-Location backend
try {
    $env:PEERLENS_TEST = "1"
    uv run --locked python -m app.ai.embeddings
    uv run --locked alembic upgrade head
    uv run --locked ruff format --check app alembic tests
    uv run --locked ruff check app alembic tests
    uv run --locked mypy app
    uv run --locked pytest -q
} finally {
    Remove-Item Env:PEERLENS_TEST -ErrorAction SilentlyContinue
    Pop-Location
}
Push-Location frontend
npm.cmd run typecheck
npm.cmd run lint
npm.cmd test
npm.cmd run build
npm.cmd exec -- playwright install chromium --only-shell
npm.cmd run test:e2e
Pop-Location
docker compose --profile test stop test-db test-inbox
```

The Playwright suite launches its own web and API processes. It reads test verification and recovery messages from the separate Mailpit API. Screenshots in `frontend/test-results` are ignored. The [CI workflow](.github/workflows/checks.yml) also checks migration rollback on an ephemeral database. Never run a downgrade on data that must be retained.

Tests cover accounts and manuscript processing with generated PDFs. The parser checks PDF structure and rejects common interactive features. It provides no antivirus guarantee. Production hardening, retention policy, independent evaluation and more layout testing remain open.
