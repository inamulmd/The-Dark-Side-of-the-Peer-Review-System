# PeerLens AI · Experiment register

**Controlled software measurements · independent research study pending.** [Project index](PROJECT_STATUS.md) · [Research questions](docs/research/PROPOSAL.md) · [Data and labeling plan](docs/research/DATA.md) · [Algorithms](docs/architecture/AI.md)

### Phase 12 · 20 December 2026

**Integration and recovery.** The opt-in [rehearsal](backend/tests/rehearsal.py) used a generated study with repeated patient samples, a shared-institution hold and two independent reviewer accounts per round. A local Qwen suggestion passed the source-quote check. The first reviewer edited the wording before submission. Scores of 1 and 5 prompted examination. The scripted editor requested a major revision, compared the new version and released acceptance after two more reports. The author could not read a private decision. The accepted dashboard entry and two release events matched. The run took 89.17 seconds, excluding restoration.

The deterministic subsets of `20261220T073408225080Z` and `20261220T073418734258Z` matched the Phase 11 digest below. The separate [recovery drill](infrastructure/scripts/restore-check.ps1) restored a custom-format dump into a fresh database on the temporary server. Counts and sorted row digests matched for one manuscript, two versions, two documents, four reviews, two editor decisions, two releases and 110 audit records. One restore took 779 ms, excluding backup and server setup. The [commands and scope](docs/DEPLOYMENT.md) distinguish scripted integration from independent grading and off-site recovery.

### Phase 11 · 19 December 2026

The [reproduction guide](research/experiments/phase11/README.md) defines each input, metric and limitation. Run `20261219T063035443819Z` used the four original ranking probes and separate controlled examples for the other tasks. The review cache contains six local Qwen outputs from 18 December. The job cache contains three disposable database runs. Both are identified by hash in the manifest. The deterministic ranking, conflict, matching and domain data matched replay `20261219T062842993681Z` with digest `5034d508b4cf5b6bbf541ea9249c75217a154303040dc39a7484a7ed020e0cf6`. No submitted paper or independent grade was used.

| Task | Measured result | Interpretation |
|---|---|---|
| E1 · Four cases and ten profiles | Each of A–D filled eight seats with zero overloads. Population utilization SD was 0.316 for A and 0.387 for B, C and D. | No evidence of a D advantage over C on dispersion here. Missing independent grades and conflict labels preclude relevance, violation rates and confidence intervals. Some profile fields are constant or absent. |
| E2 · Eleven policy cases | Direct rules alerted on six of seven positives. Graph screening alerted on seven. Both blocked the two confirmed cases and left the indirect case unblocked. | The additional alert was a shared collaborator. Case construction exercises the rule explicitly. |
| E3 · 48 passage pairs | N-grams and TF-IDF each matched 8/12 positives. Semantic and hybrid each matched 11/12. All four methods flagged 0/36 unrelated pairs. All four attributed quotations were recognized by the hybrid check. | The library catalogue paraphrase was missed even by the semantic arm. No basis for classifying misconduct. |
| E4 · Two questions per arm | All six displayed citations matched source text. Direct prompting cited the intended passage 0/2 times, retrieval 2/2 and the team 2/2. Mean total tokens were 296.5, 281 and 478. Mean elapsed times were 22.47, 27.83 and 42.94 seconds. | Both targets followed the direct arm's four-passage cutoff. The team adds a verifier call. This position-sensitive smoke test cannot establish review quality. Human usefulness, relevance and substantive support remain unscored. |
| E5 · Eight English examples | Exact label-set accuracy was 5/8 for keyword rules and 8/8 for TF-IDF and prototypes. Macro F1 over nine supported classes was 0.667, 1.000 and 1.000. | Literal keywords missed software engineering and databases and only partly matched the mixed case. Taxonomy wording overlaps the examples. These are synthetic checks only. |

**E6 · Local timing.** Windows CPU, 12 logical processors, MiniLM ONNX with two intra-op threads and one inter-op thread. Peak runner memory was 281.8 MiB excluding children and services. The first embedding including load took 1,352 ms. The machine also ran regression tests, so these observations reflect shared resources. Request concurrency refers to the health endpoint only.

