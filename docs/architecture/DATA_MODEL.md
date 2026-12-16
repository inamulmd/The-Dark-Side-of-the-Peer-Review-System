# PostgreSQL data model and entity relationships

[Project index](../../PROJECT_STATUS.md) · [Architecture](../../ARCHITECTURE.md) · [API](../api/V1.md)

Proposed logical schema, before migrations. One installation and one review round per frozen version. Core relational data stays normalized. JSON stores bounded, schema-validated artifacts such as layout boxes, frozen policy settings and evaluation configurations. It must never replace a permission join. Historical snapshots intentionally preserve what the editor saw.

## Dictionary conventions and access

Every row below **also** has `id uuid PRIMARY KEY`, `created_at timestamptz NOT NULL` and `updated_at timestamptz NOT NULL`, initially UTC transaction time. Mutable rows refresh the latter automatically. Immutable records keep both equal. Default columns are NOT NULL. `?` marks nullable. `field>table` denotes a UUID foreign key to that table's id. A unique FK is one-to-one at most. Other FKs are many-to-one. Each ER diagram shows all outgoing foreign keys of its listed tables, including references into earlier diagrams. The dictionary supplies column names and checks.

- `t` text, `i` integer, `b` boolean, `d` date, `z` timestamptz, `j` JSONB, `f` double precision, `n` numeric(14,6), `h` bytea SHA-256 digest of 32 bytes, `v` vector(384), `ts` tsvector. All text fields have field-specific nonblank and length limits. Reject non-finite floats. All date intervals must be ordered, counts and costs nonnegative. Enforce each named enum in the SRS or AI specification through CHECK or lookup. Percent fractions lie in [0,1].
- `U(a,b)` unique combination, `I` extra B-tree index unless marked GIN. Every PK and unique key is indexed. Add an index beginning with each FK unless already covered. Optional unique values may repeat NULL unless explicitly constrained. “PK only” allows repeated events. Partial uniqueness uses the stated predicate.
- **R** means restrictive FK deletion, archive or deactivate by default. **C(parent)** means cascade only from the named parent during authorized purge, other FKs restrict. **F** freezes history with restrictive references. No normal runtime deletion of frozen rows. Retention jobs purge child-first in one authorized workflow after holds expire. Physically erase blobs and vectors, expire backups and keep content-free audit receipts. User deactivation revokes sessions and replaces identifying fields where allowed. Never cascade user deletion through decisions.
- Access codes apply to both reads and commands, narrowed by the SRS. **S** self, **A** submission owner, **V** assigned reviewer for that version or own invitation only, **E** appointed editor, **H** administrator with sanitized projection, **W** scoped internal service, **X** isolated research role, **D** authenticated safe directory fields. A slash separates permitted audiences, not unrestricted write authority. Only service commands can change state. `V*` requires the approved representation. `A*` requires the released projection. Raw credentials are service-only. Default deny for all other combinations.

## 1. Identity, directory and source facts

