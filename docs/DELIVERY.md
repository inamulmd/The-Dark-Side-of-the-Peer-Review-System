# Feasibility, delivery and demonstration

[Project index](../PROJECT_STATUS.md) · [Requirements](requirements/SRS.md) · [Architecture](../ARCHITECTURE.md) · [Experiments](../EXPERIMENTS.md)

## 1. Feasibility judgment

A **single-office research prototype** is a credible twelve-week goal if the first two weeks establish a data path, the implementation reuses screens, and the primary study receives protected time. A production publishing service, 27 separately polished screens, seven agents, multiple trained models, comprehensive rights clearance and seven fully powered studies are unrealistic for one student in that period. Design all interfaces now, build only what the next end-to-end test exercises. Combine related pages as tabs or views.

| Dimension | Assessment | Decision before committing further effort |
|---|---|---|
| Technical | The stated i5-1235U, 16 GB and integrated graphics favor digital PDFs, small batches, CPU inference and cached exact search. Generation speed and reliability remain unknown. | Measure one approved PDF and one quantized generation trial early. If generation fails, preserve human review and mark the AI criterion incomplete. |
| Research | Literature and partial public data exist. Independent judgments, timeliness and conflict negatives are scarce. | Secure a small judged panel before attempting extra domains. Use real-only ranking and a separately labeled workload replay. |
| Operational | One office and one editor per submission keep access boundaries testable. | Validate recusal, policy owner, deadlines, review anonymity, escalation and release wording with a supervisor. |
| Economic | Local processing and open metadata can avoid paid calls. Existing hardware, internet and student labor are assumed. | Keep billing disabled. Track assessor time separately from compute spend. |
| Schedule | Assuming 15–20 hours per week, the working budget is 180–240 student-hours before assessment and unforeseen delays. | Protect weeks 11–12. If two milestones slip, cut P2, detailed graphs and exports before cutting authorization or evaluation. |
| Ethical and institutional | Live review involves confidential manuscripts and people. Public metadata cannot establish consent or reviewer willingness. | Demo with fiction, seek institutional guidance before participant research and real editorial use, verify all redistribution rights. |

**Critical path.** Rights-cleared inputs and assessment plan → authenticated version → reliable extraction → reproducible candidate pool → conflict-aware ranking → scoped invitation → review → release → revision → replay. Start annotation and baseline evaluation alongside implementation. Build a minimal vertical editorial path in weeks 4–8 even though Phase 10 owns its completion.

## 2. Indicative costs

Budget dated 16 December 2026, in USD before taxes, currency conversion, domain registration, incidental storage or network charges. These are planning scenarios, not purchases or measured consumption. Recheck prices and regional availability before deployment.