| Operation | Samples | Median ms | p95 ms |
|---|---:|---:|---:|
| One warm embedding | 30 | 11.4 | 13.9 |
| Four ranking methods together | 30 | 136.2 | 593.2 |
| Local health, 1 client | 30 | 16.6 | 39.3 |
| Local health, 5 clients | 30 | 39.1 | 53.9 |
| Local health, 10 clients | 30 | 82.1 | 189.3 |
| One page including sandbox startup | 3 | 1,669.2 | 1,677.6 |
| Semantic job including enqueue and fetch | 3 | 257.7 | 1,888.2 |

All 90 timed health requests succeeded. A valid extraction after invalid input took 1,750 ms. Repeating each index request returned the original job ID. For three samples p95 equals the maximum. The worker test dispatches immediately and includes one cold start. It cannot estimate production queue wait.

**Responsible AI and failures.** Six citation checks passed, including rejection of another version, a changed quotation, an unknown chunk, an incorrect page and an embedded instruction. The reviewer still needs to decide whether the feedback follows from the evidence. The first browser run exposed a stale processing state. After the single-snapshot fix, all four workflows passed. This suite does not measure population fairness, anonymity on real manuscripts, publication outcomes or recovery from a full infrastructure outage.

### Phase 10 controlled checks · 18 December 2026

These are software checks with fictional accounts and generated manuscripts. They do not measure anonymity in real submissions or the quality of editorial judgments.

| Check | Observed outcome |
|---|---|
| Double-blind invitation and access | The API blocked an early invitation, a changed preview and a second approval. The reviewer received the approved bytes and retrieved the edited passage. Access closed after submission. |
| Two valid reviews and acceptance | The author could not retrieve a private decision. Repeating release produced one notification. The package contained the selected comment with a reviewer number. The original PDF remained readable to the author after archiving. |
| Open review and a late conflict | Acceptance without consent failed. The editor saw an identified comment after consent. A conflict declared after the private decision blocked release. Cancellation left the author without a decision. |
| Expired invitation | The editor's decision screen counted zero outstanding invitations after expiry and one after a new offer. |
| Browser downloads and revision | The filtered JSON contained the reported number of rows. The downloaded author letter included the selected comment and the editor's message. The author replied and resubmitted. The editor compared the versions and approved a reviewer copy for round two. |

Reproduce with the [isolated test setup](README.md) and `uv run --locked pytest -q tests/test_editorial.py tests/test_analysis.py` in the backend. Before a pilot, independently check indirect identity cues, missing figures, text fidelity, review thresholds and the handling of conflicts discovered after release.

### Phase 9 controlled checks · 18 December 2026

Run [the synthetic analysis tests](backend/tests/test_analysis.py) against the disposable database with the [local setup](README.md). Use separate submissions for the single and team conditions because the assistant rejects overlapping suggestions within one assignment. The tests require no external inference or mail delivery.

| Check | Engineering observation |
|---|---|
| Single versus team | On the synthetic design fixture, the Phase 8 PDF trial used 296 tokens and 16,693 ms. The first three-role trial selected two passages. Its topic call used 296 tokens and 14,173 ms. The fresh verification process used 211 tokens and 8,811 ms. The total was 507 tokens and 22,984 ms, with no provider fee. Both runs used the same model family and local CPU. These single observations exclude queueing, hashing and retrieval. Budgets and load differ, so they cannot establish a quality or speed advantage. |
| Final rerun | With section preference enabled, the design prompt selected methodology and abstract passages. The topic and verifier calls used 296 and 211 tokens, taking 22,106 and 10,481 ms respectively. The difference from the first trial illustrates the need for repeated measurements. |
| Feedback safety | The live verifier marked the observation supported and left a pending suggestion. Controlled invalid, uncertain and contradictory verifier responses were withheld. A shared model can repeat its own errors. Reviewers still check both the claim and advice. |
| Reporting | A declared Python version and seed matched. A future accuracy measurement earned no credit. Hardware mentioned only in references was excluded. A fully inapplicable profile returned no percentage. |
| Review differences | Two independent reviewers gave methodology 1 and 5 with identical summaries. The four-point gap was flagged despite near-unit cosine. After a late conflict one review remained and the earlier panel judgment no longer applied. Identical and reversed rankings gave W of 1 and 0. Constant ratings yielded no W. |
| Revisions | A revised PDF retained the original. Private draft access was denied, and an author could not read an editor-only comparison. In the browser a suggested unaddressed concern was recorded as partially addressed by the editor. Changes beyond the semantic budget remain eligible for text alignment. |

