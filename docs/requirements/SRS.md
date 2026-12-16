# Software requirements specification

PeerLens AI · Draft 0.1 · [Project index](../../PROJECT_STATUS.md) · [API](../api/V1.md) · [Data model](../architecture/DATA_MODEL.md)

## 1. Intended use and scope

A single editorial office manages confidential, English-language computing manuscripts. A submission consists of immutable numbered versions. A version is one review round. The author of record manages the submission. Named coauthors are metadata unless separately granted access in a future policy. Each round has an accountable handling editor and normally two distinct submitted reviews. Reviewers advise. Only the editor decides and separately releases an approved package. The administrator maintains accounts and configuration. A research operator works with approved, disjoint exports.

**P0** is the minimum working vertical workflow, including a real local evidence-grounded generation path and E1 evaluation. **P1** adds depth to the final demonstration. **P2** is conditional on time and evidence. These are proposed acceptance criteria. No feature has passed yet.

| Delivery | Included | Completion boundary |
|---|---|---|
| P0 | Accounts, scoped roles, reviewer profiles, PDF and metadata, isolated extraction, topic tags, cached CPU embeddings, ranked explanations, conflict checks, invitations, two independent human reviews, retrieval and review suggestions, editor decision and release, history, private dashboard, reproducible ranking evaluation | Repeat from a clean database, restart services without data loss, demonstrate denied access and replay results. Human workflow must still work during inference outages. A disabled generator alone does not satisfy P0. |
| P1 | Basic disagreement and revision diff first, then conflict graph UI, lexical and semantic overlap, verified double-blind mode, reporting checklist, richer analytics and applicable experiments | The full brief's demonstration additionally requires disagreement, version comparison and revision resubmission. Do not call it complete with P0 alone. |
| P2 | Three-role trial then seven agents, global assignment, external literature, OCR at scale, advanced monitoring, automated exports, publication integrations | No dependency from core workflow on these additions. Evaluate before enabling. |

## 2. Actors and authorization

| Actor | Scope and granted actions | Explicit exclusions |
|---|---|---|
| Public | View landing, register as author, log in, request reset | Role selection, reviewer directory and private identifiers |
| Author | Own profile, own manuscripts, released packages, correction and revision windows | Rankings, other authors' submissions, unreleased outcomes, private notes and reviewer identity in blind modes |
| Reviewer | Own professional record and invitations. Minimal safe summary before acceptance. Read only assigned version and own review while active. See own assignment history afterward | Other reviews, author contact details, unassigned files, editorial analytics, continued file access after revocation |
| Handling editor | Assigned submissions and rounds, reviewer directory, evidence, investigation, invitation, selection, release and scoped analytics | Self-handling or reviewing own case, other editors' contents, modifying submitted review text or overriding confirmed blocks |
| Administrator | Provision roles, appoint eligible handling editor by opaque ID, manage domains, settings, imports, jobs, redacted audit, health, aggregate evaluation | Manuscript bodies, embeddings, reviewer deliberations, private suggestions, release or arbitrary impersonation |
| Worker / research operator | Worker receives one task and minimal derived access. Operator runs experiments over a separately approved snapshot | Browsing live submissions, assigning roles, submission of reviews, decisions |

Resolve one acting role per request. Author ownership, declared interests, coauthorship and recusal take precedence over grants. Only a separately appointed, non-conflicted editor may handle a case. Disallow self-promotion, log role changes and invalidate affected sessions. Review access expires at submission, cancellation, conflict, round closure or withdrawal. Treat an overdue deadline as a flag until explicitly revoked. Never disclose object existence outside scope.

```mermaid
flowchart LR
    Au[Author]
    Re[Reviewer]
    Ed[Handling editor]
    Ad[Administrator]
    Op[Research operator]
    subgraph System[PeerLens AI use cases]
        A([Submit and track manuscript])
        B([Revise and respond to released comments])
        C([Manage expertise and availability])
        D([Answer invitation or declare conflict])
        E([Inspect evidence and submit own review])
        F([Screen manuscript and select reviewers])
        G([Inspect ranking, workload and conflict paths])
        H([Compare reviews and request another])
        I([Decide and approve feedback for release])
        J([Configure roles, policies and domains])
        K([Monitor jobs and redacted audit])
        L([Evaluate approved snapshot])
    end
    Au --- A
    Au --- B
    Re --- C
    Re --- D
    Re --- E
    Ed --- F
    F -. includes .-> G
    Ed --- H
    Ed --- I
    Ad --- J
    Ad --- K
    Op --- L
    I -. released package .-> B
```

