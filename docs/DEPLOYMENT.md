# Delivering PeerLens on a Windows computer

[Installation and configuration](../README.md) · [Academic package](final/README.md) · [Rehearsal](../backend/tests/rehearsal.py) · [Results](../EXPERIMENTS.md)

## Scope

This release runs the built interface and API on one Windows machine. Use **fictional data only**. The browser, API, database and development mailbox bind to loopback. The test inbox exposes verification and reset links to anyone with access to the computer. Do not publish these ports. There is no configured public host, external mail service or deployment credential.

Install Git, Docker Desktop with Linux containers, Node.js 22 with npm, and uv with CPython 3.12 available. Start Docker Desktop. Run commands from the repository root. Initial installation uses internet access for dependencies, images and models.

## First installation or upgrade

Review the [environment table](../README.md#environment-and-storage). Leave WEB_ORIGIN at http://127.0.0.1:3000 for the preview. The setup script uses .env.example to generate local database credentials once. Keep .env and model-cache private. Preserve the existing credentials when a persistent database volume already exists. Stop any existing preview and back up the database before an upgrade.

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File infrastructure/scripts/preview.ps1 -Action Deploy
```

Deploy starts PostgreSQL and Mailpit, synchronizes the Python lockfile, provisions MiniLM, builds the isolated parser, installs the frontend lockfile with npm ci, creates the optimized Next.js build, applies migrations and starts both host processes. npm ci replaces the installed frontend dependencies. The build profile provides the parser image only. The API worker launches a restricted process for each PDF job. No long-running parser container is needed.

For local generation and the complete rehearsal, provision the pinned Qwen model once. Use the Windows CPU runtime and allow about 1.12 GB for the weights. Restart the preview after installation.

```powershell
uv run --directory backend --locked python -m app.integrations.providers
```

## Routine operation

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File infrastructure/scripts/preview.ps1 -Action Status
powershell.exe -NoProfile -ExecutionPolicy Bypass -File infrastructure/scripts/preview.ps1 -Action Stop
powershell.exe -NoProfile -ExecutionPolicy Bypass -File infrastructure/scripts/preview.ps1 -Action Start
```

Start reuses an existing installation and build. Status checks API readiness directly and through the web proxy, plus the login page. Open [PeerLens](http://127.0.0.1:3000/login). The expected terminal message is “PeerLens ready”. The [local inbox](http://127.0.0.1:18025) receives verification links. See the README for first-administrator setup and role assignment. Stopping the preview leaves the database and inbox running. Use `docker compose stop db inbox` to pause those separately. Preserve the database volume.

## Repeat the 23-step check

Run this only with the disposable test services. Ensure no other tests are using them. Use a fresh test database for a count-for-count comparison with the recorded run. Stopping the test service discards its tmpfs database. This does not use an author’s existing PDF.

```powershell
$previous = $env:PEERLENS_TEST
try {
    $env:PEERLENS_TEST = '1'
    docker compose --profile test up -d --wait test-db test-inbox
    if ($LASTEXITCODE) { throw 'Test services failed' }
    uv run --directory backend --locked alembic upgrade head
    if ($LASTEXITCODE) { throw 'Test migration failed' }
    uv run --directory backend --locked pytest -q -s tests/rehearsal.py
    if ($LASTEXITCODE) { throw 'Rehearsal failed' }
    powershell.exe -NoProfile -ExecutionPolicy Bypass -File infrastructure/scripts/restore-check.ps1
    if ($LASTEXITCODE) { throw 'Recovery check failed' }
} finally {
    $env:PEERLENS_TEST = $previous
    docker compose --profile test stop test-db test-inbox
}
```

Expected output includes “Verified 2 runs”, one passed rehearsal, seven verified row counts and a restore duration. Inspect the two rounds and event identifiers in .local/rehearsal.json. The test uses independent client sessions and test addresses, captures test mail in memory, runs real model and parser jobs, and scripts the roles. It never creates a demo account in the regular installation. A fresh editor dashboard will therefore not show the rehearsal. The [report](final/Report.html#p20) maps each step to the assertions.

## Recovery and rollback

The rehearsal creates a PostgreSQL custom-format dump, restores it into a uniquely named database on the temporary server and compares counts and sorted row digests. These digests detect accidental differences during this check. They do not authenticate a backup. Both database and scratch archive are disposable. The drill covers seven tables on one host.

For a separate operator backup of the regular installation, stop the application first. A dump contains sensitive data. Use a private encrypted destination outside the source tree for retention. This command copies binary data directly through Docker and avoids text conversion in Windows PowerShell.

```powershell
$name = 'peerlens-' + [Guid]::NewGuid().ToString('N') + '.dump'
docker compose exec -T db pg_dump -U postgres -Fc -f "/tmp/$name" peerlens
if ($LASTEXITCODE) { throw 'Backup failed' }
docker compose cp "db:/tmp/$name" ".local/$name"
if ($LASTEXITCODE) { throw 'Backup copy failed' }
Get-FileHash -Algorithm SHA256 ".local/$name"
```

Retain the revision, migration head, role definitions and configuration securely alongside the recovery plan. Keep credentials separate from backups. Restore into a new, isolated PostgreSQL 16 installation with pgvector and matching roles. Copy the archive there and use `pg_restore --exit-on-error -U postgres -d recovery_database /path/to/archive.dump` against the empty target. Verify version counts, documents, access policies, releases and audit events with the matching application revision. Review database sessions and tokens before allowing access. Retire temporary copies under the applicable retention policy.

If an upgrade fails, stop the new processes. Rebuild the previously validated revision with its lockfiles in a separate checkout. Use a compatible database or the verified pre-upgrade restore. Never assume an older binary supports newer migrations. Preserve the failed database for investigation. The local preview has no automatic cutover or external disaster recovery.

## Continuous integration and delivery

[GitHub Actions](../.github/workflows/checks.yml) validates locked dependencies, parser build, migration round trip, Python and web checks, deterministic evaluation and browser workflows. A successful main-branch push or manual main run creates a checked source ZIP with SHA-256 and the revision ID for 14 days. Pull requests run the checks only. Compare the downloaded SHA256SUMS with `Get-FileHash PeerLens.zip -Algorithm SHA256` before extracting. The academic HTML, notebook and slides travel with the source. Generate PDFs locally as described in the package guide. Deployment is a manual local step. The optional Qwen rehearsal and recovery drill are separate from CI.

## Common problems

| Symptom | Action |
|---|---|
| Ports occupied | Stop the preview that owns them or close the existing development session. Never terminate an unrelated service. |
| Status check fails | Check Docker readiness, .local/preview-*.log and migrations. Use 127.0.0.1 consistently. |
| Missing build or module | Run Deploy with network access and review the failing installation command. |
| No model available | Verify the local weights with the provisioning command. A manual review remains possible. |
| No reviewer can be invited | Check authorship, recorded links, active status, availability, current assignments and reservations. Use an independent fictional account for a demo. |
| Extraction fails | Check Docker and the parser image. Provide a searchable PDF. |
| Different recovery counts | Use a fresh test service without other suites. Compare the records in the same run. |