**Future human judgments.** Two independent readers should choose the applicable study profile, label each reporting item with a page or an explicit uncertainty reason and assess each concern against both versions and the response letter. Separately, editors should mark whether they would seek another review before seeing the score gap. Preserve initial labels and adjudicate disagreements. Freeze study families, model budgets and holdouts before evaluating per-status agreement, supported feedback, abstention and escalation. These software checks provide no independent labels.

### Phase 8 controlled checks · 18 December 2026

Use the isolated [verification setup](README.md) with the CPU encoder. Install the optional Windows model before running `uv run --directory backend --locked pytest -q -s tests/test_reviews.py tests/test_review_guards.py`. These are synthetic engineering checks. The generation test skips on machines without the runtime or weights. No confidential PDF was used.

| Check | Observation |
|---|---|
| Source search | For “ruled table” the first fused result contained the expected methods text on page 1 and ranked first for keywords. The references filter returned zero results. |
| Page ranking | [Three synthetic queries](backend/tests/test_review_retrieval.py) for “solar irradiance”, “measurement error” and “cloud cover” targeted pages 1, 2 and 3. The expected page ranked first in all three searches. Hit@1 was 3/3 and MRR@4 was (1 + 1 + 1)/3 = 1. Replaying each query produced the same ordered passage IDs. These direct keyword matches only exercise the retrieval implementation. |
| Citation validation | Changed version, digest, page, boxes, offset and forged text failed. The checker refused an out-of-context letter, an unexpected field, an unsupported absence claim and an invalid severity. |
| Local CPU trial | Verified Qwen2.5 1.5B Instruct Q4_K_M with SHA-256 `6a1a2eb6d15622bf3c96857206351ba97e1af16c30d7a74ee38970e434e9407e`. The isolated design prompt used 319 total model tokens and 34,384 ms. A separate end-to-end synthetic PDF run used 296 tokens and 16,693 ms inside the model process. Timings include model load and generation, exclude queueing, retrieval and file hashing, and are individual observations. |
| Human support assessment | In the PDF run, the cited methods passage said four samples per patient. That fact matched. The improvement called for stratification and better balance, for which the passage supplied no evidence of imbalance. It failed to address possible overlap of patients between training and test data. The reviewer replaced the advice with a request for a patient-level split. One checked quotation cannot establish advice quality. |
| Human workflow | Original feedback survived accept, reject and edit. Only the approved edit entered the sealed review. With generation disabled, search, narrative, seven scores and submission worked. The editor could read the submitted review, and subsequent conflict reporting marked it invalid. |

This exercise supplies no independent labels or comparison with ungrounded generation. The planned support-rate study still requires a permitted set of manuscripts, a frozen rubric, independent judgments of both observation and improvement, abstention counts and paired measurements.

### Phase 7 controlled checks · 17 December 2026

Run `uv run --directory backend --locked pytest -q tests/test_screening.py` with the [disposable test services](README.md) and pinned encoder. These are engineering checks on synthetic records. They supply no independent conflict labels or plagiarism judgments.

| Check | Observed behavior |
|---|---|
| Direct rules and graph | For the second author, a verified 28 February 2021 coauthorship blocked on 29 February 2024. One day earlier produced a hold. A verified supervisor blocked. A future record produced no finding. |
| Additional graph evidence | Two distinct works with a verified common collaborator produced one advisory path. Reusing the same work ID removed the path. Recording the two indirect links left an accepted reviewer’s PDF accessible. |
| Last available slot | Two handling editors submitted requests for different papers at the same barrier. One received 201 and one 409. No extra reservation succeeded. A failed replacement preserved the original reviewer’s access. |
| Changed evidence | A new matching affiliation prevented acceptance. A late conflict immediately denied a new PDF request. Withdrawal also invalidated access. |
| Passage evidence | One authorized synthetic source on page 7 matched the generated methodology passage. Both original text spans were retained. The bibliography was excluded. Other actors could not retrieve the report. Revoking the source made the old download unavailable. |

The observations check deterministic behavior on specified cases. They cannot establish detection rates, a validated cutoff, graph superiority or real-world throughput. E2 and E3 still need independently assessed rights-cleared samples.

### Phase 6 ranking check · 17 December 2026

Ran [development protocol v1](research/experiments/ranking/README.md) on the pinned local CPU encoder. Input digest `1fded52904247b7167f8b93cb3f0d76d80d420a300e2168352bacb76cc2a5139`. The four queries share ten synthetic profiles, including one conflict, one hold and one full reviewer. Each method filled five slots on every query and assigned no ranks to those three profiles. The following are the first three IDs in the recorded rankings.

