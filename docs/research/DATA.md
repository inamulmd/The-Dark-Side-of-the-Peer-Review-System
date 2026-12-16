# Data acquisition and annotation plan

[Proposal](PROPOSAL.md) · [Experiments](../../EXPERIMENTS.md) · [Project index](../../PROJECT_STATUS.md)

**Status as of 16 December 2026.** Documentation and terms reviewed for planning. No API credentials tested, live datasets downloaded, rights granted, participants recruited or institutional approvals inferred. Recheck the current terms, rate limits, attribution, item rights, consent and institutional requirements before each integration. Test a single permitted public record first and keep a dated rights log. Never send private submissions to a metadata API.

## 1. Source register

| Source and official guidance | Access and permitted-use question | Proposed use and exclusion |
|---|---|---|
| [OpenAlex pricing and rights](https://help.openalex.org/access/pricing/) and [developer documentation](https://developers.openalex.org/) | CC0 catalogue. Plan for an account and API key. The stated free account allowance is USD 1 of usage per day. Check the live budget and throttles before import. | First choice for work, author, affiliation, topic and year identifiers. Cache allowed fields and stop at the free cap. A linked PDF needs its own permission. |
| [Crossref access](https://www.crossref.org/documentation/retrieve-metadata/rest-api/access-and-authentication) and [metadata rights](https://www.crossref.org/documentation/retrieve-metadata/rest-api/rest-api-metadata-license-information/) | Public REST access. Include contact via polite access and obey response headers. Abstracts can carry separate copyright. | Resolve DOIs, dates and preprint relationships. Do not copy abstracts on the strength of an open DOI record. |
| [arXiv API terms](https://info.arxiv.org/help/api/tou.html) and [license choices](https://info.arxiv.org/help/license/index.html) | Descriptive metadata is CC0. Check API usage limits, serialize requests, back off and cache. Full-text licenses vary even between versions. | Select English computing papers with clear reuse permission such as CC BY and retain version, license and attribution. Exclude material with unresolved rights from the full-text corpus. |
| [Semantic Scholar API](https://www.semanticscholar.org/product/api) and [license agreement](https://api.semanticscholar.org/license/) | Shared unauthenticated access is throttled. Apply for an individual key if needed. The cited agreement limits standard use to specified internal non-commercial research or education and has public attribution conditions. | Conditional offline enrichment only after confirming applicable terms. Do not ship records or mirror profiles in a public demo by default. |
| [OpenReview API versions](https://docs.openreview.net/getting-started/using-the-api) and [terms](https://openreview.net/legal/terms) | Verify venue and API version, typically v2 for new venues. Observe readers and nonreaders, article licenses, metadata terms and CC BY terms for comments where applicable. | Public, permitted text for rubric design. Exclude private assignments, confidential discussions and attempts to identify anonymous reviewers. Verify permission for each intended reuse. |
| [Gold-standard reviewer matching data](https://github.com/niharshah/goldstandard-reviewer-paper-match) and [data license](https://github.com/niharshah/goldstandard-reviewer-paper-match/blob/main/LICENSE-DATA.md) | CC BY 4.0 covers original expertise annotations in `evaluations.csv` with exclusions. Third-party metadata, identifiers, profiles and article text require separate consideration. | Secondary matching benchmark using its original orientation. Preserve attribution, version and modifications. Do not redistribute the entire repository as a licensed dataset. |
| [PeerRead](https://github.com/allenai/PeerRead) and [CLAIMCHECK paper](https://aclanthology.org/2025.findings-emnlp.1185/) | PeerRead has venue-specific acquisition instructions. Inspect each subset separately. The CLAIMCHECK article is evidence for a protocol, not permission to reuse the underlying dataset. | Potential review examples or rubric inspiration. If permissions are unclear, use independently annotated permitted papers. Published acceptance outcomes are never expertise labels. |

## 2. Sampling and provenance

**Collection targets, not counts obtained.** Aim for 50–100 manuscripts, 50–100 research profiles and 500–1,000 earlier publication records across three or four computing domains. Begin with a small rights-cleared pilot. Select strata by domain and publication window before observing model scores. Log coverage, missing abstracts, disambiguation failures and excluded cases per stratum. Do not present a public bibliographic proxy as a consenting or available reviewer. Use pseudonymous research IDs. Never send invitations to a mined contact.

| Partition | Contents | Isolation rule |
|---|---|---|
| Real | Permitted bibliographic records, public text, verified historical facts | Read-only raw snapshot, license ledger, hashed version and normalized copy |
| Manual | Independent relevance, domain, passage, evidence and conflict judgments | Restricted annotation files linked by research IDs, no model scores |
| Synthetic | Controlled edge cases, workload and timeliness scenarios, malformed PDF tests | Separate seed and manifest. Report as simulations or software tests only. |
| Demo | Fictitious accounts, authored sample papers and deliberately divergent reviews | Separate database and storage prefix. Reject these IDs in evaluation. |

A manifest includes snapshot ID, source URL and version, retrieval time, query and filters, lawful use or permission record, license, attribution, allowed operations, expiry, checksum, software revision, schema, counts, exclusions and contact for correction. Keep raw data, private mappings and licenses requiring restricted access outside Git. Publish only permitted manifests and aggregates. Never include live submissions without separate documented permission.

**Collection sequence**

1. Choose an as-of date per target and record which evidence was publicly known then. Select eligible versions with clear rights. Save source metadata and PDF checksums separately.
2. Link normalized DOI, arXiv family, source work ID and title variants. Resolve affiliations by stable identifiers and dated names. Use ORCID or verified links where available. Send ambiguous merges to manual review and keep uncertain edges out of hard blocks.
3. For each profile reconstruct prior distinct publications. Remove the target, alternate versions, duplicates, papers dated on or after the cutoff and undated records in time-based tests. Do not use present-day topic profiles, future collaborations, verdicts or reviews to predict earlier assignments.
4. Freeze a common candidate universe and independent eligibility evidence. Exclude self-review. Record why each person is included and what is missing. Where actual capacity or timeliness is unavailable, use equal neutral conditions for real relevance tests. Store simulated conditions as a separate replay manifest.
5. Split by work family and time before fitting vocabulary, thresholds or weights. Run duplicate, identity, range, rights, cutoff, empty-text and overlap checks. Quarantine failures. Freeze hashes before opening held-out judgments.

## 3. Independent relevance study

The [published matching study](https://arxiv.org/abs/2303.16750) describes 477 expertise scores from 58 researchers for papers each had previously read. Its repository stores up to ten paper-rating pairs per participant on a 1–5 scale. Reproduce the authors' within-reviewer pairwise comparison where input rights permit. Do not transpose sparse ratings into an exhaustive reviewer ordering for each paper. Missing ratings are unknown.

For the primary study, try **20 held-out papers × 10 candidates × 2 assessors = 400 independent ratings** in bounded pools, plus disjoint development cases. Five cross-domain panels of four papers with a fixed ten-person pool per panel can cover 50 candidate identities and create repeated demand for the replay. Choose pools using predeclared broad area and stratified sampling independent of ranker outputs. Include plausible adjacent specialties and document panel construction. Ensure a candidate set remains large enough after conflict exclusions. A pool of ten makes Recall@10 trivial when all are eligible. Use larger fully judged pools for that metric or mark it uninformative. Do not claim results over the entire directory.

- Ask two qualified readers independently to assess subject and method fit from the same anonymized title, abstract and prior-work evidence. Hide name, institution, rank, score, workload, assignment and model identity. Obtain any required consent and supervisor or ethics review before collecting ratings.
- Grade 0 for unrelated expertise, 1 for adjacent only, 2 for ability to evaluate the central method or subject and 3 for strong direct expertise in both. Use a separate insufficient-information response. Record evidence and assessor ID. Never convert abstention to zero.
- Pilot the rubric on disjoint cases. Preserve original grades, report weighted agreement with sufficient variation and record adjudication by a third qualified reader for differing grades or unresolved cases. If adjudication is unavailable, predefine a consensus process and record who participated.
- At about two minutes per judgment, the target alone needs about 13.3 assessor-hours before training and adjudication. Confirm availability in week 1. If only one reader is available, report single-reader pilot results and remove inter-rater claims. If independent judgments cannot be obtained, use the secondary benchmark where permitted and leave RQ1 unresolved.

## 4. Additional labels

| Task | Annotation and leakage protection |
|---|---|
| Conflict | Independently document author–reviewer identities and dated supporting sources. Panel labels action required, no action on checked evidence or unknown. Keep controlled graph cases separate. An absent edge is never a certain negative. |
| Similarity | Permitted paired spans with boundaries and attribution context. Stratify exact overlap, paraphrase, attributed quote and unrelated. Keep manually constructed transformations separate from observed cases. |
| Review grounding | Annotate answer-bearing chunks before retrieval. Blind assessors to method. Judge each atomic critique against the entire permitted document. Preserve contradiction, insufficient support, usefulness and relevance separately. |
| Classification | Independently label one or more domains from a frozen taxonomy. Keep source tags as sampling aids, never both inputs and independent labels. |
| Escalation | Independent panel records whether another review is warranted with reasons. Do not derive reference labels from the spread threshold under test. |

If release rights or labels fail, report sample attrition and unavailable comparisons. Never replace missing evidence with generated judgments.