## 3. Functional requirements and acceptance tests

Each row is a release test. Use permitted test accounts and synthetic fixtures in integration tests. Test denials through both API and database roles.

| ID | Priority | Required behavior | Observable test |
|---|---|---|---|
| FR01 | P0 | Register, verify, sign in, refresh, reset and revoke sessions. Admin grants reviewer or editor status. | Duplicate or expired tokens fail. A public request with an elevated role is rejected. Logout invalidates access. |
| FR02 | P0 | Maintain names, affiliations with dates, interests, domains, expertise, publications and capacity. | Validate dates, de-duplicate DOI, disallow negative capacity and prevent lowering capacity below reservations. |
| FR03 | P0 | Save a draft with title, abstract, ordered authors, institutions, keywords and domains. Upload a private PDF and submit a validated draft exactly once. | Missing fields, corrupt, encrypted, oversized or spoofed files fail with recoverable errors. Duplicate submit creates one event. |
| FR04 | P0 | Screen, extract ordered page and section text, headings, references, tables and captions where detectable. Flag poor extraction. Allow attributed metadata corrections. | Two-column and scanned fixtures show distinct quality flags. Original bytes, correction history and coordinates survive retry. |
| FR05 | P0 | Derive tags, candidate domains, version-specific chunks and embeddings. | Show sources, model revision and time. Repeating an unchanged job reuses valid results. A model change cannot mix vectors. |
| FR06 | P0 | Rank eligible reviewers with configurable normalized features, deterministic ordering and top K. | Editor sees domain, score terms, matching concepts, supporting publications, capacity and uncertainty. No candidate yields a reasoned empty state. |
| FR07 | P0 | Screen all authors against direct conflicts and evidenced paths. Hold unresolved risks for inspection. | Confirmed reviewer absent from eligible list and blocked at invitation and acceptance. Record source, rule, path, dates and resolving editor. |
| FR08 | P0 | Invite, accept, decline, expire, revoke and reassign with deadlines and capacity reservations. | Concurrent invitations cannot take the same last slot. Expiry or decline releases it once. A late conflict revokes access and prompts replacement. |
| FR09 | P0 | Retrieve within one permitted representation, show a cited draft, let reviewers accept, edit, reject or add independent notes. | Clicking evidence opens the correct page and highlight. Invented chunk, wrong version or altered quote fails validation. No generator gives explicit unavailable state. |
| FR10 | P0 | Save private drafts and submit an attested human review with seven scores, narrative, recommendation and optional editor-only comment. | Require integers 1–5 and author-facing text. AI cannot submit. Freeze submitted review. No editor-only note appears in a release. |
| FR11 | P0 | Editor checks quorum, requests more reviews, records one outcome with rationale and approves an explicit feedback selection. | Unreleased outcomes remain invisible. Retried release creates one package and notification. Author can download only released content. |
| FR12 | P0 | Preserve status history, separate revisions, response letter and per-comment replies. | Only a released revision request authorizes the next round. Round one remains intact. Prior grants do not transfer. |
| FR13 | P0 | Persist notifications, timelines, searchable dashboards and status counts. | Reload after restart. Compare per-role totals with scoped SQL counts including a real empty dataset. |
| FR14 | P0 | Administer policies, provider switches, versioned weights, job status, imports, logs and health. | Reject negative or non-unit weights. Policy change affects new runs, stale invitations are rechecked. Admin PDF download fails. |
| FR15 | P0 | Reproduce baseline and proposed rankings, evaluation exports and run metadata. | A locked offline run on the same inputs reproduces ordered identifiers and metrics within tolerance. Demo records cannot enter evaluation. |
| FR16 | P1 | Show graph, reasons and resolution history. | A common collaborator path shows its dates and sources without a default ban. Also offer an accessible table. |
| FR17 | P1 | Compare only allowed corpus passages, separate references and cited passages, display coverage and export a restricted report. | Click both page links. Remove an access grant and verify search, cached report and export denial. No plagiarism verdict. |
| FR18 | P1 | Support double-blind and open modes alongside P0 single-blind. | Block invitation until human verification of anonymized derivative. Test metadata, URLs, logs, summaries, report and notifications for identity leakage. |
| FR19 | P1 | Compare criterion spreads, score distributions and conflicting text with escalation controls. | One review suppresses disagreement. Divergent reviews show the contributing criteria, never a bias verdict. |
| FR20 | P1 | Provide domain-dependent reporting checklist with excerpts. | Exclude inapplicable items and flag insufficient evidence. Never assert an experiment was reproduced. |
| FR21 | P1 | Display version differences and suggested resolution per concern. | Show both source locations or a missing-side marker. A human confirms resolution. |
| FR22 | P1 | Filter dated operational charts and export authorized results. | Totals reconcile under date and domain filters, including reopened rounds. |
| FR23 | P2 | Trial bounded LangGraph agents and optional global assignment. | Stop on budget, interrupt for human review, compare against single-agent and greedy controls, report unfilled demand. |