| Table and purpose | Columns in addition to common fields | Constraints and additional indexes | Deletion and access |
|---|---|---|---|
| `people` · Canonical person, including coauthors without accounts | `display_name:t orcid:t?` | U(orcid) checked identifier, I(display_name) | R S/E/W |
| `users` · Account and author profile | `person>people email:t password_hash:t status:t verified_at:z? bio:t?` | U(person) U(lower(email)) active/disabled/pending | R S/H/W |
| `roles` · Four role definitions | `code:t` | U(code) author/reviewer/editor/admin | R D/H |
| `user_roles` · Grant history | `account>users role>roles grantor>users? revoked_at:z?` | U(account,role) while unrevoked, bootstrap grantor exception logged | R S/H/W |
| `credentials` · Hashed sessions, verification and reset tokens | `account>users digest:h purpose:t active_role:t? expires:z consumed:z?` | U(digest) expires after creation, check active session role against live grants, I(expires) | C(account) W |
| `institutions` · Canonical institution or organization | `name:t ror:t? kind:t` | U(ror) I(name) verified merge only | R D/H |
| `affiliations` · Dated person membership | `person>people institution>institutions starts:d ends:d? source:t verified:b` | U(person,institution,starts) I(institution,ends) | R S/E/W |
| `domains` · Configurable research catalogue | `name:t active:b` | U(lower(name)) | R D/H |
| `reviewers` · Approved profile and capacity lock | `account>users interests:t? available:b capacity:i` | U(account) capacity ≥0, I(available,capacity) | R S/E/W |
| `expertise` · Expertise tags by domain | `reviewer>reviewers domain>domains tag:t` | U(reviewer,domain,tag) normalized tag | C(reviewer) S/E/W |
| `sources` · Imported or curated source and permissions | `provider:t external_id:t terms:t scope:t observed:z digest:h` | U(provider,external_id,digest) I(scope,observed) | F E/H/W |
| `publications` · Prior works and permitted corpus metadata | `source>sources doi:t? title:t abstract:t? published:d? canonical_key:t` | U(canonical_key) U(lower(doi)) I(published) | R S/E/W |
| `publication_authors` · Bibliography and verified reviewer history via person | `work>publications person>people ordinal:i verified:b` | U(work,ordinal) U(work,person) ordinal ≥1 | C(work) S/E/W |
| `projects` · Evidenced joint research project | `source>sources title:t starts:d? ends:d?` | U(source,title) | R E/W |
| `project_members` · Participant membership | `project>projects person>people starts:d? ends:d?` | U(project,person) per documented membership | C(project) E/W |
| `relationships` · Sourced professional edge | `subject>people counterpart>people kind:t starts:d? ends:d? source>sources verified:b` | U(subject,counterpart,kind,source) distinct people, canonical order if symmetric | R E/W |
| `policies` · Immutable configuration version | `family:t revision:i config:j author>users effective:z` | U(family,revision) I(family,effective) validate weights, conflict windows and budgets | F H/E/W |
| `models` · Model and preprocessing fingerprint | `repository:t revision:t fingerprint:h dimensions:i? license:t purpose:t` | U(fingerprint) dimensions positive for encoder, I(purpose) | F H/W/X |

```mermaid
erDiagram
    people ||--o| users : "person"
    users ||--o{ user_roles : "account"
    roles ||--o{ user_roles : "role"
    users |o--o{ user_roles : "grantor"
    users ||--o{ credentials : "account"
    people ||--o{ affiliations : "person"
    institutions ||--o{ affiliations : "institution"
    users ||--o| reviewers : "account"
    reviewers ||--o{ expertise : "reviewer"
    domains ||--o{ expertise : "domain"
    sources ||--o{ publications : "source"
    publications ||--o{ publication_authors : "work"
    people ||--o{ publication_authors : "person"
    sources ||--o{ projects : "source"
    projects ||--o{ project_members : "project"
    people ||--o{ project_members : "person"
    people ||--o{ relationships : "subject"
    people ||--o{ relationships : "counterpart"
    sources ||--o{ relationships : "source"
    users ||--o{ policies : "author"
    models {
        uuid id PK
    }
```

## 2. Submissions, representations and tasks

