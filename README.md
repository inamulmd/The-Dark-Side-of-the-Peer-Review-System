# PeerLens AI

**Explainable Reviewer Recommendation Under Conflict and Workload Constraints for Human-Led Academic Peer Review**

B.Tech major project · Md Inamul Haque · Haldia Institute of Technology

[Implementation status](PROJECT_STATUS.md) · [Design](ARCHITECTURE.md) · [Requirements](docs/requirements/SRS.md) · [Research protocol](EXPERIMENTS.md)

## What works locally

PeerLens uses Next.js, FastAPI, PostgreSQL with pgvector and a local Mailpit inbox. Authors submit private PDFs. Administrators route papers by ID. Editors screen papers, check extraction, search passages and compare four reviewer rankings. Reviewers control their expertise, publications and availability. Invitations and editorial decisions remain disabled.

**Development only.** Use fictional data. Anyone with access to the local Mailpit dashboard can read its verification and reset links. Loopback HTTP and the shared development mailbox are unsuitable for confidential submissions or public deployment.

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

The API worker requires a running Docker engine with Linux containers. Rebuild the parser after changes to the parser code or lockfile. If a job reports an unavailable parser, check `docker image inspect peerlens-parser:phase4` and run the build command above. Upload a rejected file again after fixing the cause. Editors can retry a failed extraction. An image-only PDF requires a searchable replacement, and this build has no OCR. For an unusable frozen original, withdraw and create a new draft. Formal revision rounds come later.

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
5. Rerun ranking after a change to profile evidence, workload or publication checks. Rebuild the index first after editorial metadata changes. Availability counts use imported workload if present. With no history the starting timeliness is 0.5. The direct checks are preliminary and no one receives an invitation.

Run `uv run --directory backend --locked python ../research/experiments/ranking/run.py` from the repository root for the [synthetic comparison](research/experiments/ranking/README.md). It reads no application accounts or manuscripts.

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