## 4. Controlled lifecycle

```mermaid
stateDiagram-v2
    [*] --> Draft
    Draft --> Submitted
    Submitted --> Screening
    Screening --> Processing
    Processing --> Failed
    Failed --> Processing
    Processing --> Recommendation
    Recommendation --> Invitation
    Invitation --> Recommendation
    Invitation --> UnderReview
    UnderReview --> Invitation
    UnderReview --> ReviewsCompleted
    ReviewsCompleted --> Evaluation
    Evaluation --> Invitation
    Evaluation --> MinorRevision
    Evaluation --> MajorRevision
    MinorRevision --> RevisionSubmitted
    MajorRevision --> RevisionSubmitted
    RevisionSubmitted --> Screening
    Evaluation --> Accepted
    Evaluation --> Rejected
    Accepted --> Archived
    Rejected --> Archived
    Withdrawn --> Archived
    Draft --> Withdrawn
    UnderReview --> Withdrawn
    Archived --> [*]
```

The diagram shows representative withdrawal edges. The table defines the exhaustive guards. Store internal state separately from the released author projection.

| From → to | Initiator and guards | Atomic effects |
|---|---|---|
| Draft → Submitted | Owner, complete metadata, validated PDF | Freeze v1 and its checksum. Establish editorial routing. |
| Submitted or RevisionSubmitted → Screening → Processing | Assigned editor acknowledges, then starts processing after format and rights check | Record screen and enqueue version job. Missing information stays in screening pending clarification. |
| Processing → Failed → Processing | Worker flags unsafe or inadequate extraction. Editor requests safe retry or verified metadata correction | Preserve failed attempt. Never substitute missing text. Unusable source may require withdrawal and a fresh submission. |
| Processing → Recommendation → Invitation | Worker commits successful pipeline and eligible list. Editor sends first valid invitation | Attach run and policy snapshot. Reserve capacity. With no candidates remain at recommendation. |
| Invitation → Recommendation or UnderReview | Last outstanding invitation closes without any active reviewer or completed review, or first reviewer accepts | Restore search or bind one assignment and version access. Additional invitations may coexist with active reviews. |
| UnderReview → Invitation or ReviewsCompleted | All active assignments close below quorum, or required distinct valid submissions reached and remaining invitations and assignments closed | Release capacity. Retain valid submissions. Replacement invitations may be sent while under review. |
| ReviewsCompleted → Evaluation → Invitation | Editor opens evaluation and optionally requests more expertise | Increment required count for additional review and reopen selection. First acceptance resumes UnderReview. |
| Evaluation → MinorRevision, MajorRevision, Accepted or Rejected | Handling editor only, met quorum, no outstanding reviews, valid rationale | Lock decision, retain prior author-visible state. Separate release authorizes selected comments and outcome. |
| Released MinorRevision or MajorRevision → RevisionSubmitted | Owner, next validated PDF, response letter and required replies | Freeze next numbered version, reset quorum and analysis, close prior permissions. Re-enter screening. |
| Any pre-decision state including Draft, Failed and RevisionSubmitted, or a released revision request → Withdrawn | Owner confirms withdrawal, no pending unreleased decision | Cancel tasks and pending invitations, revoke access, retain audit. |
| Released Accepted or Rejected, or Withdrawn → Archived | Editor after policy interval | Restrict to permitted history and apply retention policy. |

Late conflict discovered after submission but before decision invalidates that review for quorum, retains sealed history, and returns ReviewsCompleted or Evaluation to Invitation when necessary. After decision, record an incident for human investigation. Never silently change an outcome. Lock the manuscript row, compare expected state and revision counter, apply guarded transition, append history and audit, and enqueue notifications in a single transaction. Return conflict on stale writes. No generic status setter.

## 5. Non-functional acceptance targets

