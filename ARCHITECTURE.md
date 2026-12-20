# PeerLens AI · System design

### Phase 12 delivery · 20 December 2026

**One host for the demonstration.** The [preview script](infrastructure/scripts/preview.ps1) runs the built Next.js application and Uvicorn as loopback processes on Windows. Compose runs persistent PostgreSQL with pgvector and a local inbox. The build profile produces the parser image. Only the worker starts individual restricted parser jobs. No Docker socket is mounted into a web container. The preview tests both API readiness and proxy routing before advertising the login page.

**Isolation and recovery.** The [release rehearsal](backend/tests/rehearsal.py) uses temporary PostgreSQL, scripted roles, generated documents and the local encoder and generator. The [restore drill](infrastructure/scripts/restore-check.ps1) is restricted to the test service and a unique empty database. It compares complete rows in seven tables. Production recovery, inbox privacy and external hosting are outside this demonstration.

**Release boundary.** A successful main workflow packages tracked project sources and academic files, a revision identifier and checksum. Deployment remains manual. Local environment files, submissions, caches, reports containing run identifiers and database dumps stay outside the tracked package. See the [operator guide](docs/DEPLOYMENT.md).

### Phase 11 implementation · 19 December 2026

**Evaluation boundary.** The [offline runner](research/experiments/phase11/README.md) imports application algorithms and their pinned model contracts. The default suite uses controlled inputs. The optional job probe creates test accounts and synthetic PDFs against the disposable PostgreSQL instance. The optional HTTP benchmark sends only unauthenticated local health requests. No production manuscript export or new web route is required.

**Independent data.** Private ranking inputs stay in the ignored dataset directory. The operator supplies historical training profiles and separate validation and test panels. Validation checks the chronology, family and reviewer boundaries. A digest freezes the supplied file before evaluation. Ground truth is separate from eligibility flags and never contributes to the ranking score. Incomplete pools have suppressed relevance estimates. D versus C uses paired panel means and a seeded panel bootstrap when at least ten panels contribute. Human annotations must match the review cache fingerprint. Identity checks, rights clearance and assessor independence still require human oversight.

**Run artifacts.** Every run writes measured rows, a self-contained HTML view, CSV tables, model contracts and hashes under ignored local results. Verification checks each file against the manifest and compares deterministic predictions separately from timing and model generation. The manifest includes source hashes so a local working tree can be distinguished from its base commit. Keep results private because a panel run can contain candidate identifiers and reviewer workload.

**Consistent manuscript reads.** A worker can commit extraction while a browser poll is reading the manuscript. Previously two queries could return an old manuscript state with a terminal job, stopping the poll. A lateral join now reads both in one PostgreSQL statement. Writers acquire the manuscript lock first, then read the updated snapshot. An integration test commits a worker result on another connection between the initial read and the next request.

### Phase 10 implementation · 18 December 2026

**Review identity.** Each round uses a mode chosen at screening. Single-blind reviewers receive the submitted PDF. Open review also requires explicit consent to display the reviewer's name on released comments. Double-blind invitations require a separate, editor-approved summary and PDF. The editor checks suggested redactions, edits the text, previews the generated document and confirms the digest for that exact pair. ReportLab creates a new text-only file. The invitation has a generic title. Guarded PostgreSQL functions return the approved PDF and text to an eligible reviewer for reading, retrieval and suggestions. Original storage remains private. Review access ends when the assignment closes.

**Decision boundary.** The assigned editor selects comments from distinct valid submissions and writes the message. A revision requires one valid reviewer and a final outcome requires two. Both require zero open invitations or assignments. A private decision freezes recruitment. The release transaction checks the current editor, version and review set again under a lock shared with review invalidation. A changed panel requires cancellation and reassessment. Only a released package is readable by its author. It contains the outcome, rationale and selected feedback, with identities governed by the review mode. The editor must check the wording even when automated checks find no identifying details.

**History.** A revision links the previous request to a private response letter and one reply per shared comment in display order. The editor gains access when the author submits. A subsequent conflict is recorded for human follow-up and cannot rewrite a release. An editor may archive a final outcome without deleting review history. Notifications link users back to their role-specific workspaces.

**Reporting scope.** The report uses the latest visible round of each paper assigned to the acting editor. It applies submission dates in UTC, title and status filters before totals and pagination. The export is audited. Workload, outstanding reviews, disagreement flags, conflict counts, similarity matches and local model activity support follow-up. These counts cannot establish reviewer quality, bias, plagiarism or model accuracy.

### Phase 9 implementation · 18 December 2026