| Query | A · Keywords | B · TF-IDF | C · Semantic | D · Hybrid |
|---|---|---|---|---|
| Q1 · Retrieval | R1 R2 R7 | R1 R2 R3 | R1 R2 R4 | R1 R7 R2 |
| Q2 · Segmentation | R3 R6 R1 | R3 R6 R1 | R3 R6 R2 | R3 R6 R4 |
| Q3 · Graphs | R4 R7 R6 | R4 R2 R6 | R4 R2 R6 | R4 R7 R6 |
| Q4 · Sensors | R5 R1 R2 | R5 R1 R2 | R5 R4 R3 | R5 R6 R3 |
| Scorable eligible pairs | 28/28 | 24/28 | 24/28 | 28/28 |

R7 had tags only. B and C lacked the text needed for four scores. Removing profile similarity from D lost R6 on all four queries. Removing tag coverage lost R7 on all four. Removing P, A or T separately preserved each top five. Publication support was absent and the eligible pool had identical capacity and history, so these cases cannot test the value of those factors. Rankings include zero scores and deterministic tie breaks. Coverage alone says nothing about relevance.

Independent reviewer judgments remain at zero. Precision, recall, nDCG, reciprocal rank and any claim of superiority are withheld. The future test procedure is frozen separately from the pending research split. The private local comparison output is reproducible with `uv run --directory backend --locked python ../research/experiments/ranking/run.py`.

### Phase 5 CPU feasibility check · 17 December 2026

One engineering run on Windows with an Intel Core i5-1235U, about 16 GiB RAM, Python 3.12, ONNX Runtime 1.32.0 CPU, NumPy 2.5.5 and Tokenizers 0.23.3. Run `uv run --directory backend --locked python -m app.ai.embeddings.measure` in a fresh process. The input is the [four synthetic strings](research/datasets/manifests/phase5-smoke.json), one window each. Model fingerprint `418595ce6a26cd000e2a9812a8e5aa8144d4ca551ebc21c65ea1537bea39ce30`.

| Observation | Value | Measurement boundary |
|---|---|---|
| Output | 384 values per window | Mean pooling and L2 normalization |
| Cold run | 0.949 s | Includes file verification, local load, tokenization and the first batch |
| Warm run | 0.024 s | Second encoding of the same already tokenized batch |
| Peak process working set | 222.1 MiB | Windows peak for this Python process only |

The warm run bypassed tokenization and repeated inference without database caching. The timing excludes PDF processing, network downloads, the job queue, web services and database. One small run cannot establish throughput or whole-system capacity. Integration tests separately exercise a repeated request, scope restrictions, an inactive model revision, exact vector search and correction invalidation.

**Independent labeling status.** Twelve domain descriptions are configured. Zero independently labeled works are available, with no classes assessed. The engineering split is isolated. The [annotation register](research/datasets/manifests/README.md) and blank form are ready. A rights-cleared corpus and independent assessors are still required before a research split, threshold calibration or E5 accuracy claims.

**Phase 4 engineering record, 17 December 2026.** Generated ReportLab fixtures exercise section continuity, two-column reading order, ruled tables, captions, scans, encrypted and corrupt input, and the page cap. See [the tests](backend/tests/test_manuscripts.py). These checks supply no real-world extraction accuracy estimate. Before indexing a pilot corpus, obtain permission and independently label representative layouts, including mixed scans and equations. Track page order, missing content and heading errors separately.

**Phase 3 engineering record, 17 December 2026.** Synthetic identity workflows now use a separate PostgreSQL database and local inbox. Browser tests and access checks are recorded in [the project tracker](PROJECT_STATUS.md). They verify software behavior only. They supply no reviewer judgments, model accuracy, performance benchmark or manuscript corpus. E1–E7 remain pending.

This is a prospective protocol. Neither synthetic cases nor the worked arithmetic example supply evidence of generalization. Record deviations and their dates before inspecting test outcomes. Freeze the smallest credible study first.