All quantities below are proposed engineering budgets for a local pilot. Verify using [E6](../../EXPERIMENTS.md) before claiming performance.

| ID | Requirement | Verification |
|---|---|---|
| NF01 | Privacy by default, per-object and per-field controls on HTML, JSON, downloads, search, cache and jobs. | Exercise two users per role, switched roles, expired session, inactive reviewer, withdrawn paper and direct database access. Zero cross-scope disclosures in the suite. |
| NF02 | Limit intake to 20 MiB and 50 pages initially. Sandbox parsers with no network, timeout and memory limits. | Boundary files, malformed structures, excessive content and a forced timeout fail without public files or a stuck worker. |
| NF03 | At 100 reviewers and 1,000 publications on the specified CPU, target warm p95 under 500 ms for ordinary reads with five concurrent clients and under 2 s for cached ranking. | Separate queue wait, cold loads and inference. Report actual distributions and error counts. |
| NF04 | Target a 20-page digital PDF within 60 s for extraction. One heavy job at a time. Aim for ≤8 GiB combined development services including worker. | Record peak working set, host memory pressure and wall time. Limit model context and batch size before reducing safeguards. |
| NF05 | Private local storage, revocable sessions, protected traffic outside loopback, no secrets in commits or logs. | Inspect repository, logs and browser caches. Check CSRF, throttling, session revocation, content type and denial responses. |
| NF06 | Durable state, bounded retries, atomic release, restart recovery and private backups. Proposed pilot recovery point 24 h and recovery time 4 h. | Kill worker mid-job and replay twice. Restore a test database plus matching documents and verify hashes and permissions. |
| NF07 | Reproducible scoring, model and policy provenance, schema validation and evidence lineage. | Recompute every displayed contribution to within 0.000001 of stored unrounded result. Reject a cross-version reference. |
| NF08 | Accessible, responsive keyboard operation with visible focus, labeled controls, text equivalents and WCAG 2.2 AA as design target. | Keyboard walkthrough at 360, 768 and 1440 px, focus return, contrast, zoom, screen reader and reduced-motion checks. |
| NF09 | Structured operational logs and traceable sensitive actions, sanitized errors, configurable retention. | Correlate job request to completion by ID. Exclude content, auth tokens, prompts and reviewer identities from general logs. Test purge and restore exclusions. |
| NF10 | Maintainable boundaries and offline operation after model installation. | Frozen dependencies, migration test, lint and type checks, CI and network-disabled end-to-end rehearsal. No external key needed. |

## 6. Presentation and information design

| Pages from brief | Experience and data |
|---|---|
| 1–4 · Landing, login, registration, profile | Explain human authority and privacy. Provide recovery, verification, editor-approved roles, institutional history and editable expertise. |
| 5–9 · Author dashboard, submission, details, document, timeline | Draft validation, upload progress, extraction warnings, current round and released history. Keep pending internal decisions hidden. |
| 10–14 · Reviewer dashboard, invitation, workspace, form, assistant | Upcoming deadlines, accept/decline/declare, PDF left and notes right. Evidence opens page and bounding boxes. Small screens switch tabs without losing edits. Explicit save, submit and attestation. |
| 15–18 · Editor dashboard, recommendations, explanation, graph | Queue by urgency, remaining slots, score breakdown and evidence. Separate blocked candidates from ranked choices. Show reason and keyboard alternative for each relationship path. |
| 19–23 · Similarity, disagreement, reporting checklist, comparison, decision | Inspect source passages, aligned criteria and previous replies. Preview released content separately from the decision form. |
| 24–27 · Notifications, administration, users, model evaluation | Mark read, manage grants, inspect job failures, switch policy revision, show only computed results and denominators. |

Use navy text and indigo actions, neutral surfaces, light and dark tokens, consistent typography, collapsible navigation, breadcrumbs and compact tables. Use status words alongside color. Distinguish loading, no records, insufficient evidence, denied, inference unavailable and retryable failure. Hide unfinished actions or label them unavailable with a reason. Preserve focus and drafts across page navigation.

Analytics count distinct manuscripts by current state, invitations by response, assignments by deadline, reviews by submission, revision requests by round and unresolved alerts by type. Show monthly submission cohorts, domain breakdown, active plus reserved capacity, mean turnaround from acceptance to valid submission, model usage and job status. Document time zone, interval, denominator and exclusions on every chart. Filter scope before aggregation. Never expose a small confidential cohort through an unrestricted export.