| Table and purpose | Columns in addition to common fields | Constraints and additional indexes | Deletion and access |
|---|---|---|---|
| `manuscripts` · Submission identity and state | `owner>users editor>users? state:t mode:t lock_no:i required_reviews:i` | I(owner,state) I(editor,state,updated_at) editor differs from owner, quorum ≥1 | R A/E/W |
| `versions` · Mutable draft then frozen round | `paper>manuscripts number:i title:t? abstract:t? submitted:z? response_letter:t?` | U(paper,number) number ≥1, complete on submit, one open draft per paper | R A/E/V*/W |
| `version_authors` · Ordered author and display snapshot | `version>versions person>people position:i printed_name:t` | U(version,position) U(version,person) position ≥1 | C(version) A/E/W |
| `author_institutions` · Version-specific author affiliations | `author>version_authors institution>institutions printed_name:t` | U(author,institution) | C(author) A/E/W |
| `version_domains` · Selected or inferred labels | `version>versions domain>domains origin:t confidence:f?` | U(version,domain,origin) bounded confidence | C(version) A/E/V*/W |
| `keywords` · Version keyword set | `version>versions term:t origin:t` | U(version,term,origin) normalized term | C(version) A/E/V*/W |
| `documents` · Private representation and clearance | `version>versions kind:t storage_key:t digest:h bytes:i pages:i cleared_by>users? cleared_at:z?` | U(storage_key) U(version,kind,digest) positive sizes, clearance fields paired, one original per frozen version | R A/E/V*/W |
| `permissions` · External processing consent record | `version>versions grantor>users purpose:t provider:t granted:z revoked:z?` | U(version,grantor,purpose,provider) while active, revoked ≥ granted | R A/E/W |
| `jobs` · Durable scoped task and dispatch lease | `version>versions? requester>users kind:t fingerprint:h status:t attempt:i lease_until:z? dispatched:z? finished:z? error_code:t? usage:j` | U(fingerprint) I(status,lease_until) attempt ≤3, version required for paper tasks | R S/E/H/W |
| `job_models` · Model provenance for multi-stage tasks | `job>jobs model>models step:t` | U(job,model,step) | C(job) W/H |
| `extractions` · Processed output version | `document>documents job>jobs quality:j body_hash:h` | U(job) I(document,created_at) validated quality flags | F A/E/V*/W |
| `corrections` · Attributed metadata proposals and overlays | `extraction>extractions actor>users field:t replacement:t reason:t kind:t` | PK only, I(extraction,field,created_at) author proposal or editor-approved overlay, allowed fields only | F A/E/W |
| `sections` · Raw and canonical headings and spans | `extraction>extractions ordinal:i heading:t? category:t page_from:i page_to:i text_body:t layout:j` | U(extraction,ordinal) 1 ≤ page_from ≤ page_to | C(extraction) A/E/V*/W |
| `chunks` · Page-contained retrieval evidence | `section>sections ordinal:i page:i start_offset:i end_offset:i body:t boxes:j search:ts` | U(section,ordinal) end_offset > start_offset ≥0, GIN(search) | C(section) E/V*/W |
| `embeddings` · Exactly one encoded subject | `model>models version>versions? chunk>chunks? reviewer>reviewers? work>publications? passage>corpus_passages? input_hash:h value:v` | U(model,subject,input_hash) per non-null FK, exactly one subject, unit norm and matching model | R W |
| `history` · Append-only state transitions | `paper>manuscripts version>versions actor>users? seq:i before_state:t? after_state:t reason_code:t` | U(paper,seq) validate legal edge, worker has no human actor | F A/E/W |
| `corpus_passages` · Explicitly authorized comparison excerpts | `work>publications page:i section:t ordinal:i body:t boxes:j search:ts` | U(work,page,ordinal) page ≥1, GIN(search) | C(work) E/W |

```mermaid
erDiagram
    users ||--o{ manuscripts : "owner"
    users |o--o{ manuscripts : "editor"
    manuscripts ||--o{ versions : "paper"
    versions ||--o{ version_authors : "version"
    people ||--o{ version_authors : "person"
    version_authors ||--o{ author_institutions : "author"
    institutions ||--o{ author_institutions : "institution"
    versions ||--o{ version_domains : "version"
    domains ||--o{ version_domains : "domain"
    versions ||--o{ keywords : "version"
    versions ||--o{ documents : "version"
    users |o--o{ documents : "cleared_by"
    versions ||--o{ permissions : "version"
    users ||--o{ permissions : "grantor"
    versions |o--o{ jobs : "version"
    users ||--o{ jobs : "requester"
    jobs ||--o{ job_models : "job"
    models ||--o{ job_models : "model"
    documents ||--o{ extractions : "document"
    jobs ||--o| extractions : "job"
    extractions ||--o{ corrections : "extraction"
    users ||--o{ corrections : "actor"
    extractions ||--o{ sections : "extraction"
    sections ||--o{ chunks : "section"
    models ||--o{ embeddings : "model"
    versions |o--o{ embeddings : "version"
    chunks |o--o{ embeddings : "chunk"
    reviewers |o--o{ embeddings : "reviewer"
    publications |o--o{ embeddings : "work"
    corpus_passages |o--o{ embeddings : "passage"
    manuscripts ||--o{ history : "paper"
    versions ||--o{ history : "version"
    users |o--o{ history : "actor"
    publications ||--o{ corpus_passages : "work"
```

## 3. Selection, assignment and human review