| Study | Question | Primary unit | Current dependency |
|---|---|---|---|
| E1 | RQ1, RQ2 · Match quality and load | Manuscript and assignment batch | Judged pools, profile coverage and capacity scenario |
| E2 | RQ3 · Conflicts | Author–reviewer pair at cutoff | Independent dated evidence and separate controlled cases |
| E3 | Passage overlap | Document family and passage | Licensed aligned pairs |
| E4 | RQ4, RQ6 · Review grounding | Manuscript, then observation | Local model, authorized pages and assessors |
| E5 | Topic classification | Independent work family | Independent domain labels |
| E6 | Performance and reliability | Request, job or restart | Integrated system on target laptop |
| E7 | RQ5 · Additional review | Editor and case | Independent panel and editor participants |

## Shared protocol

1. Register a data manifest, exclusions, label coverage, primary comparison, thresholds and stopping rule. Keep all versions and duplicate works in one group. Use historical cutoffs. Fit vocabulary, model, normalization and weights on training data only. Aim for chronological 60/20/20 development splits for supervised tasks when feasible. For a small ranking pilot use disjoint development cases and the locked judged panels defined in the data plan. Never subdivide the final test to tune parameters.
2. Fix seed 42 for sampling and replay, store exact sampled IDs, shuffles and fold membership. Use stable sorting, recorded CPU thread count, inference mode, model revision and preprocessing fingerprints. Test author-disjoint sensitivity when overlap permits. Report panel, institution, domain, language and cold-start coverage.
3. Freeze git revision, lockfile checksums, OS, hardware, dependency and model versions, prompt schema, consent scope, policy, timing method, label snapshot and output hashes. Exclude confidential raw data and credentials. Save failures and abstentions, including denominator changes by method.
4. Compare methods on the same units. Report paired differences, effect sizes, counts and 95% paired bootstrap intervals with 2,000 resamples when independent units suffice. Resample whole paper families or shared reviewer panels, not individual comments or repeated requests as independent studies. With very few panels show panel-wise effects, ranges and leave-one-panel-out sensitivity. Treat intervals as exploratory or omit them. No power claim for a convenience sample.
5. RQ1 is primary. All other contrasts are exploratory. If testing a family of secondary hypotheses, predeclare the family and use Holm correction. Report negative findings and failure examples. If there is no valid denominator, store a null and reason.

## E1 · Reviewer ranking and allocation

### Controlled methods

| Variant | Signal |
|---|---|
| A | Unweighted Jaccard over canonical keyword sets. If tags are unavailable derive both sets with one fixed rule. |
| B | Word unigram and bigram TF-IDF cosine using a training-fitted vocabulary and fixed preprocessing. |
| C | Cosine from the frozen MiniLM sentence encoder. Use the same manuscript and profile text as B. |
| D | [Hybrid score](docs/architecture/AI.md) with content, availability and smoothed timeliness. Log effective weights and evidence. |

Two comparisons prevent a misleading result. First, compare representations on identical allowed title, abstract and profile fields. Then compare operational methods using the richer D profile and report which extra inputs it received. Add a pooled-publication comparator for B and C so information advantage is measurable. When declared interests are unavailable, predeclare a publication-only experiment and disable unavailable terms across all methods. Never generate a second apparent source of evidence from the same publication. A reduced variant cannot establish the full five-term hypothesis.

Apply exactly the same known conflict exclusions, unresolved holds, capacity and availability to every method. Log eligibility losses and empty lists. Use two evaluation views.

- **Static expertise.** Independently grade every candidate in each bounded test pool. Use equal availability, initial load and neutral timeliness if real histories are missing. Report results over the fully judged eligible set. This evaluates expertise ranking under controlled conditions.
- **Assignment replay.** Process shared candidates in chronological or fixed seeded order. Select two distinct eligible reviewers per paper with the same greedy selector for A–D. Recompute L after each slot. Do not release capacity within a simultaneous batch. Use equal capacity first, then seeded heterogeneous and shortage scenarios. For four papers and ten reviewers, try ten slots (one each), a heterogeneous ten-slot vector and a six-slot shortage. Record the exact vector and pool order. Repeat with 20 seeded order permutations for sensitivity, never count permutations as independent papers. Simulated capacity, historical speed and conflict facts remain identified as simulations.

### When the primary study is identifiable

A profile made only from a publication list can test publication matching. It cannot independently test declared expertise, availability or punctuality. Recruit willing reviewers for self-described interests and tags, or obtain an authorized dated directory, before claiming a comparison of full profiles. Record the provenance of each feature. When only publication metadata exists, label the variant `D-publications` and report that the primary five-term comparison is unavailable. With neutral A and T, attribute any observed change to content features alone.

