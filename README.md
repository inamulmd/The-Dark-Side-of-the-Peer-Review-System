# PeerLens AI

**Explainable Reviewer Recommendation Under Conflict and Workload Constraints for Human-Led Academic Peer Review**

B.Tech major project · Md Inamul Haque · Haldia Institute of Technology

[Implementation status](PROJECT_STATUS.md) · [Design](ARCHITECTURE.md) · [Requirements](docs/requirements/SRS.md) · [Research protocol](EXPERIMENTS.md)

## What works locally

The foundation includes a Next.js interface, FastAPI, PostgreSQL with pgvector, private sessions, verification and recovery messages captured in Mailpit, academic profiles, four roles, a scoped inbox and a basic dashboard. Administrators can grant or revoke roles, disable verified accounts and read an audit log. New accounts always start as authors. Dashboard totals come from database queries. Unimplemented manuscript and AI workflows have no controls or invented statistics.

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
| `PEERLENS_TEST=1` | Selects `peerlens_test` on 55433, SMTP 11026, inbox 18026, API 8100 and web 3100 under Playwright |
| Data | Named development database volume. Test PostgreSQL runs in temporary memory. Both inboxes are local. Redis is reserved for the future `jobs` profile. |

The web client never needs database passwords. Do not prefix them with `NEXT_PUBLIC_`. The dev/test servers assume loopback and distinct ports. Run `docker compose ps` to diagnose dependencies and [check readiness](http://127.0.0.1:8000/api/v1/health) before debugging a form. A 403 after switching browsers usually warrants checking the exact origin and signing in again. If an edit returns 412, reload the current profile before saving.

## Verification

Tests use isolated services and synthetic accounts. Start them with the following PowerShell commands. Run from the root. Stop a running Next development server before Playwright to avoid a development build lock.

```powershell
docker compose --profile test up -d --wait test-db test-inbox
Push-Location backend
try {
    $env:PEERLENS_TEST = "1"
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

These checks cover the Phase 3 foundation. The system still requires hardening, stakeholder policy decisions and independent experiments before any claims about reliability, review quality or recommendation effectiveness.
