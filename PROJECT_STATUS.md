# PeerLens AI · Project status

**20 December 2026 · Phase 12 local delivery verified.** [Setup and verification](README.md) · [Original brief](MASTER_PROMPT.md)

Run the [evaluation suite](research/experiments/phase11/README.md) to generate a local report from controlled examples. [Measured results and failure analysis](EXPERIMENTS.md) cover six tasks. The independent study still needs a rights-cleared snapshot and human judgments.

Editors can approve a separate copy for double-blind review, invite reviewers, inspect submitted reports, record a private decision and choose what to release. Authors can download the decision, reply to each shared comment and submit a revised PDF. The editor overview shows progress across assigned papers. [Synthetic checks](EXPERIMENTS.md) cover access boundaries and late conflicts.

Open [PeerLens](http://127.0.0.1:3000) while the local services are running. Use fictional credentials. Verification and recovery links appear in [the development inbox](http://127.0.0.1:18025). See the [README](README.md) for restart and first-admin instructions.

**Academic title**

*Explainable Reviewer Recommendation Under Conflict and Workload Constraints for Human-Led Academic Peer Review*

Md Inamul Haque · Haldia Institute of Technology · B.Tech final-year major project

## Start here

The primary test is whether the hybrid ranker can improve independently judged expertise without concentrating assignments or allowing confirmed conflicts. The proposed system lets an editor examine a score and its sources, select reviewers and release a decision. A reviewer controls the final review. AI cannot assign reviewers, submit critiques or decide outcomes.

| First-task items | Planning deliverable | Where to read |
|---|---|---|
| 1–7 | Overview, title, abstract, problem, literature, gap, objectives, questions and hypotheses | [Academic proposal and references](docs/research/PROPOSAL.md) |
| 8–10, 12, 17 | SRS, functional and non-functional acceptance tests, scope, roles, use cases and lifecycle | [Software requirements](docs/requirements/SRS.md) |
| 11, 25–28 | Feasibility, twelve-week phases, risks, costs, PowerShell setup plan and demonstration | [Delivery plan](docs/DELIVERY.md) |
| 13–14, 18, 23–24 | System and module design, data flows, sequence, technology choices and planned folder tree | [Architecture and decisions](ARCHITECTURE.md) |
| 15–16 | PostgreSQL dictionary, constraints, access, indexes, deletion rules and Mermaid ER views | [Data model](docs/architecture/DATA_MODEL.md) |
| 19–20 | Twelve AI modules, mathematical ranking specification and worked example | [AI and ML pipeline](docs/architecture/AI.md) |
| 21 | Sources, access restrictions, sampling, leakage controls and annotation protocol | [Data strategy](docs/research/DATA.md) |
| 22 | Six requested experiments plus editor escalation study, metrics, uncertainty and reproducibility | [Experiment register](EXPERIMENTS.md) |
| Phase 2 supplement | Versioned endpoint proposals, authorization, payloads, errors, filters and rate limits | [REST contracts](docs/api/V1.md) |

## Decisions in this draft

- One editorial office and one handling editor per case. One immutable version per round, normally two valid human reviews. Single-blind first. A human decision and release are separate commands.
- Modular monolith with FastAPI, Next.js, PostgreSQL and pgvector. Linux worker under WSL2 or Compose on the Windows laptop. Local CPU embeddings and inference, external processing disabled by default.
- Use the proposed 40/25/15/10/10 weighting as a starting point. Preserve content weight under missing evidence. Treat confirmed conflicts as blocks and unresolved risks as holds. Scores are ranking values, never probabilities.
- Evaluate ranking and workload in separate controlled tests. Real judgments, simulated loads, synthetic checks and demonstration accounts have distinct purposes. No claim of novelty or improvement before evidence.
- Protect the P0 workflow and E1. Prioritize disagreement and version comparison from P1 for the complete demo. Defer advanced agents, global optimization and production hosting.

## Milestones

| Phase | Status | Exit evidence still required |
|---|---|---|
| 1 · Requirements and research | Draft ready | Confirm usable data, rights, assessor availability and institutional guidance. Expand preliminary literature review for final report. |
| 2 · System design | Draft ready | Validate pilot policies, local environment, model and library licenses and compatibility before locking versions. |
| 3 · Foundation | Local checks passed | [GitHub Actions runs](https://github.com/inamulmd/The-Dark-Side-of-the-Peer-Review-System/actions/workflows/checks.yml) track remote checks. CPU encoder feasibility check deferred to the NLP phase. |
| 4 · Manuscript management | Local checks passed | See the verification log below for the tested workflow and limitations. |
| 5 · NLP and embeddings | Local checks passed | Independent annotations and a rights-cleared research split remain pending. |
| 6 · Hybrid recommendation | Local ranking checks passed | Independent research judgments and a rights-cleared split are still needed to evaluate relevance. |
| 7 · Conflict and similarity | Local workflow implemented | Independent judgments, a permissioned research corpus and institutional policy review are still needed. |
| 8 · Review assistant | Local workflow implemented | Independent evidence support checks, broader retrieval evaluation and testing beyond the Windows CPU trial are pending. |
| 9 · Advanced AI | Local workflow implemented | Independent reporting and concern labels, threshold calibration and a controlled single versus team study remain pending. |
| 10 · Editorial | Local workflow implemented | Double-blind text copies require human inspection. Review thresholds and archiving policy need institutional validation. |
| 11 · Evaluation | Local evaluation implemented | Synthetic runs, regression tests, benchmark and replay checks. Independent relevance, usefulness, fairness and real-world reliability estimates remain open. |
| 12 · Delivery | Local checks passed | [Deployment and recovery](docs/DEPLOYMENT.md), [academic package](docs/final/README.md) and [23-step rehearsal](backend/tests/rehearsal.py) |

## Open risks and next actions

1. Confirm qualified assessors and a rights-cleared pilot sample. The public expertise benchmark cannot establish complete per-paper recall. If recruitment fails, narrow the claim.
2. Review proposed conflict windows, quorum, release and retention rules with the supervisor or venue. No institutional policy is assumed.
3. Measure the full stack on permitted research material. A four-string engineering probe establishes CPU feasibility for short inputs only. Test long PDFs and publication indexing independently.
4. The [GitHub repository](https://github.com/inamulmd/The-Dark-Side-of-the-Peer-Review-System) uses `main` for the project source. Keep Mailpit, credentials and all development services local.

## Verification log

The planning checks covered all 28 requested items and all 37 routes listed in the brief. The expanded REST plan has 92 distinct method/path combinations. All 110 foreign keys in the 61-table dictionary match the four ER diagrams. The twelve-week plan includes objectives, dependencies, tasks, files, implementation choices, checks, exit criteria, troubleshooting and suggested commits in every phase.

Mermaid syntax and local Markdown references were checked with temporary parsers outside the project.

### Phase 3 · Local checks on Windows

| Component | Evidence |
|---|---|
| Infrastructure | `docker compose --profile test up -d --wait` with distinct PostgreSQL and Mailpit services. Runtime connects with a non-owner login. Development schema at `0002_identity_scope` with pgvector 1.0.0. |
| Backend | `backend/app`, `backend/alembic` and `backend/tests`. Migration upgrade → downgrade → upgrade on the disposable DB. Ruff and strict mypy passed. Four pytest integration tests passed covering auth, access, expiry, stale updates, RLS, grants, throttling and revocation. |
| Frontend | `frontend/app` and `frontend/components`. TypeScript, ESLint, Next production build and two Vitest tests passed. Desktop and mobile screenshots inspected. |
| Browser | Two Playwright tests passed with a temporary real API, PostgreSQL and local SMTP inbox. Registration, verification, saved profile after reload, logout, recovery, notification state and 360px layout checked. Form submission is gated until hydration and uses POST to keep credentials out of URLs. |
| Operations | HTTP 200 for the sign-in page and Mailpit. The same-origin API reported ready. Development DB had zero accounts after the test run. `.github/workflows/checks.yml` is provided for CI. |

All software tests use synthetic identities. The local mail sink is visible to other users of the machine. This is a development foundation. Confidential manuscript storage, deployment hardening and research evaluation remain untested.

### Phase 4 · Manuscript workflow on Windows

- **Implementation.** Migration `0003_manuscripts`, `backend/app/manuscripts.py`, `backend/app/services/manuscripts`, `backend/app/workers/pdf.py`, `backend/app/ai/document_processing`, `backend/Dockerfile.pdf` and `frontend/features/submissions`. The dashboard counts permitted rows. [REST details](docs/api/V1.md) and [local setup](README.md) cover the new routes and parser image.
- **Persistence.** Ran Alembic upgrade, downgrade to base and upgrade on the disposable PostgreSQL database. Applied the forward migration to development and confirmed `0003_manuscripts` with zero accounts and zero submissions.
- **Backend.** Built `peerlens-parser:phase4`. Ruff, strict mypy and nine pytest tests passed. Tests exercise SHA-256, replacement history, denied reads, byte ranges, coauthor exclusion, duplicate submission, correction overlays, withdrawal, a simulated timeout and recovery of a stale job. Synthetic fixture checks include one- and two-column layouts, a continuation page, line rectangles, tables, captions, image-only input, corrupt and encrypted PDFs, the 50-page limit and an oversized upload.
- **Web.** `npm.cmd run typecheck`, `npm.cmd run lint`, `npm.cmd test` (two tests) and `npm.cmd run build` passed. Inspected desktop draft, phone draft and extraction screenshots. A single-page running header initially displaced the inferred title. The parser now flags an isolated margin line, retains it in the source and checks the next line for the title.
- **Scope.** Draft uploads have a history and the first submitted version is frozen. A later phase adds decision-driven revision rounds. The current processor uses text embedded in the PDF. It cannot recover image-only text or guarantee reading order. Editor eligibility checks account identity and declared emails. Full conflict analysis, anonymization, antivirus, retention policy and deployment hardening remain open.
- **Browser and preview.** All three Playwright tests passed with `npm.cmd run test:e2e`. The manuscript test uses separate author, administrator and editor sessions. It covers draft persistence, upload, 360px layout, submission, routing, screening, extraction, an author correction approved by the editor and a denied editor read after withdrawal. Stopped the temporary services and confirmed the development web and Mailpit pages returned HTTP 200. The same-origin API reported ready.
### Phase 5 · Local NLP and embeddings

- **Implementation.** Migration `0004_semantic_index` adds opt-in profiles, tags, self-reported publications, model contracts, scoped jobs and 384-dimensional pgvector rows. See `backend/app/ai/{preprocessing,classification,embeddings}`, `backend/app/services/reviewers`, `backend/app/services/semantic.py`, `backend/app/workers/semantic.py`, `backend/app/semantic.py` and `frontend/features/semantic`.
- **Evidence.** The editor can index an extracted version, inspect local TF-IDF keywords, review prototype-based domain suggestions and search exact passages. Approved changes to title, abstract or keywords retire the index. Reviewers choose directory visibility and capacity. A profile and its publications have separate private embeddings. The directory does not rank reviewers.
- **Backend verification.** Ran Alembic upgrade, downgrade and upgrade in disposable PostgreSQL. Applied the forward migration in development. Ruff, strict mypy and 12 pytest tests passed. Tests cover Unicode offsets, hard token limits, missing input, DOI and title duplicates, consent to list, replay, incompatible model revisions, two isolated version indexes, correction invalidation and rerouting.
- **Performance and limitations.** The [CPU measurement](EXPERIMENTS.md) used four synthetic strings. The [annotation register](research/datasets/manifests/README.md) records zero independent research labels. Scores and thresholds are provisional. Self-reported works require verification before ranking. Real labels, split freezing, full workload tests and external deployment are pending.
- **Web verification.** TypeScript, ESLint, three Vitest tests, three Playwright tests and the Next.js production build passed. The browser suite checked search against an original passage, corrections, a reviewer profile, publication indexing, opt-in directory visibility and a 360px viewport. A transient proxy disconnect prompted a single retry for interrupted reads. A unit test guards against replaying writes. The editor test also checks for duplicate React keys. The preview returned ready through the web proxy, and a signed-out profile request returned 401.

### Phase 6 · Explainable reviewer recommendations

- **Implementation.** [Migration 0005](backend/alembic/versions/0005_ranking.py), [algorithms](backend/app/ai/recommendation/__init__.py), [API](backend/app/matching.py), [snapshot service](backend/app/services/matching.py), [worker](backend/app/workers/matching.py), [editor shortlist](frontend/features/matching/shortlist.tsx) and the [reviewer directory](frontend/features/semantic/reviewers.tsx). Uses the existing PostgreSQL, Docker parser and pinned CPU encoder. See the [walkthrough](README.md), [design rationale](ARCHITECTURE.md) and [REST contract](docs/api/V1.md).
- **Acceptance checks.** Compare the four methods with one permitted pool and never backfill from blocked or held profiles. Recompute scores from full-precision contributions. Separate missing and zero values, handle empty and sparse pools, use stable ties and exclude duplicate, unverified, undated and future work. Hide stale results and deny access to other roles and unassigned editors. The [tests](backend/tests/test_matching.py) include these cases, workload counts, imported conflicts, changed availability and publication checks.
- **Backend verification.** Ran `uv run --locked alembic upgrade head`, downgrade to base and upgrade on the disposable test database only. Applied the forward migration to development and confirmed `0005_ranking`. Ruff formatting and lint, strict mypy and all 17 pytest tests passed.
- **Web verification.** Ran `npm.cmd run typecheck`, `npm.cmd run lint`, `npm.cmd test`, `npm.cmd run test:e2e` and `npm.cmd run build`. TypeScript, ESLint, three Vitest tests, three Playwright tests and the production build passed. A second editor tab required an explicit Playwright browser context. The corrected test verifies a publication, adjusts weights, inspects tag weighting, switches methods and checks the 360px layout. The downloaded JSON contributions reproduced the hybrid score to 12 decimal places. Inspected desktop and mobile shortlist screenshots.
- **Preview.** Stopped the disposable database and inbox after testing. The built web app returned HTTP 200 for sign-in, the API reported ready through the web proxy and a signed-out recommendations request returned 401.
- **Evaluation.** The [fixed runner](research/experiments/ranking/README.md) produced the same prediction digest on two runs. Keyword and hybrid scored 28 of 28 eligible pairs. TF-IDF and MiniLM scored 24 of 28. The four synthetic examples establish behavior only. Validation of relevance, workload balance and the benefit of publication evidence remains open.
- **Limitations and recovery.** Direct checks use submitted metadata, current affiliations and explicit flags. Workload and conflict records require operator imports. Add a current affiliation for a missing-affiliation hold. Rebuild the index after a metadata correction and rerun ranking after a pool change. Publication checks require a separate editor. No live invitation or assignment runs in this phase.
- **Suggested commit** `Show editors why reviewers match a manuscript and compare four rankings`.

### Phase 7 · Conflict checks, invitations and passage comparison

- **Goal.** Give editors evidence for reviewer selection, protect the final slot, limit document access to active reviewers and allow comparison with an explicit source set. [Setup and walkthrough](README.md) · [Design and limits](ARCHITECTURE.md) · [API](docs/api/V1.md).
- **Implementation.** Migration `0006_screening`, `backend/app/ai/{knowledge_graph,conflict_detection,similarity_detection}`, `backend/app/services/assignments`, `backend/app/screening.py`, `backend/app/similarity.py` and `frontend/features/screening`. NetworkX 3.7 is locked through uv. The existing CPU model handles semantic comparison. No external inference or automatic invitations.
- **Backend verification.** Exercised upgrade and rollback in the isolated database. Ran `uv run --locked ruff check app alembic tests`, `uv run --locked mypy app` and `uv run --locked pytest -q --tb=short` in the backend. All 21 tests passed. [Phase 7 cases](backend/tests/test_screening.py) cover the inclusive boundary, indirect paths, hold clearance, hard blocks, concurrency, expiry, rejection, reassignment rollback, revocation, changed affiliation, late declaration, withdrawal and corpus isolation.
- **Limits.** Relationship facts require evidence and verified identity links. A shared collaborator is advisory. Direct evidence changes can close an assignment as a precaution. Similarity uses limited, explicitly supplied excerpts and provisional thresholds. A report cannot establish misconduct. No external database is searched. Double-blind invitations are blocked until an anonymous derivative can be cleared. Notifications are local to the app.
- **Recovery.** If an invitation fails, check the reviewer’s current affiliation, availability, holds, expiry and capacity, then rerun ranking. For an unavailable comparison, rebuild the version index and check source permission. Changing source scope retires older reports.
- **Web verification.** Ran `npm.cmd run typecheck`, `npm.cmd run lint`, `npm.cmd test`, `npm.cmd run test:e2e` and `npm.cmd run build`. Type checks, lint, all three unit tests, all three browser tests and the production build passed. Inspected the conflict path, highlighted passage comparison and 360px reviewer screenshots. Playwright downloaded a report, resolved a hold, sent and accepted an invitation, verified PDF access changed from 200 to 404 on declaration and revoked a source after a correction invalidated the index.
- **Preview.** Applied `uv run --directory backend --locked alembic upgrade head` in development and verified `0006_screening`. The built sign-in page returned 200, the proxied API reported ready and the signed-out invitation request returned 401. The disposable database and inbox were stopped.
- **Suggested commit** `Check reviewer conflicts, reserve invitations and compare authorized passages`.

### Phase 8 · Evidence-grounded review assistant

- **Implementation.** [Migration 0007](backend/alembic/versions/0007_reviews.py), [review API](backend/app/reviews.py), [retrieval and validation](backend/app/ai/rag/), [local provider](backend/app/integrations/providers/), [review worker](backend/app/workers/review.py) and [review workspace](frontend/features/review/) implement private drafts, checked citations, human disposition and attested submission. The existing assignment UI links both reviewers and editors to permitted records. See [API](docs/api/V1.md), [architecture](ARCHITECTURE.md) and [setup](README.md).
- **Recovery.** An early integration run used a review identifier in the user foreign key of the audit table. Audit entries now retain the actor and store the object identifier in the detail field. The repeated workflow passed. If model setup fails, verify the SHA-256 with `uv run --directory backend --locked python -m app.integrations.providers`. Manual submission needs no generator.
- **Scope.** Single-blind assignments and synthetic fixtures only. Quote checks cannot verify conclusions. The heuristic screening and CPU performance need a broader evaluation. The [experiment register](EXPERIMENTS.md) records the measured timings and a support failure.
- **Backend checks.** On the isolated database, upgraded to `0007_reviews`, rolled back to `0006_screening` and upgraded again. In `backend`, ran `uv run --locked ruff check app alembic tests`, `uv run --locked mypy app` and `uv run --locked pytest -q --tb=short`. The 26-test suite passed, including revocation during generation and instruction filtering. A subsequent `uv run --locked pytest -q --tb=short tests/test_review_retrieval.py` passed the added three-page replay case.
- **Web checks.** In `frontend`, ran `npm.cmd run typecheck`, `npm.cmd run lint`, `npm.cmd test` and `npm.cmd run test:e2e`. All three unit tests and all three Chromium workflows passed. The browser test verified the exact text highlight, versioned PDF link and PDF response. It saved the review at 360 pixels, reopened it on desktop, submitted to the editor, verified PDF denial and reported a late conflict. Reviewed both screenshots and moved the selected topic description below the dropdown to allow it to wrap.
- **Test recovery.** The first PDF navigation check waited for a viewer tab in headless Chromium. The revised check verifies the URL, response and highlight. After a local Docker interruption, restored both service pairs, migrated the disposable database again and targeted each scoring control by its accessible name. The clean rerun passed in 3.7 minutes.
- **Preview.** Verified `0007_reviews` in development and rebuilt the frontend with `npm.cmd run build`. After restarting the loopback servers, sign-in returned 200, the proxied API reported ready and signed-out `GET /api/v1/reviews` returned 401. Stopped only the disposable test database and inbox.
- **PDF follow-up.** Rebuilt the isolated parser after correcting the title and section labels on a sample PDF. Added a synthetic regression for a banner above a multiline title and separate proposed framework and evaluation sections. All 12 manuscript and review tests passed. Three searches found the intended passages within the top two results. One AI suggestion had a verified citation. The metrics response was withheld, and a replay failed format validation.
- **Suggested commit** `Let reviewers check cited feedback and submit their own reviews`.
- **Next task.** Phase 9 adds advanced AI features. Start by defining human judgments for reproducibility and reviewer disagreement before comparing multi-agent analysis with this single-model baseline.

### Phase 9 · Advanced AI and revision rounds

- **Objective.** Help reviewers verify feedback and help editors decide which concerns need follow-up. No automated score, suggestion or similarity result can issue a decision.
- **Implementation.** Added LangGraph to the uv lockfile, the local selector, topic reviewer and verifier in `backend/app/ai/agents`, and job handling in `workers/review.py`. The analysis routes in `backend/app/analysis.py` use `ai/reporting.py`, `ai/disagreement.py` and `ai/revisions.py`. Migration `0008_analysis` adds revision requests, letters and private editor judgments. The manuscript and reviewer pages integrate `frontend/features/analysis` and the workflow picker.
- **Acceptance.** The assigned editor sees a checklist for extracted versions. Reviews from the same person count once. Late conflicts remove invalidated feedback. A revision requires a letter and a newly validated document. The prior PDF remains readable. A suggested status never closes a concern. Browser and API tests use independent synthetic identities and PDFs.
- **Verification.** Upgraded the disposable database to `0008_analysis`, downgraded one revision and upgraded again. Ran the [README checks](README.md), including `uv run --locked pytest -q -rs -s tests/test_analysis.py`. The initial full backend run passed 31 tests. Additional regression cases cover long revisions and verifier abstention. Fixed a passage index lookup exposed by the long-document test and the first revision browser run. All four Chromium workflows then passed. Added a duplicate-key assertion after inspecting the browser logs.
- **Limitations.** English reporting cues, short opposing phrases and semantic matches require inspection. The three roles share one local generator and the first role uses deterministic selection. The seven-role extension and the research comparison remain future work. [Experiment notes](EXPERIMENTS.md) distinguish smoke tests from evidence of quality.
- **Final checks.** All five Phase 9 backend tests passed with the local Qwen model installed. Ruff, mypy, TypeScript, ESLint, three frontend unit tests and the production build passed. The final Chromium revision run passed with the duplicate-key check enabled. Development uses `0008_analysis`. The local proxy reported ready, login returned 200 and signed-out report access returned 401.
- **Suggested commit** `Help editors compare reviews and track changes across manuscript revisions`.
- **Next task.** Phase 10 completes the editorial process, starting with anonymous copies, eligibility checks and separate decision and release actions.

### Phase 10 · Editorial workflow

- **Objective.** Connect invitations and structured reviews to a human decision, controlled release, revision or archive.
- **Implementation.** Migrations `0009_editorial` and `0010_replies` add access policies, approved copies, decisions, releases, notifications and ordered replies. ReportLab is a runtime dependency. See `backend/app/blind.py`, `editorial.py`, `analytics.py`, the manuscript, screening and assignment routes and `frontend/features/editorial`. Tests include `backend/tests/test_editorial.py` and `frontend/tests/e2e/submissions.spec.ts`.
- **Verification.** Tested the first migration in both directions on the disposable database. Ran `uv run --locked pytest -q -rs --tb=short` with 35 passes, then reran six focused analysis and editorial tests after adding replies. Ruff, mypy, TypeScript, ESLint, three frontend unit tests and the production build passed. The local preview uses `0010_replies`. Its health endpoint returned ready, login returned 200 and signed-out analytics returned 401.
- **Browser and regression checks.** All four Chromium workflows passed with `npm.cmd run test:e2e`. Reran the revision workflow with assertions on the downloaded JSON and author letter. All six tests in `test_screening.py` and `test_editorial.py` passed after excluding expired invitations from the outstanding count. The final production build passed.
- **Limits.** Text reconstruction can lose figures, equations and layout. A person must check anonymity and scientific completeness. The pilot allows revision after one valid review and requires two independent reviews for acceptance or rejection. Archiving is manual.
- **Suggested commit** `Let editors approve anonymous copies and release decisions to authors`.
- **Next task.** Phase 11 covers evaluation, baseline comparisons, benchmarks and failure analysis. Begin with rights-cleared examples and independent judgments.

### Phase 11 · Evaluation and testing

- **Objective.** Make all six experiment families reproducible and expose failures while distinguishing controlled checks from research evidence.
- **Implementation.** Added the offline suite, metric tests, study validation, timing probes and HTML/CSV reporting under `research/experiments/phase11`. Updated `.github/workflows/checks.yml` to run the metric tests, job test and default checks. Results are local and ignored. No new runtime dependencies or migrations.
- **Regression.** Chromium caught a completed extraction that still displayed Processing. Changed `backend/app/services/manuscripts/__init__.py` to retrieve the manuscript and PDF job in one statement. Added a worker-commit regression in `backend/tests/test_manuscripts.py`.
- **Verification.** Ran the [suite commands](research/experiments/phase11/README.md) including `review`, `check --reviews --bench --api --jobs` and `verify`. All 36 backend tests passed after the fix, including the worker-commit regression. Nine evaluation tests and the separate indexing job check also passed. All three frontend unit tests and all four Playwright workflows passed. Checked the report's section links and screen widths at 390 and 1240 px. Ruff and mypy passed. The [register](EXPERIMENTS.md) records the two matching replay runs, controlled outcomes and omissions.
- **Limits.** The sample is small and constructed. No independent grades were available. The failure cases describe this run only. The optional review comparison uses a local retrieval approximation. Shared CPU timings cannot establish deployment capacity.
- **Suggested commit** `Add reproducible evaluation reports and keep PDF status consistent during processing`.
- **Next task.** Phase 12 covers delivery, demonstration and documentation. Keep research claims tied to available evidence.

## Phase 12 · Delivery and documentation · 20 December 2026

- **Objective.** Provide a reproducible local installation, rehearse the complete editorial workflow and prepare defensible academic materials.
- **Changes.** Added the Compose parser build profile, main-branch delivery job, PowerShell preview and test-only recovery scripts, opt-in rehearsal and [deployment guide](docs/DEPLOYMENT.md). The [academic folder](docs/final/README.md) contains the report and research draft, 17 slides, synopsis, timed demo, 50 viva questions, interview practice, limitations, résumé and executed evaluation notebook.
- **Checks.** Ran Compose configuration and parser build, migrations, Python lint and formatting, mypy, 36 backend tests, nine evaluation tests, one isolated indexing job test, frontend typecheck and lint, three unit tests, production build and four Playwright workflows. All passed. The [23-step rehearsal and recovery check](EXPERIMENTS.md) passed independently. Checked the built preview with Start, Status and Stop, verified that both ports closed, then restarted it. Rendered both documents and validated the presentation.
- **Limitations.** The demonstration uses a local installation with existing dependencies, credentials and model cache. The GitHub workflow has not run against these changes. Public deployment and independently graded research remain outstanding. The two-round exercise used scripted choices and synthetic records.
- **Next steps.** Review institutional details and sign-off before academic submission. For the research study, obtain rights-cleared inputs and independent expertise grades.
- **Suggested commit** `Verify the full editorial workflow and prepare the local release and project report`.

Update this file at each milestone with changed paths, commands actually run, outcomes, remaining risks and the next scoped task. Record decision changes in [ARCHITECTURE.md](ARCHITECTURE.md) and measured studies in [EXPERIMENTS.md](EXPERIMENTS.md).