Pair the replay with an additional control that fixes A and T at their neutral values in D while retaining identical eligibility checks. This isolates the contribution of the capacity penalty from simply enforcing a hard cap. For four papers requiring eight reviews and ten reviewers with capacity one each, every complete allocation has the same utilization dispersion. That scenario checks feasibility only. For the balance comparison use slack and heterogeneous capacities, for example `[3, 2, 2, 2, 2, 2, 1, 1, 1, 1]` per panel, and compare with a fixed equal capacity of two. Use an identical starting vector for every method and account for blocked edges. Report cases where assignment constraints alone determine workload.

### Metrics and decision rule

Let g be the adjudicated grade 0–3. Binary relevance means g ≥2. For a paper, R is the total relevant **eligible** reviewers in the fully judged pool. Compute per-paper metrics before averaging.

| Measure | Definition and eligibility |
|---|---|
| Precision@3 and @5 | Number relevant in first K divided by K. Primary table uses pools with at least K eligible and complete judgments. Report short lists separately with unfilled positions counted as misses. |
| Recall@5 and @10 | Relevant retrieved divided by R where R > 0 and the eligible pool is fully judged. Suppress when coverage is insufficient. Flag K at or beyond pool size as trivial. |
| nDCG@5 | Sum of `(2^g − 1)/log2(i + 1)` at ranks i = 1…5 divided by the ideal value for that same pool. Undefined for zero ideal gain. Record how many papers contribute. |
| MRR | Mean reciprocal first relevant rank. Score zero when none retrieved in a fully judged nonempty pool with known relevant reviewers. Report zero-positive pools separately. |
| Coverage and quality | Fraction of requested slots filled, papers meeting quorum, mean and minimum per-paper assigned grade, missing profiles and blocked counts. Include zero-fill cases in coverage. |
| Workload | Occupied slots divided by capacity per available positive-capacity reviewer, including zero-load reviewers. Report mean, population SD, maximum, unassigned count, raw load histogram and overload count. Separate structural exclusions. |
| Conflict violations | Assigned edges violating independently confirmed conflicts divided by assigned edges with known status. Also report hard-policy violations over all assignments, unknown-status share and attempted blocks. Empty denominator is undefined. |
| Latency | Warm and cold wall time for encoding, candidate filtering, scoring, ordering and explanation. Separate this from queue delay. |

**Proposed RQ1 rule.** D versus C must raise mean paired static nDCG@5, keep replay utilization SD within +0.05 absolute of C, fill at least as many slots and cause zero observed hard-policy violations. Report independently confirmed violations separately and investigate any before claiming safe allocation. Treat 0.05 as a proposed practical margin, justify or revise on development data before freezing. Report effects with uncertainty. If intervals cross zero for improvement or the margin for workload, describe the evidence as inconclusive. With too few independent panels, report descriptive results only. Simulated balance cannot support a claim about real-world turnaround.

**Ablation and sensitivity.** Drop each feature once, renormalize, keep hard exclusions, inspect missing data and compute pairwise Spearman correlations on shared observed values. Compare fixed neutral defaults, redistribution and no keyword field in q. Vary each starting weight by ±0.05 absolute, scaling others proportionally. Choose on validation only. Plot rank stability, relevance, coverage and SD. Break down errors by sparse histories, popular terms, domain and evidence loss. Compare optional min-cost flow and greedy at fixed constraints and demand.

**Secondary external benchmark.** Reproduce the original within-participant pairwise misranking protocol and report tie handling, comparable pairs and input coverage. Keep this separate from reviewer-per-manuscript metrics. No full recall from sparse observed assignments.

## E2 · Conflict screening

At the same as-of date compare direct identity, declaration, affiliation and explicit relationship rules against those rules plus sourced coauthorship, shared projects and bounded paths. Give both methods the same underlying facts and document which edges require traversal. Use an independently adjudicated policy action as the target. Separate a confirmed block from an alert requiring inspection. For each target list TP, FP, TN, FN, precision, recall, F1, false-positive rate FP/(FP+TN) and false-negative rate FN/(FN+TP). Exclude unknowns from binary metrics and publish their fraction. Inspect false merges, missing dates, namesakes, expired affiliations and indirect paths. Test inclusive cutoff dates, revocation and empty graphs using a labeled synthetic suite. Without independent negatives do not report specificity or real-world false-positive rates.

## E3 · Passage similarity