* **Local review.** The existing durable queue records either the default single call or a [LangGraph conditional workflow](https://reference.langchain.com/python/langgraph/graph/state/StateGraph/add_conditional_edges). A deterministic evidence selector prefers direct matches in the filtered hybrid pool. A topic reviewer generates structured feedback. A verifier uses a fresh local process with just the proposal and its quotation. Both roles share Qwen weights, so their errors can correlate. Empty retrieval, bad structure, uncertain support, contradiction and duplicate evidence stop publication. Three sequential nodes have data dependencies, zero automated retries, up to 1,750 input and 240 output tokens per model call, 115 and 65 second child timeouts and a four-minute stale job guard. An active assignment is checked again before each model call and publication. Only the routing signal enters graph state. [External tracing is disabled](https://docs.langchain.com/langsmith/trace-without-env-vars). The database retains stage counts, timings and tokens. A pending suggestion is the durable human checkpoint. Only the reviewer can approve, edit or reject and attest a review.
* **Reporting.** On-demand rules inspect normalized English body sentences outside front matter, keywords and references. Specific cues earn one point, general mentions half, possible explicit omissions and insufficient evidence zero. Planned and negated statements are handled conservatively. Machine learning uses 16 items. Empirical excludes model, hyperparameter, training and split items. Conceptual uses limitations alone. Editor overrides apply to that version across profiles. Divide by applicable count, returning null for an empty denominator. A profile score says nothing about successful replication.
* **Review differences.** Use one latest complete, valid attestation per reviewer per version. Show descriptive statistics over the seven 1–5 criteria. A range of two or an accept/reject pair merits inspection. For m reviewers and n=7 criteria, rank each review internally using average ties. Let S be the sum of squared deviations of criterion rank totals from m(n+1)/2. Kendall W = 12S / [m²(n³−n) − mΣ(t³−t)] over tie sizes t within each reviewer. Omit W for fewer than two reviewers or a constant row. W measures ordering, so identical order can coexist with different scores. Compare the first encoder window of up to ten summaries using MiniLM cosine. Never infer bias or logical contradiction from distance.
* **Revision boundaries.** The editor publishes only an explicit request. Creation copies metadata into a new numbered draft, clears review mode and requires a letter plus a fresh validated upload. Drafts and letters are hidden from editors until resubmission. A change to the author email set needs a separate routing process. The version selector uses immutable submitted evidence. Paper locks, If-Match and row policies guard writes. Private editor judgments are append-only and disagreement judgments bind to a digest of valid review IDs. Reports recompute from the current valid reviews. Invalidated feedback is excluded.
* **Comparison.** Align up to 3,000 section and normalized passage pairs per side with SequenceMatcher. Split long sentences at 620 characters. Embed up to 96 passages per side, prioritizing edits, and 50 concerns. Rank non-reference body passages by cosine. Under 0.20 on either side, incomplete coverage or unavailable embeddings requires manual verification. For full coverage a related unchanged match at 0.50 with shared terms suggests unaddressed. For edits, 0.35 with shared terms suggests partial, and 0.55 with two shared terms plus a response-letter match suggests addressed. These provisional thresholds require calibration. No machine status resolves a concern.

Phase 2 proposal · 16 December 2026 · [Project index](PROJECT_STATUS.md) · [SRS](docs/requirements/SRS.md) · [Schema and ER](docs/architecture/DATA_MODEL.md) · [HTTP contracts](docs/api/V1.md) · [AI specification](docs/architecture/AI.md)

## Phase 8 implementation record · 18 December 2026

[Migration 0007](backend/alembic/versions/0007_reviews.py) attaches a private draft to a unique accepted offer. A scoped database function resolves only the reviewer's active version, submitted document, digest and original extracted sections. Row policies isolate passages, jobs, suggestions, citations and scores. The API also checks the current conflict policy. The handling editor can read a submitted review, including confidential feedback. Authors have no review endpoint in this phase.

### Evidence and context

The [retriever](backend/app/ai/rag/__init__.py) skips front matter and references, maps normalized WordPiece spans back to raw character offsets and prefers sentence ends. The maximum is 192 body tokens with 32 overlapping by default. The 384-dimensional index is partitioned by assignment and fingerprinted by document, encoder and window settings. PostgreSQL ranks up to 20 passages per channel using English full-text rank and cosine. The combined reranking score is the sum of `1 / (60 + rank)` for each channel in which the passage appears. For example, first and third place give `1/61 + 1/63 ≈ 0.03227`. Earlier passage order breaks ties. Overlapping or repeated text is removed before taking four. No trained reranker has been evaluated.

Generation excludes instruction-like passages and requires a keyword hit or cosine of at least 0.18. This cutoff is a trial setting. The [provider](backend/app/integrations/providers/) checks the pinned SHA-256, starts a fresh CPU process and supplies JSON quotations within 1,750 input tokens of a 2,048 token window. At most 240 new tokens are allowed. There are no tools, remote inference requests or cross-review chat history. One grammar-constrained reply selects a passage letter or abstains. Invalid replies are withheld immediately. The [validator](backend/app/ai/rag/validation.py) resolves that letter against the actual context, checks identifiers, offsets, exact text, section, page, section line boxes and hashes. It screens unsupported wording and withholds repeated categories, repeated source chunks and near-identical descriptions. These heuristics cannot detect all contradictions or prompt manipulation. Humans assess support.

### Human control and closure

A [separate worker](backend/app/workers/review.py) claims queued work and rechecks authorization and the input fingerprint before publishing. It releases database locks while the model runs. A stale running lease fails after four minutes. Each assignment allows one outstanding job and at most 28 requests. Trace data records model settings, ranks, selected identifiers, tokens, timing and outcome. Raw prompts stay outside logs. Only validated content enters suggestion history.

[Reviewer actions](backend/app/reviews.py) keep original text and the reviewer's disposition separate. Saving or changing a disposition increments a shared draft revision. Submission requires author-facing text, seven scores, an advisory recommendation and human attestation. A database trigger seals the review, releases capacity, records completion and cancels unfinished jobs. A later conflict invalidates the review and removes completion credit. The paper stays at `Extracted` while editorial quorum and release are pending. The [workspace](frontend/features/review/) highlights the exact extraction span and offers a PDF page link. Boxes refer to section lines, with no pixel-level overlay.

## Phase 7 implementation record · 17 December 2026

[Migration 0006](backend/alembic/versions/0006_screening.py) extends the existing profile and review workload records. The extracted manuscript stays at `Extracted` while the offer state records invitation progress. Each version can have pending invitations and accepted assignments at the same time. This keeps the original correction, withdrawal and indexing paths intact. Review submission, quorum and editorial decisions remain future transitions.

### Screen the whole author list

The [screening API](backend/app/screening.py) and [ranking service](backend/app/services/matching.py) share the [same rules](backend/app/ai/conflict_detection/__init__.py). Identity, availability, duplicate, conflict and capacity checks come first. Current profile affiliations are compared with submitted author affiliations. Name overlap, unresolved evidence, old or undated coauthorship and shared projects require investigation. Verified supervision, declarations and verified coauthorship within the inclusive rolling calendar window block. Subtracting years from leap day falls back to 28 February. The default three years is a study assumption.

The handling editor records a source, author, reviewer, relationship, dates where available and verification status. [NetworkX](backend/app/ai/knowledge_graph/__init__.py) projects verified joint works into a case-specific multigraph. The graph uses distinct cited works and a shared collaborator identifier for a two-hop path. The [editor view](frontend/features/screening/editor.tsx) displays selectable paths and a table. Indirect evidence alone is advisory. Unrecorded links remain unknown. The directory does not supply a comprehensive coauthor registry.

A clearance is tied to the exact finding, version, candidate and policy. A confirmed decision also creates a durable case flag. Confirmed facts cannot be waived through the API. A factual correction currently requires operator investigation. The worker and editor both include conflict evidence in the frozen ranking digest.

### Reserve one slot and recheck access

[Assignment transactions](backend/app/services/assignments/__init__.py) lock the manuscript and reviewer profile and verify the ranked candidate again. In PostgreSQL one open offer per reviewer and version is permitted. A trigger writes one workload row using the offer ID. A reservation occupies a slot until its response expiry, acceptance converts it to an assignment, and closure cancels it. The due date alone never releases an assignment. Replacement reserves the new slot and closes the old offer in one transaction. Failure rolls back both effects. State changes write audit and in-app notification rows.

The [reviewer inbox](frontend/features/screening/invitations.tsx) exposes a summary and deadlines. Acceptance needs a positive attestation. The server compares the policy and a digest of relevant identity, current affiliations, grants, direct evidence, decisions and restrictions at acceptance and every PDF read. A changed direct-evidence digest fails closed until a new invitation. Indirect works do not invalidate active access. A declaration releases capacity and blocks the candidate. Withdrawal or editor change closes offers in the same database transaction. The worker retires expired and invalid offers. Access checks operate independently of worker speed. The PDF function returns only the submitted file of an eligible active single-blind assignment. Other manuscript and extraction rows remain scoped to their original roles.

### Local passage comparison

Each handling editor builds an explicit, rights-attested set of excerpts per version. [Source and report access](backend/app/similarity.py) is limited by row policies, active editorship, current index ID, encoder and an exact corpus digest. The system has no cross-submission search. Title checks and an editor declaration exclude the same work. Differently titled versions still require human screening. Only manuscript sections have PDF coordinates. An excerpt uses its supplied source page, section and text offsets.

The [comparison engine](backend/app/ai/similarity_detection/__init__.py) reuses the bounded local index. It computes Jaccard over sets of five consecutive normalized words, TF-IDF cosine fitted on authorized excerpts, and MiniLM cosine. For each target passage, positive source ranks contribute `1/(60 + rank)` per channel. A shared five-word sequence, TF-IDF at least 0.45 or semantic cosine at least 0.65 admits a pair. These are uncalibrated inspection thresholds. The report shows up to 50 pairs in fused order. Exact coverage is the union of matching original character intervals across **all** flagged pairs divided by body characters. A semantic match alone contributes no highlighted characters. Citation and quotation patterns are cues. The [comparison view](frontend/features/screening/comparison.tsx) does not infer misconduct.

## Phase 6 implementation record · 17 December 2026

The assigned editor requests a ranking from [the shortlist](frontend/features/matching/shortlist.tsx). [The API](backend/app/matching.py) checks role, revision, current version and successful search index. [The service](backend/app/services/matching.py) hashes the effective fields, method text, approved pool, publication checks, workload counts, direct checks, encoder and algorithm version. Size and weights are bound separately. The latest identical request reuses its job. [The worker](backend/app/workers/matching.py) claims a five-minute lease with row locking, rechecks editor access, scores outside the transaction and checks the snapshot again before persisting. An expired lease can be reclaimed. The attempt number fences late writes. Completed runs retain immutable candidate and feature rows. Reads check the current inputs again and withhold outdated results.

- **Visibility.** [Migration 0005](backend/alembic/versions/0005_ranking.py) applies row policies to runs, candidates, features and publication checks. The pool function projects active, granted, opted-in reviewers only for the current handling editor. It compares all submitted author emails, names and institutions internally. It returns reason codes and safe profile fields. Owner, author, handling editor, duplicate assignment, known conflict and full capacity block scoring. Name overlap, a missing current affiliation, a shared institution and unresolved flags require review. Matching currently uses trimmed case-insensitive equality. Abbreviations and hidden relationships can escape these checks.
- **Inputs.** `review_activity`, `ranking_flags` and `equivalent_works` are operator-import tables without service writes. Live load counts active assignments and unexpired reservations across papers. Timeliness counts valid completed reviews before the snapshot against the effective deadline. Invitations remain disabled. An editor can record independent authorship verification. Publication dates use a strict UTC submission-day cutoff. Exclude target titles, identified equivalents, repeats, undated and unchecked works. A reviewer can remove a work, which also removes its check.
- **Computation.** [The ranking code](backend/app/ai/recommendation/__init__.py) implements [M3](docs/architecture/AI.md). The search vector contains whole-document information and the directory profile vector incorporates tags. Ranking therefore encodes its own inputs with the same pinned local model. The profile text excludes exact copies of work text and the declared tag list. A uses keyword Jaccard with a shared unigram and bigram fallback. B and C compare title and abstract against the same free-text interests. D adds field weighting, canonical expertise, verified work, load and smoothed timeliness. Live IDF fits on eligible profiles, while the development runner supplies a separate fixed fit partition. Every method ranks the same permissible pool and records missing scores. The API caps each shortlist at K and exports the complete considered pool for inspection.
- **Limits.** A single process serializes PDF, indexing and ranking work. Full recomputation and snapshot checks suit small local pools. No approximate retrieval, cross-user embedding cache, external service, invitation, assignment or automated decision is involved. Persisted evidence needs a retention policy before real use.

## Phase 5 implementation record · 17 December 2026

The FastAPI process uses one local, lazy CPU session for [all-MiniLM-L6-v2](https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2/tree/1110a243fdf4706b3f48f1d95db1a4f5529b4d41). Its Apache-2.0 model, English input, 384-dimensional output and 256-token limit fit the local pilot. The [pinned files and runtime contract](backend/app/ai/embeddings/artifacts.py) specify four SHA-256 checksums, pooling, dtype and library versions. The [ONNX Runtime CPU provider](https://onnxruntime.ai/docs/api/python/api_summary.html) runs float32 inference with two intra-op threads. Downloading is a separate provisioning command. There is no runtime provider URL, model code download or remote fallback.

1. **Text and provenance.** Preserve the immutable extraction. Normalize combining marks and whitespace, join likely lowercase line-break hyphenations, and retain source offsets. A window contains up to 254 wordpieces plus two special tokens. Each stored passage has a version-scoped job, section index, section name, page, half-open source offsets and the exact original substring. Skip references and, where a body exists, front matter. On unsectioned papers the unclassified text remains searchable. A cap limits work and produces an explicit partial-coverage flag.
2. **Embedding.** For token states `h_i` and mask `m_i`, compute `v = Σ(m_i h_i) / Σm_i` and divide by the Euclidean norm. Average normalized windows and normalize again. The paper vector combines the mean body direction with the normalized title, abstract and keyword summary in equal proportions. Approved metadata changes replace the corresponding summary inputs. Reviewer expertise and each self-reported publication have separate vectors. Account names, addresses and declared manuscript domains are excluded from the constructed summary. Source passages can still contain personal information.
3. **Interpretation.** For a term or bigram of frequency `f` in `d` out of `n` local passages, the weight is `(1 + ln f)(1 + ln((1+n)/(1+d)))`. Record the first supporting passage. Compare each paper with 12 hand-authored topic descriptions, retaining up to three cosine scores of at least 0.32. Abstain below that threshold. The threshold is provisional. Rule-matched source sentences are cues for a human to check. No generative model is involved.
4. **Access and invalidation.** PostgreSQL enforces row policies. Workers recheck grants and read the source as the requesting role. The existing single worker loop alternates PDF and semantic jobs with bounded leases. Reuse requires a matching owner or version, current editor, effective input hash, processing settings and encoder fingerprint. A source edit, reassignment or withdrawal expires affected jobs. Queries use [pgvector cosine distance](https://github.com/pgvector/pgvector) within one current job. Exact ordering suits the small version-scoped corpus. Raw vectors never leave the backend. Retired rows are retained pending a deletion policy.
5. **Reviewer visibility.** Editors can read available reviewer profiles and self-reported works. The directory is alphabetical and offers text filters. Capacity expresses a preference. Invitations, reservations, independent publication verification, reviewer ranking and graph conflict checks are separate later work.

## Phase 4 implementation record · 17 December 2026

The current path runs from `frontend/features/submissions` through `backend/app/manuscripts.py` and the manuscript service to migration `0003_manuscripts`. The diagrams below describe the wider target.

- **Ownership and routing.** PostgreSQL applies forced row policies to the paper, version, documents, jobs, extracted evidence, corrections and event history. A restricted routing function lets an administrator appoint a verified active editor without reading a manuscript. Owner and declared author email matches block assignment. The future conflict engine must cover affiliations, graph relationships and declarations. A mode selection records intent only. Reviewer access and anonymization are unavailable here.
- **Freezing a version.** The owner can replace a draft PDF. A successful validation appends a numbered upload. The version locks its selected document ID on submission, with a composite foreign key and an update trigger. A request locking the same submitted version returns the existing receipt. A reassigned editor loses access, and withdrawal cancels pending jobs. Events and state changes commit together.
- **Local queue.** A FastAPI lifespan thread claims a PostgreSQL job with `FOR UPDATE SKIP LOCKED` and releases its transaction before starting Docker. A 90-second lease and attempt counter recover interrupted work. A worker locks the paper, then rechecks the attempt before writing. Timeouts and unavailable parsers permit three attempts per job. This choice keeps queue and paper transitions atomic on one laptop. Redis and Celery remain optional future scaling paths.
- **Isolation and integrity.** Quarantine bytes stay in a pending job until processing finishes. The worker checks SHA-256 before parsing. Valid uploads become private PostgreSQL byte arrays with an additional database hash constraint. The container reads stdin without file mounts or network access, runs as a non-root user with a read-only filesystem, 384 MiB, one CPU and a 60-second host timeout. The trusted worker needs Docker privileges. The local database volume and backups still need production encryption, retention and recovery controls.
- **Reading order.** The parser groups words within three points vertically. A central gap of at least 3.5% of the page width in three rows, or overlapping blocks on both sides, suggests two columns. Within a band divided by full-width lines, read the left block before the right. Keep page numbers and line rectangles in top-left PDF points. Heuristics may misread nonstandard layouts, mathematics and tables. Flag sparse pages and inferred columns. With zero text, fail explicitly. Store the source hash and method with the extraction. Only editor corrections affect the current metadata projection, and the raw result stays intact.

## Phase 3 implementation record · 17 December 2026

The [local runbook](README.md) and running FastAPI OpenAPI schema describe the current interface. The diagrams below also show future components. In Phase 3 the browser uses the Next.js App Router and same-origin API proxy. FastAPI and Next.js run directly on Windows. Compose hosts a PostgreSQL 16 database with pgvector and a local Mailpit SMTP sink. Separate temporary services receive automated test data. The Redis container is opt-in and document workers belong to Phase 4.

- **Identity.** The authentication repository resolves an opaque session digest, checks a live grant and account state, locks the account and binds the principal and acting role for the transaction. Unauthenticated registration grants author only. Argon2id protects passwords. Verification and reset links carry single-use tokens in URL fragments. State changes require the configured origin and authenticated writes also require the session CSRF value.
- **Data boundary.** Alembic and the first-admin operator use the database owner. FastAPI connects as `peerlens_api` without superuser or row-security bypass. The second migration narrows identity reads to the authentication context, self or the administrative directory. Restricted profiles and affiliations stay personal. Admin revocation uses a checked database function. A database login is privileged service infrastructure. Transaction settings set by trusted Python code are not a substitute for protecting the service credential.
- **Storage choices.** Identity is currently one `users` record plus private `profiles`, dated institutional rows and `interests`. The canonical person graph, publication history and full policy schema remain planned. SQLAlchemy Core bound statements own the current queries. Separate repository and service packages when manuscript workflows add multiple callers. The inbox contains account events only.
- **Limits.** This is local development with a loopback HTTP cookie, local inbox, auth attempt throttling and scoped audit events. Production TLS, remote mail, a deployment secret store, complete rate budgets, retention, backup recovery, document confidentiality tests and private model integration are outstanding. Avoid exposing the local stack beyond loopback.

## 1. Deployment and boundaries

One repository, one FastAPI application and one schema. The Linux worker imports the same domain services as the API. A separate process lets the browser stay responsive during parsing and inference. Splitting services further would complicate consistency between reservations, permissions and reviews without a demonstrated load requirement.

```mermaid
flowchart TB
    Browser[Browser and PDF viewer] -->|Same origin| Web[Next.js interface]
    Web -->|Private API calls| API[FastAPI v1 and session boundary]
    Browser -->|Same-origin API proxy| API
    subgraph App[Python modular monolith]
        API --> Policy[Role and resource policy]
        Policy --> Services[Domain services and state transitions]
        Services --> Repo[Scoped SQLAlchemy repositories]
        Worker[Celery worker] --> Services
        Worker --> AI[PDF and ML pipelines]
        AI --> LLM[Local generation adapter]
        Dispatch[Job dispatcher] --> Repo
    end
    Repo --> DB[(PostgreSQL and pgvector)]
    Dispatch -->|Opaque job IDs| Q[(Redis broker)]
    Q --> Worker
    Services --> Store[(Private document volume)]
    AI --> Models[(Read-only model cache)]
    AI --> Parser[Isolated parser without network]
    LLM -. consent and configured policy only .-> External[Optional remote inference]
    Snapshot[(Approved research snapshot)] --> Eval[Offline evaluation process]
    Eval --> Results[(Run manifests and aggregates)]
```

**Trust boundaries.** The browser is untrusted. Next.js never holds a database credential. No static caching of private pages, embeddings, PDF bytes or signed responses. Forward cookies only to the same-origin API. Keep database, broker, model service and storage off public ports. Bind local development to loopback. Only a restricted import process fetches public metadata. Default runtime inference has no external network route. Store secrets outside the repository.

### Data flow, level 0

```mermaid
flowchart LR
    A[Author] -->|Metadata, PDF, replies| P((0 PeerLens))
    P -->|Own status and released feedback| A
    R[Reviewer] -->|Expertise, conflicts, review| P
    P -->|Invitation, permitted text, suggestions| R
    E[Editor] -->|Selection, investigation, decision| P
    P -->|Ranked evidence, progress, reviews| E
    H[Administrator] -->|Policy and grants| P
    P -->|Health and redacted audit| H
    S[Approved sources] -->|Permitted metadata| P
    P -->|Approved research aggregates| T[Research operator]
```

### Data flow, level 1

```mermaid
flowchart TB
    A[Author] -->|Draft and version| P1((1 Intake))
    P1 -->|Original bytes| D1[(D1 Private files)]
    P1 -->|Owner, checksum, state| D2[(D2 Editorial records)]
    D1 -->|Scoped file| P2((2 Extract and index))
    D2 -->|Version and mode| P2
    P2 -->|Sections and vectors| D3[(D3 Derived evidence)]
    R[Reviewer] -->|Profile and declarations| D4P((3 Curate profiles))
    S[Approved sources] -->|Citable works| D4P
    D4P -->|Verified facts| D4[(D4 Expertise and relationships)]
    D4 -->|Dated edges and profile| P3((4 Screen and rank))
    D3 -->|Features| P3
    D2 -->|Reservations| P3
    P3 -->|Evidence and exclusions| E[Editor]
    E -->|Human selection| P4((5 Assign and review))
    P4 -->|Invitation and authorized evidence| R
    R -->|Response and human review| P4
    D3 -->|Scoped passages| P4
    P4 -->|Reviews and assignment state| D2
    D2 -->|Submitted reviews| P5((6 Evaluate and release))
    E -->|Decision and release selection| P5
    P5 -->|Decision and release event| D2
    P5 -->|Approved package| A
    H[Administrator] -->|Configuration| P6((7 Govern and monitor))
    P6 -->|Policy| D2
    D2 -->|Job state and audit| P6
    P6 -->|Health| H
    P6 -->|Approved metrics| T[Research operator]
```

### One invitation under concurrent demand

```mermaid
sequenceDiagram
    actor E as Editor
    participant API as Assignment service
    participant DB as PostgreSQL
    actor R as Reviewer
    E->>API: Invite from run for version
    API->>DB: Lock manuscript then reviewer capacity row
    API->>DB: Recheck scope, policy, dates, conflicts and remaining slots
    alt Eligible and current
        API->>DB: Insert pending invitation, audit and notification in transaction
        API-->>E: Reservation created
        R->>API: Accept with conflict attestation
        API->>DB: Lock in same order and recheck expiry, grant and facts
        alt Still eligible
            API->>DB: Consume reservation and create one assignment atomically
            API-->>R: Scoped version permission
        else Changed circumstances
            API->>DB: Close invitation, free slot and record reason
            API-->>R: Invitation no longer available
        end
    else Stale or ineligible
        API-->>E: Conflict with safe reason and refresh instruction
    end
```

## 2. Module ownership

| Module | Responsibilities and interfaces | Critical invariant |
|---|---|---|
| Identity and policy | Sessions, profile, roles, per-resource permissions, field projections and revocation | Session and database context derived server-side on every transaction |
| Submission and editorial | Own drafts, private document handles, screen, transitions, revisions, decisions and releases | Only a human command can submit or decide. Never update an immutable version. |
| Reviewer directory | Dated affiliations, domains, verified works, availability and declarations | Distinguish unverified links from dates and identities confirmed by a source |
| Assignment | Invitations, reservations, assignment access, conflict rechecks and deadline reminders | One slot per pending invitation or active assignment, never both |
| Review | Private drafts, criterion scores, attestation, evidence links, approved author projection | Review text and AI suggestions have different authorship and storage |
| M1, M2 · Documents and understanding | Byte validation → ordered spans → topic and method candidates → versioned vectors | No inferred missing passages |
| M3, M4 · Matching and conflict | Read fixed snapshot, project NetworkX graph, resolve eligibility, calculate terms, persist complete trace | Conflict is an eligibility decision outside the weighted sum |
| M5 · Overlap | Authorized corpus partition → lexical and dense candidates → aligned passages | No global private index accessible to users |
| M6, M7 · Review assistance | Retrieve within permitted representation, generate, validate and route to reviewer | No mutation tools or editorial rights for any model |
| M8 · Blind review | Derivative, identity scan, manual clearance, sanitized downstream analysis | All reviewer-facing artifacts derive from the approved bytes |
| M9–M11 · Analysis | Criterion disagreement, reporting checklist, version comparison and human resolution | Analysis cannot close a concern or trigger an outcome |
| M12 · Analytics and notifications | Scoped queries, status transitions, read receipts, filtered exports and usage | Reconcile against persistent records and projected release status |
| Operations and research | Jobs, logs, model registry, isolated import, frozen evaluation, metrics | Live private documents cannot enter model training or benchmarks by default |

Routes validate DTOs and call a domain command. Domain services validate permission and transition, manage one transaction and call repositories. Repositories bind principal, resource and purpose for every query. ML functions take typed immutable inputs and return evidence plus provenance. They cannot import routes, mutate editorial tables or fetch arbitrary URLs. External adapters implement storage, mail, inference and metadata boundaries.

## 3. Decisions and failure handling

**ADR 01 · Durable jobs.** Insert job row and pending-dispatch flag with the originating transaction. A dispatcher claims committed rows with a short lease and publishes only IDs. Reconcile pending and expired leases after crashes. Consumers compare expected version, permissions, input digest and current policy before work and again before committing. Unique request fingerprints and compare-and-set completion prevent duplicate effects. Redis is a broker, never the source of truth. One heavy worker, prefetch one, time and memory caps. Retry transient errors twice with backoff and jitter. Reject unsafe input immediately. Expose queued, running, succeeded, failed, cancelled and unavailable states. Redact errors. Never retry paid inference blindly after an ambiguous response.

**ADR 02 · Isolation.** PostgreSQL row security with default deny, forced policies on private tables, scoped views and column grants. Runtime users are non-owner without bypass rights. Migration is a separate credential. Reset transaction-local context on pool return. Reviewer reads go through assignment and approved representation joins. Worker credentials are purpose limited. Test owner versus peer, revoked grants and pooled session reuse. See [PostgreSQL row security](https://www.postgresql.org/docs/current/ddl-rowsecurity.html).

**ADR 03 · Identity and intake.** Use opaque random server-side session cookies (Secure outside isolated loopback, HttpOnly, SameSite), rotating hashed tokens, CSRF verification and origin checks on writes. Argon2id with measured cost, generic reset messages, rate limits and revocation on password or role changes. Quarantine uploads under generated keys, validate type, signature, size and parser result, reject encryption, isolate extraction with no network, restricted filesystem and limits. Serve authorized streams with private no-store, generic names and type enforcement. Protect volumes and backups with host encryption. Follow OWASP guidance on [authorization](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html), [passwords](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html) and [uploads](https://cheatsheetseries.owasp.org/cheatsheets/File_Upload_Cheat_Sheet.html).

**ADR 04 · Privacy and retention.** Local inference first. A provider switch alone is insufficient for disclosure. Require venue permission, recorded consent covering the specific version, purpose and provider, plus a second check at execution. Revoke on withdrawal. Never send identities or unrelated passages. Treat document instructions as untrusted text, separate them from instructions, allow no model tools and verify all evidence independently. See [OWASP prompt injection guidance](https://cheatsheetseries.owasp.org/cheatsheets/LLM_Prompt_Injection_Prevention_Cheat_Sheet.html). No training on private data. Proposed demo retention is 24 h for failed staging files and 30 days after demo closure for private content, derived vectors, traces and backups. Obtain institution-approved periods and exception rules before real use. Purge dependent artifacts, cache and files, record a content-free deletion event and reapply deletions after restore.

**ADR 05 · Monitoring.** Structured events include request ID, pseudonymous principal, action, resource ID, status, duration and error code. Audit role changes, sensitive reads, invitation/revocation, overrides of investigatory holds, model runs, submission, release and deletion. Avoid raw prompts, text or credentials. Restrict audit reading and disallow updates by runtime roles. Probe liveness separately from database, storage, broker, worker freshness and model readiness. A down generator degrades assistance only.

## 4. Candidate stack and resource plan

Version lines are proposed compatibility targets, not installed or tested locks. At Phase 3 resolve supported patched releases, audit advisories, test migrations and CPU wheels together and retain exact lockfiles, model revisions and container digests. A failure of one dependency is grounds to adjust its line before locking.

| Layer | Selection | Reason and integration check |
|---|---|---|
| Browser | Node 22 LTS with current patches, Next.js 16 App Router, React 19, TypeScript 5, Tailwind 4, shadcn/ui, Lucide | Typed routes and accessible reusable components. [Next.js requirements](https://nextjs.org/docs/app/guides/upgrading/version-16) allow Node 22. Run ESLint explicitly. |
| Interaction | TanStack Query 5, React Hook Form 7, Zod, Recharts, PDF.js via React-PDF, Cytoscape.js | Clear scoped caches on logout. Runtime form validation, charts, page coordinates and interactive graph. Pin matching PDF.js worker. |
| HTTP | CPython 3.12 via [uv](https://docs.astral.sh/uv/), FastAPI, Pydantic 2, Uvicorn, SQLAlchemy 2, psycopg 3, Alembic | One typed REST/OpenAPI contract, normal transactions, migrations and shared Python inference code. |
| Persistence | PostgreSQL 16 with [pgvector 0.8.x](https://github.com/pgvector/pgvector), private disk via storage interface | Relational integrity, text search and exact vector search in one access boundary. Move to private object storage only when needed. |
| Jobs | Celery 5 with Redis-compatible broker, Linux Compose via WSL2 | [Celery does not support native Windows](https://docs.celeryq.dev/en/stable/faq.html#does-celery-support-windows). Check [Docker Desktop prerequisites](https://docs.docker.com/desktop/setup/install/windows-install/) and licensing. Select a supported Redis release with compatible license before locking. |
| PDFs | pdfplumber first, PyMuPDF if distribution permits, optional Tesseract | Preserve coordinates and test columns and tables. [PyMuPDF is dual licensed](https://pymupdf.readthedocs.io/en/latest/about.html). Decide AGPL compatibility before adoption. |
| ML | NumPy, pandas, scikit-learn, CPU PyTorch, Sentence Transformers, NetworkX | Reproducible baselines, small cached vectors, inspectable relationship paths. Evaluate spaCy, KeyBERT and larger encoders only as measured alternatives. |
| Generation | Local llama.cpp with quantized test model and Pydantic validation, optional LangGraph after baseline | Bounded offline generation. No hosted dependency or mandatory orchestration framework for retrieval. |
| QA and delivery | Git, GitHub Actions, Compose, pytest, HTTPX, Ruff, mypy, Vitest, Playwright, ESLint, TypeScript, OpenAPI and optional Postman | Contract, authorization, integration, scientific regression and browser tests against real disposable PostgreSQL. |

Target i5-1235U, 16 GB RAM, Iris Xe and 512 GB SSD. Keep Windows and IDE headroom. Start with one worker, two CPU inference threads, embedding batches of eight, one loaded encoder and one generation request. Evict inactive models, cap model cache and use a 2,048-token trial generation context. Disable OCR and advanced models by default. Measure peak process and WSL memory before raising limits. Never require CUDA.

## 5. Proposed repository tree

The current workspace is the project root. This tree is the target layout. The Phase 3 implementation keeps small identity modules directly under `backend/app/` and adds directories as each workflow grows.

```text
Peer-review/
  MASTER_PROMPT.md  PROJECT_STATUS.md  ARCHITECTURE.md  EXPERIMENTS.md
  README.md  .env.example  .gitignore  docker-compose.yml
  .github/workflows/{checks,evaluation}.yml
  frontend/
    app/{(public),(account),author,reviewer,editor,admin,notifications}/
    components/{ui,layout,charts,documents}/
    features/{identity,submissions,matching,review,decisions,analytics}/
    hooks/  lib/  services/  types/  public/  tests/{unit,e2e}/
    package.json  package-lock.json  tsconfig.json  next.config.ts
  backend/
    app/
      main.py  api/v1/  core/  db/  models/  schemas/  repositories/
      services/{identity,manuscripts,reviewers,assignments,reviews,editorial,analytics}/
      integrations/{storage,mail,providers,metadata}/  workers/  utils/
      ai/
        document_processing/  preprocessing/  classification/  embeddings/
        recommendation/  knowledge_graph/  conflict_detection/  similarity_detection/
        rag/  agents/  anonymization/  disagreement/  reproducibility/  revisions/  evaluation/
    alembic/versions/  alembic.ini  pyproject.toml  uv.lock
    tests/{unit,integration,contracts,security,fixtures}/
  research/
    datasets/{manifests,annotation_guides}/  notebooks/  experiments/
    benchmarks/  results/  visualizations/
  infrastructure/{docker,scripts}/
  docs/
    requirements/SRS.md  architecture/{AI,DATA_MODEL}.md  api/V1.md
    research/{PROPOSAL,DATA}.md  DELIVERY.md  diagrams/  report/  presentation/
```

Use an external private data root for original files, anonymized derivatives, database volumes, model caches, snapshots, annotations, run traces, demo fixtures and backups. Exclude real environment files, credentials, PDFs, local databases, caches, restricted datasets and generated content from version control. Track safe manifests, checksums where permitted, source code and approved aggregates only.

The future `.env.example` documents database and broker URLs, storage and cache paths, session lifetime and secret reference, allowed origin, mail transport, upload limits, model ID and revision, concurrency, provider mode, external disclosure switch (off), token/time budgets and retention intervals. Startup must reject unsafe defaults outside development. Persist ranking and conflict policies by version in the database.