| Scenario | Assumption and arithmetic | Expected incremental spend |
|---|---|---|
| Local baseline | Existing laptop, local database, private disk, Linux worker, CPU encoder and local model. No cloud, email service or remote inference. | $0 in paid APIs and hosting for twelve weeks. Power, connectivity and time remain real costs. |
| Metadata | Use cached authorized data and [OpenAlex free usage](https://help.openalex.org/access/pricing/) within the stated $1 daily usage budget. No paid overage. | $0 target. Pause ingestion on quota exhaustion. |
| Optional hosted demo | [DigitalOcean Basic Droplet](https://www.digitalocean.com/pricing/droplets) listed 8 GiB, 4 vCPU, 160 GiB at $0.07143/hour or $48/month. One 24-hour demonstration or three full billing months. | About $1.71 for 24 h or $144 for three months before extras. Benchmark first. No guaranteed local-model throughput. |
| Optional authorized model trial | Example [GPT-5 mini rates](https://developers.openai.com/api/docs/models/gpt-5-mini) of $0.25 per million input and $2 per million output tokens. For 100 calls with 6,000 input and 1,000 billed output tokens each, `0.6 × 0.25 + 0.1 × 2`. | $0.35 for that workload, or $1.05 for three equal passes. Retries, longer contexts and reasoning tokens change the bill. No private remote processing by default. |
| Storage estimate | 100 manuscripts × two versions × 20 MiB is at most 4,000 MiB for those originals. 20,000 384-dimensional float32 vectors need about 29.3 MiB of raw coordinates alone. | Reserve 20–30 GiB locally for originals, derivatives, indexes, model files and a working copy. Budget backups separately and measure usage. |

For any provider compute `sum((input_tokens × input_rate + billed_output_tokens × output_rate)/1,000,000)` plus fixed charges. Track reported usage and prices by date. Keep unreported costs unknown. Public hosting needs TLS, monitored backups, secrets, security review and an approved data location. The optional hosted example is not a production budget.

## 3. Twelve-week implementation roadmap

Weeks correspond to the twelve phases in the brief. File paths after week 2 are planned. Each phase owns its tests. Build the relevant database subset alongside the module. Keep a short change record, test evidence, decisions and limitations in the three root trackers after each milestone.

### Week 1 · Requirements and research

- **Goal and inputs.** Scope a defensible study from the original brief, hardware, primary papers and candidate sources.
- **Work and files.** Maintain `docs/research/PROPOSAL.md`, `docs/research/DATA.md`, `docs/requirements/SRS.md`, `EXPERIMENTS.md` and `PROJECT_STATUS.md`. Agree on relevance rubric, panel availability, source rights, fallback and claim boundaries.
- **Check and exit.** Map all 28 deliverables, review the 23-step demonstration and hand-check the scoring rubric. Exit with a bounded MVP and a named data path. Planning drafts exist. Participant and rights confirmations remain open.
- **Common issue.** Sparse assignment records cannot support full-pool recall. Use fully judged panels or the separate pairwise study.
- **Suggested commit** `docs: define PeerLens requirements and research protocol`.

### Week 2 · System design

- **Goal and inputs.** Turn requirements into testable service, data, role and UI boundaries.
- **Work and files.** Review `ARCHITECTURE.md`, `docs/architecture/{AI,DATA_MODEL}.md`, `docs/api/V1.md` and `docs/DELIVERY.md`. Trace submission, revocation, ranking, release and revision. Verify environment prerequisites and licensing.
- **Check and exit.** Parse Mermaid, resolve links and FK targets, walk a blind-mode request and concurrent final slot, and reconcile API actors with SRS. Exit with coherent contracts and recorded open decisions.
- **Common issue.** A role alone can expose confidential information. Carry the object and representation check through every join.
- **Suggested commit** `docs: specify architecture, database and API boundaries`.

### Week 3 · Foundation

- **Goal and inputs.** Establish reproducible local runtime from the version and environment plan.
- **Work and files.** Create `backend/pyproject.toml` and `uv.lock` under backend, `backend/app/{main.py,core,db,api/v1}`, identity migrations, `frontend/{package.json,app,components}`, `docker-compose.yml`, `.env.example`, `.gitignore` and CI. Implement account, grant, session, audit and empty scoped dashboards first.
- **Check and exit.** Migrate a blank PostgreSQL database, register, log in, revoke and attempt another user's record through API and DB. Prove admin content denial and zero-state dashboard. Exercise model loading on a public test span to identify memory issues.
- **Common issue.** Native Windows worker incompatibility. Use the Linux Compose worker and verify broker health.
- **Suggested commit** `feat: bootstrap scoped accounts and private persistence`.

### Week 4 · Manuscript management

- **Goal and inputs.** Convert an authenticated author's submission into traceable evidence.
- **Work and files.** Add manuscript, version, document, history, job and extraction migrations. Build `backend/app/services/manuscripts/`, `backend/app/ai/document_processing/`, `backend/app/workers/` and `frontend/features/submissions/`. Implement quarantine, screening, storage, retries and editor access.
- **Check and exit.** Upload normal, two-column, scanned and corrupt fixtures. Verify hashes, page and section mapping, duplicate-submit safety and denied downloads. End with a persistent version and explicit failure path.
- **Common issue.** Interleaved reading order. Inspect page boxes and flag low confidence instead of indexing misleading text.
- **Suggested commit** `feat: ingest private versioned manuscripts`.

### Week 5 · NLP and embeddings

- **Goal and inputs.** Index valid documents and real reviewer profiles without a GPU.
- **Work and files.** Add profile, publication, tag, model, chunk and vector migrations. Build `backend/app/ai/{preprocessing,classification,embeddings}/`, `backend/app/services/reviewers/` and `research/datasets/manifests/`. Pin encoder and split snapshots. Start independent annotations.
- **Check and exit.** Test Unicode, empty fields, truncation, duplicate works, cached replay, incompatible revisions and one isolated retrieval. Record dimension, peak memory and label coverage.
- **Common issue.** Model reloads exhaust RAM. Serialize inference and reduce batch size before relaxing limits.
- **Suggested commit** `feat: add reproducible CPU document and reviewer representations`.

### Week 6 · Primary recommendation study

- **Goal and inputs.** Compare A–D on frozen development inputs.
- **Work and files.** Add run, candidate and feature migrations. Implement `backend/app/ai/recommendation/`, `frontend/features/matching/` and `research/experiments/ranking/`. Include hard direct exclusions and capacity now. Keep real invitations disabled pending Phase 7.
- **Check and exit.** Recompute contributions, test ties, missing features, future-work removal, empty candidate pools and cold start. Generate a development-only comparison or record missing judgments. Freeze test protocol.
- **Common issue.** Expertise fields duplicate publication text. Separate representations and run ablations.
- **Suggested commit** `feat: compare reviewer rankers and expose score evidence`.

### Week 7 · Conflicts and scoped similarity

- **Goal and inputs.** Enforce eligibility over dated facts and test passage access.
- **Work and files.** Add edge, conflict, resolution, invitation and assignment migrations. Implement `backend/app/ai/{knowledge_graph,conflict_detection,similarity_detection}/` and `backend/app/services/assignments/`. Add an authorized corpus only if rights are established.
- **Check and exit.** Compare direct and graph rules on controlled paths. Simulate last-slot races, changed affiliation and declaration after invite. Verify no cross-scope search. Exit with safe live invitations and recorded exclusions.
- **Common issue.** Shared names create mistaken identities. Hold for inspection. Defer graph visualization or deep overlap analysis if necessary.
- **Suggested commit** `feat: enforce conflict policy and transactional invitations`.

### Week 8 · Evidence-grounded review

- **Goal and inputs.** Give an assigned reviewer a real, bounded local assistant.
- **Work and files.** Add review, score, suggestion and evidence migrations. Build `backend/app/ai/rag/`, `backend/app/integrations/providers/` and `frontend/features/review/`. Connect page navigation, retrieval, quote validation, accept/edit/reject and human submission.
- **Check and exit.** Run an approved document through the model. Navigate one verified citation and reject a wrong version, invented quote and embedded instruction. Disable inference and verify manual submission still works. Record generation latency and support failures.
- **Common issue.** Invalid structured output. Bound repair, then abstain. Do not replace the response with canned text.
- **Suggested commit** `feat: ground reviewer drafts in validated page evidence`.

### Week 9 · Analysis and revisions

- **Goal and inputs.** Help editors compare two valid reviews and authors respond to released concerns.
- **Work and files.** Build `backend/app/ai/{disagreement,revisions,reproducibility}/` and `frontend/features/decisions/`. Prioritize score ranges, aligned version differences and human confirmation. Attempt `backend/app/ai/agents/` only after single-generator quality is measured.
- **Check and exit.** Verify insufficient-data states, exact diff on a known change, inapplicable criteria and a two-review escalation. Demonstrate audit of human confirmation. No multi-agent claim without E4.
- **Common issue.** Reordered sections look deleted. Match by heading and source before semantic alignment.
- **Suggested commit** `feat: compare reviewer scores and manuscript versions`.

### Week 10 · Complete editorial workflow

- **Goal and inputs.** Connect review, revision, decisions and notifications through persistent transactions.
- **Work and files.** Add release and notification tables. Finish `backend/app/services/{reviews,editorial,analytics}/`, `frontend/app/{author,reviewer,editor,admin}/` and `frontend/tests/e2e/`. Implement single-blind first. Enable double-blind only after derivative clearance and leak tests.
- **Check and exit.** Run two rounds with different sessions, an additional reviewer, a failed job and delayed feedback release. Verify dashboard reconciliation and revoked links after restart. Require all 23 brief steps for a full demonstration claim.
- **Common issue.** A pending outcome leaks via status or counts. Use a shared released projection across notifications, timeline and dashboards.
- **Suggested commit** `feat: close the human editorial and revision workflow`.

### Week 11 · Evaluation and quality

- **Goal and inputs.** Evaluate the frozen version with independent judgments and failure tests.
- **Work and files.** Complete `backend/tests/`, `frontend/tests/`, `research/{experiments,benchmarks,notebooks,results,visualizations}/` and update `EXPERIMENTS.md`. Run E1 first, then supported comparisons in E2–E7.
- **Check and exit.** Recreate the environment, run type, lint, unit, integration, browser, access, load and restore tests. Replay measured results and regenerate tables. Mark each missing comparison untested with reason.
- **Common issue.** Overlapping paper families leak test data. Rebuild the split and invalidate affected runs, recording deviations.
- **Suggested commit** `test: evaluate ranking, workflow and evidence integrity`.

### Week 12 · Delivery and defense

- **Goal and inputs.** Produce a reproducible local release with measured limitations.
- **Work and files.** Finalize `README.md`, `infrastructure/{docker,scripts}/`, `.github/workflows/`, `docs/report/`, `docs/presentation/` and the API and deployment guides. Prepare synopsis, IEEE-style report and paper draft, figures, 15–20 slides, viva set, interview notes and résumé description from actual outcomes.
- **Check and exit.** Rehearse offline on a fresh database, verify private files are excluded, restore a backup and time the five-minute demo. Tag only a tested build. Publish externally only with appropriate authorization.
- **Common issue.** A last-minute model download breaks rehearsal. Pre-cache permitted revisions and keep a clearly labeled prior run available.
- **Suggested commit** `docs: package reproducible demonstration and research evidence`.

## 4. Windows development checks

The [installation and verification guide](../README.md) is the current PowerShell runbook. It covers credential generation, pinned Compose services, uv, npm, migrations, first-admin provisioning and test isolation. Phase 3 runs the API and Next.js on Windows and uses containers for PostgreSQL and local email capture. The broker belongs to the optional jobs profile. Add the Linux worker with the first document-processing jobs in Phase 4.

Keep local development and test credentials out of Git. Use the dedicated disposable test database for rollback and the separate test inbox for synthetic account verification. Do not use development data in evaluation.

## 5. Risk register

Likelihood and impact are planning judgments. Student owns engineering controls. Supervisor or venue approval is needed for participant research and operational policies as applicable.

| Risk | Likelihood / impact | Warning and response |
|---|---|---|
| Insufficient qualified annotators | High / high | No confirmed judges by week 2. Narrow the panel, retain independence and report unresolved hypotheses. |
| Optimization on test cases or future information | Medium / high | Duplicate title, future work or edited test weights. Enforce family and time checks and rerun compromised comparisons on a fresh split. |
| Conflict false negative or false match | High / high | Unresolved identity or incomplete dates. Show coverage, hold uncertain cases and require self-declaration and human investigation. |
| Disclosure through links, derived text or admin access | Medium / critical | Any unauthorized response. Disable affected route or mode, revoke grants, investigate logs and rerun denial matrix. |
| Unsupported review or prompt manipulation | High / high | Invalid references or claims beyond context. Isolate model, verify spans, abstain and require human judgment. |
| Poor extraction and identity leakage | High / high | Missing pages, columns or residual names. Block downstream processing or blind access until inspected. |
| Inadequate CPU or RAM | High / medium | Paging, timeouts or unresponsive UI. Reduce batch and context, cache embeddings, run sequentially and defer additional agents. |
| Paid dependency, license or quota change | Medium / high | Missing reuse terms or rejected imports. Stop that source and switch to a permitted cached subset. |
| Duplicate effects or data loss | Medium / high | Repeated receipt, capacity deficit or failed restore. Enforce transactions, idempotency, reconciliation and restore rehearsals. |
| Deadline and scope | High / high | P0 incomplete in week 8. Concentrate on the editorial path, judged ranking and required demo comparisons. Defer advanced modules explicitly. |

## 6. Five-minute demonstration strategy

Use an isolated **synthetic demonstration** database with an authored two-column PDF and a controlled revision, verified fictional profiles, one disqualifying coauthor, one uncertain relationship, two eligible reviewers and separate browser sessions. No real academic names, confidential data, hardcoded scores or fabricated outcomes. Precompute a parallel example using the actual system for slow steps. Label it as a prior run, show its job ID and never represent it as live.

| Time | Live action | Evidence for the examiner |
|---|---|---|
| 0:00–0:40 | Register an author, enter metadata, upload and submit. Editor starts processing. | Persisted version, private file and queued job. |
| 0:40–1:15 | Inspect completed extraction, topic tags, pages and encoder revision. | Click through to the original page. Distinguish extracted text from inferred topic. |
| 1:15–2:00 | Show all five score terms, capacity, exclusions and a relationship path. Invite two eligible reviewers. | Explain one sum. Demonstrate that a blocked reviewer cannot be selected. |
| 2:00–2:55 | Reviewers accept. Open evidence in the PDF, edit or reject a suggestion, add an independent note and submit both reviews. | Authorized scope, quoted span, seven human scores and distinct submissions. Use prepared human drafts if needed. |
| 2:55–3:35 | Editor examines spread, asks for revision and releases chosen feedback. | Author cannot see private notes or the decision before release. |
| 3:35–4:20 | Upload revised PDF and reply. Open aligned changes, human confirmation and a completed second-round case. | Preserved v1, version-specific evidence and fresh reviewer grants. Never bypass quorum for speed. |
| 4:20–5:00 | Editor records and releases final decision. Refresh author status, dashboard, audit and experiment manifest. | Real transaction counts, human authority, reproducible metrics with denominators or an explicit pending study. |

**Full rehearsal outside the timed talk.** Run the 23 steps in `MASTER_PROMPT.md` on one case from a clean database without switching examples. Keep a trace of actor, command, version, visible result and audit ID. Verify rejected cross-account access, provider outage and restart. The five-minute presentation may jump to a labeled saved stage. Only the uninterrupted end-to-end test establishes completion.

**Defense points.** Explain why relevance differs from assignment, why a hard conflict cannot be compensated by similarity, why missing evidence differs from a negative finding and why a checked quote still needs human interpretation. State what the independent judgments support and which workload conditions were simulated.