| Table and purpose | Columns in addition to common fields | Constraints and additional indexes | Deletion and access |
|---|---|---|---|
| `ranking_runs` · Frozen shortlist context | `version>versions policy>policies job>jobs snapshot_hash:h inputs:j as_of:z` | U(job) I(version,as_of) immutable model and pool manifest | F E/W |
| `candidates` · Reviewer disposition per run | `run>ranking_runs reviewer>reviewers eligibility:t rank:i? score:f? capacity:i occupied:i explanation:j` | U(run,reviewer) U(run,rank) rank positive and score bounded only if eligible | F E/W |
| `features` · Reconstruct score contributions | `candidate>candidates term:t value:f? weight:f evidence:j` | U(candidate,term) S/E/P/A/T only, missing term has zero effective weight | C(candidate) E/W |
| `conflicts` · Declaration or computed relationship finding | `version>versions reviewer>reviewers candidate>candidates? category:t rule:t reason:t path:j source:t event_date:d? declared_by>users?` | PK only, I(version,reviewer,category) declaration requires actor | F E/W |
| `resolutions` · Human disposition history | `finding>conflicts editor>users result:t rationale:t` | PK only, I(finding,created_at) confirmed block cannot be waived | F E/W |
| `invitations` · One pending reservation and response history | `candidate>candidates version>versions reviewer>reviewers sender>users state:t expires:z due:z answered:z?` | U(version,reviewer) while pending, I(reviewer,state,expires) due after expiry | R V/E/W |
| `assignments` · Accepted access and occupied slot | `invitation>invitations version>versions reviewer>reviewers state:t accepted:z deadline:z closed:z?` | U(invitation) U(version,reviewer) deadline after acceptance, I(reviewer,state,deadline) | R V/E/W |
| `reviews` · Human draft and signed submission | `assignment>assignments recommendation:t? summary:t? private_note:t? submitted:z? attested:b invalidated:z?` | U(assignment) require attestation, summary and advisory outcome at submission | R V/E/S/W |
| `scores` · Criterion ratings | `review>reviews criterion:t value:i` | U(review,criterion) seven allowed criteria, value 1–5 | C(review) V/E/W |
| `comments` · Structured human observations | `review>reviews body:t category:t audience:t chunk>chunks?` | PK only, I(review,audience) author or editor audience | C(review) V/E/W |
| `suggestions` · Private generated observation and disposition | `job>jobs assignment>assignments title:t category:t detail:t severity:t improvement:t verification:t disposition:t edited_text:t? incorporated_in>comments?` | PK only, I(assignment,disposition) incorporation needs human action | R V/W |
| `evidence` · Quoted spans checked against source | `suggestion>suggestions chunk>chunks quote:t start_offset:i end_offset:i verified_at:z?` | U(suggestion,chunk,start_offset) valid bounds and exact quote | C(suggestion) V/W |
| `decisions` · Frozen decision with separate release | `version>versions editor>users outcome:t rationale:t released_at:z? released_by>users?` | U(version) four outcomes, release fields paired and set once | F E/A*/W |
| `released_comments` · Approved immutable author projection | `decision>decisions comment>comments approved_text:t display_label:t` | U(decision,comment) valid submitted author-facing review only | F E/A*/W |
| `responses` · Revision reply and human resolution | `version>versions released>released_comments reply:t proposed:t? confirmed:t? confirmed_by>users? support:j` | U(version,released) earlier round same paper, confirmation requires human | R A/E/W |

```mermaid
erDiagram
    versions ||--o{ ranking_runs : "version"
    policies ||--o{ ranking_runs : "policy"
    jobs ||--o| ranking_runs : "job"
    ranking_runs ||--o{ candidates : "run"
    reviewers ||--o{ candidates : "reviewer"
    candidates ||--o{ features : "candidate"
    versions ||--o{ conflicts : "version"
    reviewers ||--o{ conflicts : "reviewer"
    candidates |o--o{ conflicts : "candidate"
    users |o--o{ conflicts : "declared_by"
    conflicts ||--o{ resolutions : "finding"
    users ||--o{ resolutions : "editor"
    candidates ||--o{ invitations : "candidate"
    versions ||--o{ invitations : "version"
    reviewers ||--o{ invitations : "reviewer"
    users ||--o{ invitations : "sender"
    invitations ||--o| assignments : "invitation"
    versions ||--o{ assignments : "version"
    reviewers ||--o{ assignments : "reviewer"
    assignments ||--o| reviews : "assignment"
    reviews ||--o{ scores : "review"
    reviews ||--o{ comments : "review"
    chunks |o--o{ comments : "chunk"
    jobs ||--o{ suggestions : "job"
    assignments ||--o{ suggestions : "assignment"
    comments |o--o{ suggestions : "incorporated_in"
    suggestions ||--o{ evidence : "suggestion"
    chunks ||--o{ evidence : "chunk"
    versions ||--o| decisions : "version"
    users ||--o{ decisions : "editor"
    users |o--o{ decisions : "released_by"
    decisions ||--o{ released_comments : "decision"
    comments ||--o{ released_comments : "comment"
    versions ||--o{ responses : "version"
    released_comments ||--o{ responses : "released"
    users |o--o{ responses : "confirmed_by"
```

