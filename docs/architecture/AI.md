# AI and ML design · From PDF to human review

[Project index](../../PROJECT_STATUS.md) · [Data model](DATA_MODEL.md) · [Experiments](../../EXPERIMENTS.md)

This is an algorithm specification. Constants are initial engineering choices to test and freeze before evaluation. Every output carries input version and digest, actor or job, model and preprocessing revision, policy, timestamp, quality flags and references. Distinguish a zero score, an unavailable feature and a failed job.

```mermaid
flowchart TD
    PDF[Validated private PDF] --> Parse[Page spans, sections and quality]
    Parse -->|Low confidence| Hold[Manual inspection or retry]
    Parse -->|Usable| NLP[Topics, methods and embeddings]
    Profiles[Profiles and prior publications] --> Index[Cached compatible vectors]
    NLP --> Match[Score authorized candidate pool]
    Index --> Match
    Facts[Dated relationships and declarations] --> Screen[Identity and eligibility checks]
    Screen -->|Blocked or unresolved| Inspect[Separate editor inspection list]
    Screen -->|Eligible| Match
    Match --> Explain[Rank and expose component evidence]
    Explain --> Select[Editor selects and reviewer accepts]
    Parse -->|Blind mode| Blind[Anonymize and obtain human clearance]
    Blind --> Scope[Authorized version and representation]
    Parse -->|Single or open mode| Scope
    Scope --> Chunks[Section and page chunks]
    Chunks --> Search[Lexical and exact vector retrieval]
    Select --> Search
    Search --> Generate[Bounded structured generation]
    Generate --> Verify[Verify quoted spans and references]
    Verify -->|Invalid or inadequate| Abstain[Withhold or mark insufficient]
    Verify -->|Valid references| Human[Reviewer inspects, edits or rejects]
    Human --> Review[Human submits attested review]
    Review --> Compare[Compare criteria, evidence and revisions]
    Compare --> Editor[Editor decides and releases]
```

## M1 and M2 · Document representation

1. Validate and hash the immutable source. Extract word boxes and lines in page coordinates. Cluster by horizontal gaps to infer columns and isolate full-width headings, tables and captions. Compare normalized top and bottom bands across pages to flag repeated headers or footers. Preserve the original spans and page numbers even when omitted from search.
2. Detect title, authors, affiliations, abstract, keywords and numbered or typographic headings using rules and layout. Map synonyms to introduction, literature or related work, methods, setup, results, discussion, conclusion, limitations and references. Preserve raw heading and unknown regions. Link tables and figure captions to page boxes. Never synthesize an absent section.
3. Record per-page character counts, undecodable-character rate, empty-page fraction, reading-order warnings and detected section coverage. Initially flag pages with fewer than 50 usable characters or over 5% replacement characters. Inspect title pages and figures separately. Empty or corrupt extraction stops indexing. OCR is optional, labeled and rechecked. Corrections are attributed overlays. Invalidate derived runs when effective inputs change.
4. Retain a reversible map from normalized offsets to original spans. Normalize Unicode and whitespace, join likely line-break hyphens conservatively, preserve negation, formulas and technical acronyms. Exclude references from body features but keep them for citation and overlap analysis.
5. Extract TF-IDF phrases, match controlled domain aliases and identify citation markers, datasets, methods and entities by dictionaries or spaCy. Use source sentences as candidate problem, contribution, methodology, limitation and abstract-summary spans. Compare KeyBERT if practical. Mark uncertain extraction and allow correction. Avoid claims about external novelty.
6. Start with cosine to labeled domain prototypes and independently assess a one-vs-rest linear TF-IDF classifier if enough training labels exist. Tune thresholds only on validation. Permit multiple labels or abstention. Keep author labels separate from ground truth. Catalogue AI, ML, deep learning, vision, NLP, data science, cloud computing, cybersecurity, software engineering, IoT, networks, databases and configurable others.

### Encoder contract