Compare five-gram Jaccard, TF-IDF, dense embeddings and fused ranking against independently marked passage pairs. Keep sources disjoint between calibration and test. Evaluate exact copy, paraphrase, attributed quotation and unrelated text separately. Report source Recall@K with coverage, passage precision/recall/F1 at a frozen overlap criterion (space-normalized character intersection over union ≥0.5), attribution error, false-alert rate and latency. Match predicted and labeled spans one-to-one. Report how often a correct overlap was wrongly flagged as unattributed. Never use a plagiarism label inferred from similarity.

## E4 · Quality of review assistance

Compare direct prompting, single-generator retrieval and bounded three-role retrieval. Fix base model, temperature, output schema, maximum total tokens, time, rubric and paper set. Specify a reproducible direct-context truncation rule. Record what fraction of each paper each arm saw. For the primary comparison use the same evidence checker in all arms and report raw versus displayed outcomes separately. Keep a second analysis of verification alone. Do not disadvantage direct prompting by denying it citation IDs.

- Measure gold passage Recall@K and first relevant rank where annotations exist. Count valid source-location and quotation matches per citation. Citation accuracy is separate from whether a human agrees with the interpretation.
- Have blinded readers segment claims consistently, assess whether the linked evidence supports each observation and grade usefulness and relevance on an anchored 1–5 scale (1 unusable, 3 actionable with edits, 5 directly useful). Adjudicate conflicts. Substantive support requires evidence for every material claim.
- Report supported, contradicted, unverifiable and uncited observations. Unsupported rate is contradicted plus unverifiable or uncited observations, counting each once, divided by all substantive observations. Report supported useful items (rating ≥4) per manuscript, abstention, no-output rate, duplicates, malformed outputs and reviewer edits. An empty response has undefined accuracy and zero useful yield.
- Record time, measured input and output tokens, retries and billed cost per paper. Unknown token counts stay unknown. Test embedded instructions, nonexistent chunks and incorrect page references on separate synthetic cases. If only a single generator runs, mark RQ6 pending.

## E5 · Domain classification

Compare keyword rules, TF-IDF linear classification and encoder prototypes on disjoint independent labels. Tune thresholds on validation. For single-label cases report accuracy, class-wise precision/recall, macro F1 and a confusion matrix. For multi-label cases report per-label 2×2 matrices, micro and macro F1, subset accuracy, abstention and support. Mark unsupported classes and analyze ambiguous interdisciplinary papers. Never train and evaluate on the same catalogue tags.

## E6 · System and failure testing

Record hardware, OS, CPU thread settings, cache state, request payload sizes and dataset count. Benchmark 1, 5 and 10 concurrent clients after five warmups, targeting at least 30 timed repetitions per cheap operation. Report actual sample sizes. Separate cold first-load costs from warm medians, p95, maxima, throughput, errors and peak resident memory. Time API responses, PDF parsing per page and file, embedding batches, ranking and full background jobs including queue wait. Test parser failure, denied storage, broker outage, worker restart, repeated acceptance, two writers targeting a final slot, provider timeout and backup restoration. Report recovery time, duplicated effects, lost tasks and access violations against the [SRS budgets](docs/requirements/SRS.md).

## E7 · Disagreement as decision support

Use the same de-identified review pairs with and without the criterion display. Counterbalance editor allocation so a participant does not see a case twice. Hold panel labels independent. Measure escalation sensitivity, specificity, balanced accuracy and time with case and editor counts. Record review-level ranges descriptively. For two raters on multiple common ordinal items use weighted Cohen's kappa where variation permits. For multiple raters with adequate overlap use ordinal Krippendorff's alpha, reporting units, missingness and uncertainty. No agreement coefficient for a single pair of scores, disconnected ratings or degenerate variation. No bias inference.

## Reproducibility deliverables for Phase 11

The [implemented CLI](research/experiments/phase11/README.md) validates the supplied panel assignments, freezes the input digest, runs the methods and generates tables and charts from measured rows. Each output directory contains the manifest, restricted predictions, split, metrics, error cases, coverage, denominators, eligibility, workload, confusion counts and HTML report. Unavailable measures remain blank. Research comparisons of workload versus independent relevance and usefulness versus cost require human labels.

Replay on a clean environment using locked dependencies and an authorized copy of the same snapshot. Compare ordered IDs and deterministic metrics within 1e−6, log hardware variation, and report generation variability separately. Validate metrics with hand-computed small fixtures, no-positive cases, ties and incomplete judgments before using study data. Register actual runs here only after checksums and logs exist.