## 4. Diagnostics, operations and independent evaluation

| Table and purpose | Columns in addition to common fields | Constraints and additional indexes | Deletion and access |
|---|---|---|---|
| `disagreements` · Criterion statistics for a fixed review set | `version>versions job>jobs criterion:t review_set:h count:i mean:f median:f sd:f spread:i detail:j` | U(job,criterion) count ≥2, spread 0–4, SD nonnegative | F E/W |
| `similarity_reports` · Search scope and summary | `job>jobs version>versions corpus_hash:h coverage:j lexical:f? semantic:f?` | U(job) normalized lexical and cosine semantic with declared scales | F E/W |
| `matches` · Scoped passage pair | `report>similarity_reports chunk>chunks passage>corpus_passages lexical:f semantic:f spans:j attribution:t` | U(report,chunk,passage) cosine in [−1,1] | C(report) E/W |
| `assessments` · Reporting checklist evidence | `job>jobs version>versions criterion:t status:t chunk>chunks? details:t` | U(job,criterion) five reporting statuses | F E/V*/W |
| `comparisons` · Version alignment and diff artifact | `job>jobs earlier>versions later>versions changes:j` | U(job) earlier and later ordered within one paper | F A/E/W |
| `notifications` · In-app, sanitized notice | `recipient>users paper>manuscripts? event_key:t kind:t read_at:z?` | U(recipient,event_key) I(recipient,read_at,created_at) | C(recipient) S/W |
| `audit` · Append-only minimal action receipt | `actor>users? action:t object_kind:t object_key:t request_id:t result:t` | PK only, I(request_id) I(object_kind,object_key,created_at) no content | F H/W |
| `request_keys` · Idempotent command receipt | `actor>users route:t key_hash:h input_hash:h result_id:uuid expires:z` | U(actor,route,key_hash) I(expires) opaque receipt only | C(actor) W |
| `datasets` · Isolated immutable dataset manifest | `name:t snapshot:h kind:t terms:t manifest_key:t` | U(snapshot) kind real/manual/synthetic/demo | F X |
| `experiments` · Reproducible research run | `dataset>datasets model>models? code_revision:t seed:i config:j environment:j status:t finished:z?` | PK only, I(dataset,created_at) deny demo or mixed real and synthetic claims | F X |
| `metrics` · Measured results and denominators | `experiment>experiments variant:t split:t metric:t value:f? count:i lower_bound:f? upper_bound:f? reason:t?` | U(experiment,variant,split,metric) null requires reason, ordered interval | C(experiment) X/H |

```mermaid
erDiagram
    versions ||--o{ disagreements : "version"
    jobs ||--o{ disagreements : "job"
    jobs ||--o| similarity_reports : "job"
    versions ||--o{ similarity_reports : "version"
    similarity_reports ||--o{ matches : "report"
    chunks ||--o{ matches : "chunk"
    corpus_passages ||--o{ matches : "passage"
    jobs ||--o{ assessments : "job"
    versions ||--o{ assessments : "version"
    chunks |o--o{ assessments : "chunk"
    jobs ||--o| comparisons : "job"
    versions ||--o{ comparisons : "earlier"
    versions ||--o{ comparisons : "later"
    users ||--o{ notifications : "recipient"
    manuscripts |o--o{ notifications : "paper"
    users |o--o{ audit : "actor"
    users ||--o{ request_keys : "actor"
    datasets ||--o{ experiments : "dataset"
    models |o--o{ experiments : "model"
    experiments ||--o{ metrics : "experiment"
```