| Candidate | Input and output | Decision |
|---|---|---|
| [all-MiniLM-L6-v2](https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2) | English spans, 384 dimensions, default 256 wordpieces, Apache-2.0 | Primary CPU candidate. Tokenize before chunking. Use saved pooling and normalize. |
| [bge-small-en-v1.5](https://huggingface.co/BAAI/bge-small-en-v1.5) | 384 dimensions, 512 tokens, MIT | Test retrieval instruction on short queries only according to the card. Keep symmetric text matching separate. |
| [e5-small-v2](https://huggingface.co/intfloat/e5-small-v2) | 384 dimensions, 512 tokens, MIT | Use `query: ` on both sides of symmetric comparisons, `query: ` and `passage: ` for retrieval. Count prefix tokens. |
| [SPECTER2](https://huggingface.co/allenai/specter2) | Title, separator and abstract with task-specific adapter. [Base configuration](https://huggingface.co/allenai/specter2_base/blob/main/config.json) has hidden size 768 and 512 positions. | Scientific document trial only. [Base](https://huggingface.co/allenai/specter2_base) lists Apache-2.0. Verify adapter rights, task, output shape, pooling and memory before selecting. No profile-to-paper equivalence assumed. |

Pin repository commit, artifact checksum, tokenizer, pooling, sequence budget, prefix, dtype and library versions. Record observed vector shape and memory on a non-sensitive sample. Refuse missing licenses or incompatible dimensions at activation. No benchmark values are assumed. Lazy-load one encoder, run CPU batches and cache by scope, effective text hash and complete encoder fingerprint. Never share a content cache across private scopes.

## M3 · Explainable recommendation

### Inputs and eligibility

For submission version m at time t, freeze the permitted candidate pool, evidence and workload **before** scoring. Include every reviewer at pilot scale. A candidate must have an active approved profile, declared availability, positive maximum capacity C, fewer occupied slots L than C, and at least one usable expertise signal. L counts unexpired pending invitations plus active assignments across all manuscripts, including overdue assignments. Exclude self-review, confirmed conflicts and duplicate assignments. Separate unresolved holds from ranked eligible reviewers. Preserve reasons even for excluded candidates. Never relax eligibility to fill K.

Let `u(x)` be the unit-normalized encoder output. For a long field take the normalized mean of non-overlapping token-window vectors. Construct manuscript vector q by normalizing the weighted average of title (0.25), abstract (0.50), keywords (0.15) and methodology (0.10). Redistribute missing field weights over observed fields. Omit keyword input in a de-correlation ablation. Reviewer vector r uses only declared free-text interests and expertise descriptions. Do not concatenate publication text or the exact controlled tag list into r. Publication vectors use title and abstract only. Zero-norm vectors are missing. Remove the target work, equivalent versions and future or undated publications from historical trials.

### Five unit-scale features

| Term | Definition | Meaning and evidence |
|---|---|---|
| S | `max(0, min(1, q · r))` | Positive cosine of manuscript and profile vectors. Show source fields and raw cosine. A negative match gives no positive evidence. |
| E | `sum(idf(k) for k in M ∩ R) / sum(idf(k) for k in M)` | Coverage of canonical manuscript concepts M by declared expertise tags R. Use unique concepts, fixed synonym map and `idf = 1 + ln((N+1)/(df+1))` fitted only on allowed training profiles. Return matching terms. |
| P | Mean of the best `min(3,n)` positive-clipped paper cosines, retaining zeros | Support from n distinct verified earlier publications. Show titles, IDs, dates and scores. A short history has lower evidence count, not an automatic penalty for missing slots. |
| A | `(C − L) / C` | Fraction of available capacity left. Return reserved, assigned and maximum counts. A full reviewer is already ineligible. |
| T | `(on_time + 2) / (completed + 4)` | Smoothed historical punctuality using an initial Beta(2,2) prior. Count only valid completed assignments before t, use the recorded effective deadline, exclude cancelled or invalid reviews. No history gives 0.5. |

When M or R is unknown, E is missing. Explicitly disjoint observed sets give zero. Missing publications or profile yield missing P or S. Exclude candidates lacking all three from automated matching and flag for profile completion. Maintain a separate count of censored overdue assignments since completed-only T can favor non-completion. Test this bias by dropping T.

For observed content terms O drawn from S, E and P, use non-negative weights summing to one and a positive total observed content weight. The default is `w = (0.40, 0.25, 0.15, 0.10, 0.10)`.

```text
B = wS + wE + wP
effective_j = B × wj / sum(wk for k in O)     for j in O
score = sum(effective_j × feature_j for j in O) + wA × A + wT × T
fully observed score = 0.40 S + 0.25 E + 0.15 P + 0.10 A + 0.10 T
```

This preserves the expertise budget when evidence is incomplete. Capacity and speed cannot become dominant solely because a publication list is missing. If an ablation gives zero weight to every available content term, mark that candidate unscorable for that variant, report coverage and compare on the common scorable subset as a sensitivity check. A single observed term can be overconfident. Flag sparse profiles, report their performance separately and compare neutral imputation.

**Arithmetic illustration only.** With S = 0.75, E = 0.60, P = 0.70, two occupied slots out of four and no history, contributions are 0.300, 0.150, 0.105, 0.050 and 0.050. The sum is 0.655. A confirmed conflict removes this candidate regardless of that sum. This is a worked example, never a predicted probability or measured result.

Sort by descending score rounded to eight decimals for reproducibility, then higher available fraction, then stable pseudonymous ID. Display rounded contributions plus unrounded export, effective weights, missingness, evidence and policy revision. Keep the scored snapshot immutable and recheck eligibility inside the invitation transaction. Estimate feature correlations and compare leave-one-out rankings before arguing that E and P add independent value.

### Optional global allocation

For eligible edge (m,r), binary x selects a reviewer at most once per paper. Require sum over reviewers equal requested slots d for each manuscript and sum over manuscripts no greater than remaining slots per reviewer. Remove edges below a validated expertise floor using content terms only. Maximize total match minus λ times the sum of squared post-assignment utilization fractions. Implement with min-cost flow using a unit-capacity arc per remaining slot with increasing marginal cost. Compare with greedy in a fixed order under identical constraints. If infeasible, maximize filled slots first, report shortfalls, then optimize the feasible allocation. Never create a forbidden edge. Editor approval is still necessary.

## M4 · Conflict evidence

Project people, works, institutions, organizations and projects from dated rows into NetworkX. Derive AUTHORED and AFFILIATED_WITH from joins, CO_AUTHORED from shared works, COLLABORATED_WITH from documented projects or explicit facts, SUPERVISED_BY from directed facts, DECLARED_CONFLICT from declarations. Require source, observation date and identity resolution. Normalize institutions and ORCID where present. Name or email-domain similarity alone does not confirm identity.

| Category | Proposed pilot policy | Effect |
|---|---|---|
| Confirmed | Verified identity overlap, declared conflict, verified supervisory relation or verified coauthorship in the previous three calendar years | Block. A factual correction requires provenance and a fresh run. Never waive a confirmed fact from the assignment screen. |
| Potential | Same current institution, active shared project, old or undated collaboration, uncertain person linkage | Hold for editor to document clearance or confirm. |
| Indirect | Shared collaborator on two distinct prior papers | Display the bounded two-hop person path. No automatic ban. Escalate if policy requires. |
| No known conflict | Required checks ran on sufficient available records with no match | Eligible subject to other rules. Record sources checked. |
| Insufficient information | Identity, author list or required source coverage incomplete | Hold until human investigation and recorded disposition. Retain uncertainty. |

These are configurable study assumptions. Compare inclusive dates against t, disregard later evidence in historical runs, examine every author and union all reasons using the strictest disposition. A path like reviewer → paper A → collaborator → paper B → author explains an alert. Missing graph edges cannot certify absence. Recompute on new declarations, accepted invitations, affiliation changes and new versions. Revoke active access when required.

## M5 · Similarity

Use only a corpus with explicit rights for the requesting actor and task. Partition before retrieval. Exclude the same work and versions, split bibliography, mark quotations and citation windows. Compare normalized word five-gram Jaccard and TF-IDF cosine with paragraph embeddings. Retrieve top candidates per channel, fuse ranks, align original character spans, merge overlaps and optionally rerank on validation. Report lexical and semantic scores separately, number and type of documents searched, excluded regions and unique covered body characters divided by eligible body characters. Provide matching section, page, boxes and allowed source ID on both sides. A similarity score cannot establish plagiarism. Empty corpus means unavailable.

## M6 and M7 · Evidence-grounded assistance

1. Authorize active assignment and exact document representation before every retrieval. Split on section and page boundaries into up to 192 encoder tokens with up to 32 tokens of overlap, respecting sentence boundaries and mapping to original offsets. Short chunks remain short. Carry manuscript, version, document, section, page, chunk, model and text hashes.
2. Retrieve top 20 each by PostgreSQL full-text rank and exact cosine in that scope. Combine using reciprocal rank fusion `sum(1/(60 + rank))` for ranks starting at one. Deduplicate overlapping spans and take up to four passages within the actual generation budget. Reserve prompt and output space. Record retrieval ranks. Validate optional reranking separately.
3. Query by rubric covering problem, objectives, claims, methods, design, datasets, baselines, metrics, statistics, conclusions, limitations, clarity, reproducibility and ethics. Treat retrieved text as quoted data. No browsing, tool calls, self-assignment or outcome prediction. Propose a local trial of [Qwen2.5-1.5B-Instruct Q4_K_M](https://huggingface.co/Qwen/Qwen2.5-1.5B-Instruct-GGUF) via llama.cpp, Apache-2.0 per card. Test quality and CPU memory before adopting. Optional remote provider requires the [disclosure controls](../../ARCHITECTURE.md).
4. Validate strict Pydantic fields for title, category, description, severity, improvement, verification state and a list of chunk ID, document version, section, page, quote and offsets. Reject unknown fields, invalid enums or out-of-scope citations. Allow an explicit insufficient-evidence response with no allegation. Never infer an absent experiment from failed retrieval.
5. Re-resolve against the authorized extracted source, verify exact span or reversible whitespace normalization and page boxes, bind the source digest and mark only the quotation as checked. Human assessment establishes whether the quote supports the claim. Invalid evidence is withheld. Deduplicate near-identical findings and quarantine contradictions. Allow one repair attempt within budget. Preserve the original draft and record accept, edit or reject separately. Independent observations require no AI.
6. If generation is unavailable, show source search and the human form with a clear reason. Do not substitute scripted feedback. The system cannot submit a review. Reviewer checks every incorporated item and attests to the final text.

**Conditional extension.** Establish a single generator first. In LangGraph start with manuscript analysis, methodology critique and evidence verification. Typed state holds authorized IDs, retrieved spans, unresolved issues, candidates, validated items, trace, model and budgets. Route insufficient context to abstention, invalid output to one bounded retry and success to a human checkpoint. Add literature from approved sources, statistics and reproducibility in parallel only if resource limits allow, then verification and report consolidation for seven roles. Serialize model calls on the laptop. Trial caps per manuscript are 12 model calls, 24,000 total tokens, five minutes and zero paid spend by default. Save actual token, elapsed and cost data when available, mark unknown usage explicitly. E4 compares matched total budgets.

## M8–M12 · Interpretation and control

- **Blind review.** Single-blind hides reviewers from authors. Open mode requires advance consent and an explicit identity release policy. In double-blind mode remove file metadata, annotations, hidden layers and identifying text by true redaction in a separate derivative. Scan names, institutions, acknowledgements, links, self-references and extracted text. Require editor inspection before invitation. Re-extract, re-index and regenerate reviewer material solely from that derivative. Retain original privately. Test all output channels. No guarantee of perfect anonymity.
- **Disagreement.** For each of seven criteria show n, mean, median, sample SD and range for at least two valid independent scores. Flag range ≥2 on the five-point scale initially. Show paired excerpts, negation and semantic similarity for manual contradiction checks. Distance alone cannot prove contradiction or bias. Use ordinal agreement across multiple comparable items with overlapping raters and variability, never a reliability coefficient from one manuscript. See E7.
- **Reporting completeness.** Check dataset name, source and access, code, architecture, hyperparameters, training, hardware, dependencies, seeds, metrics, baselines, split, setup, statistics and limitations. Record present (1), partial (0.5), missing (0 after adequate inspection), inapplicable or insufficient evidence. Exclude inapplicable items. Report a lower and upper fraction over applicable items by assigning unknowns 0 and 1, plus assessed coverage. With none applicable show undefined. Link supporting spans or inspected scope. This measures reporting only.
- **Revision.** Align headings, then paragraphs by order and cosine. Highlight exact additions and removals separately from semantic matches. Link each released concern to the author's reply and both versions. Suggest addressed, partial, unaddressed or manual verification, with explicit missing-side markers. Require reviewer or editor confirmation.
- **Analytics.** Aggregate authorized transactions and job telemetry as defined in the [SRS](../requirements/SRS.md). Separate delayed jobs from delayed reviewers. Distinguish no data from zero.
