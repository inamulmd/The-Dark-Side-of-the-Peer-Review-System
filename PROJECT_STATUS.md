# PeerLens AI · Project status

**17 December 2026 · Phase 5 local NLP and embeddings.** [Setup and verification](README.md) · [Original brief](MASTER_PROMPT.md)

The application now supports verified accounts, versioned submissions, restricted PDF processing, local English semantic search, sourced keywords, suggested topics and reviewer-managed expertise. Editors can inspect the sources of a match inside a single manuscript. Cross-reviewer ranking, review rounds and editorial decisions remain planned. Engineering checks are recorded separately from research evaluation.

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
| 6–7 · Recommendation and conflict | Pending | Baselines, inspectable scores, hard blocks and transactional reservations |
| 8–10 · Review and editorial | Pending | Cited suggestions, human submissions, disagreement, revision, decision and explicit release |
| 11 · Evaluation | Pending | Measured runs, uncertainty, failure analysis, system tests and reproducible plots |
| 12 · Delivery | Pending | Repeatable setup, full 23-step rehearsal, report, presentation, viva and release documentation |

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
- **Next task.** Phase 6 compares keyword, TF-IDF, semantic and hybrid reviewer recommendations. Prepare a common eligible pool and independently judged sample before reporting evaluation results.

Update this file at each milestone with changed paths, commands actually run, outcomes, remaining risks and the next scoped task. Record decision changes in [ARCHITECTURE.md](ARCHITECTURE.md) and measured studies in [EXPERIMENTS.md](EXPERIMENTS.md).