## Migration scope

The 61 tables describe the full target. Tie each migration to a working flow. Add a nullable reference in a later migration if its target belongs to an optional module.

| Phase | Introduce when first needed | Defer |
|---|---|---|
| 3 | People, accounts, roles, grants, credentials, institutional profiles, domains, audit and command receipts | All AI and review tables |
| 4 | Manuscripts, versions, ordered authors, domain and keyword links, documents, jobs, extraction, corrections, sections, history and notices | External consent integration and blind clearance UI |
| 5–6 | Reviewer directory, sources, authorship, policy, models, job provenance, chunks, scoped vectors, ranking snapshots, candidates and features | Corpus passage FK until scoped similarity is enabled |
| 7–8 | Sourced relationships, conflicts, resolutions, invitations, assignments, reviews, scores, comments, suggestions and evidence | Project membership without a source, external processing permissions until provider support |
| 9–10 | Decisions, released comments, response history, disagreements and comparisons | Add optional similarity, project and checklist tables only with their feature tests |
| 11 | Isolated datasets, experiments and metrics for the evaluation dashboard | Use restricted file manifests for earlier studies |

## Integrity and physical design

- **Relationship scope.** A source key identifies the evidence behind a paper or edge. A reviewer's publication list is derived from `reviewers → users → people → publication_authors` filtered to verified authorships. A submitted author may have no login. Preserve a printed affiliation snapshot even if the directory later changes. Actor foreign keys identify accounts, never passwords. Role revocation cannot erase attribution.
- **Cross-row assertions.** Enforce redundant version and reviewer references on invitations and assignments with composite foreign keys to matching unique tuples on candidates, runs and invitations, or constraint triggers through the run. Check document, extraction, job, chunk, cited span, decision, comment and assignment ancestry in the same transaction. Only one cleared blind representation per version can be current. Every release joins the exact submitted version and an approved selection. No draft read by editors. Author release views omit raw comments, secret joins and candidate IDs.
- **Capacity.** Index active assignments and pending invitations per reviewer. Lock manuscript then reviewer in deterministic ID order for all relevant commands. Expire stale reservations, count live reservations and active assignments, enforce availability and current eligibility, then atomically convert reservation to assignment on acceptance. A clock-dependent expiration cannot be a static partial index predicate. Use stored status plus an expiry test and reconciliation. Record cancellations, invalidations and reassignment in audit.
- **Submission.** Validate full metadata, verified document and ordered authors at freeze. Lock the latest round before numbering its successor. Enforce the seven unique score categories (originality, methodology, technical quality, writing clarity, significance, experimental evaluation and reproducibility) plus a valid advisory outcome in the review submission transaction. Count valid independent reviews at decision time. Reject concurrent writes with identical expected lock numbers. Author timeline views exclude internal state until release.
- **Vector layout.** Start with exact cosine order (`<=>` distance, 1 minus distance for similarity) after joining authorized version, representation, subject and model. B-tree filter indexes and a GIN text index support the hybrid query. Keep subject-specific partial uniqueness. Different 384-dimensional encoders still occupy incompatible spaces. A 768-dimensional trial needs its own typed table or partition and indexes. Re-embed into a new revision, check completeness and atomically activate. Never pad or compare mismatched spaces.
- **Scaling criterion.** If measured latency requires approximation, compare HNSW cosine indexes per model and subject against exact results, including recall under selective filters and memory consumption. IVFFlat needs suitable training volume and tuning. Small private scopes favor exact scans. See the [pgvector indexing and filtering guide](https://github.com/pgvector/pgvector#filtering).
- **Audit and experiments.** Object keys in audit and command receipts are opaque historical references with no read permission. Validate their type in the service and reauthorize any replay. Research tables use a separate schema and credential, with sanitized model metadata available read-only and no live manuscript FK. Only publish aggregate metrics after checking rights and small-group disclosure. Keep annotation rows in versioned restricted dataset files referenced by the manifest.
- **Migration sequence.** Create extension, identities, policy and directory tables first, then submissions and documents, jobs and extractions, corpus passages before embeddings, ranking and review tables, diagnostics and research. Add row security and restricted views before any runtime grants. On a fresh disposable database test migration up, down and up, then verify denial, duplicate joins, deletion, snapshot consistency and last-slot races.
