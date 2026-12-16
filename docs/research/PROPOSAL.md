# PeerLens AI · Research proposal

**Explainable Reviewer Recommendation Under Conflict and Workload Constraints for Human-Led Academic Peer Review**

Md Inamul Haque · B.Tech final-year major project · Haldia Institute of Technology

Planning draft · 16 December 2026 · [Project index](../../PROJECT_STATUS.md)

## Abstract

An editor who needs two reviewers for a manuscript must reconcile expertise with availability, prior collaborations and uneven demand for specialists. A high text similarity score alone gives little guidance when the leading candidate is ineligible or when the evidence for a match is sparse. This project proposes a decision-support platform that separates mandatory eligibility checks from a configurable ranking of remaining candidates. It combines semantic similarity, declared expertise, relevant publications, remaining capacity and historical timeliness. For each candidate the editor can examine individual contributions, supporting publications, dated relationship paths and missing information. A version-specific retrieval system assists reviewers by linking draft observations to passages that a human can inspect. The study will compare keyword, TF-IDF, transformer and hybrid rankings against independent judgments and examine assignment workloads in a separate constrained replay. It will also evaluate conflict screening, evidence support, classification, passage similarity and system performance as data permit. The intended contribution is a reproducible comparison of relevance and workload under explicit conflict policies on CPU-class hardware. Editorial decisions and the release of feedback remain human responsibilities.

## Problem, boundaries and proposed contribution

Consider two qualified reviewers. One has published on the exact topic with a submitting author. A second has less textual overlap, a related methods paper and space for another assignment. A third has no publication history in the index. The editor needs to know who is barred, who needs investigation, what each remaining score represents and which evidence is missing. A list of cosine similarities cannot answer all four questions.

The broader theme is dysfunction in peer review. The tractable problem for one semester is **choosing qualified, eligible reviewers and recording why they were chosen**. Follow the choice through an actual review, revision and release so the constraints can be tested in context. Measure concentration of work, delays and disagreement separately. These signals alone cannot establish unfair treatment, bias, misconduct or the quality of a paper.

The proposed study makes three artifacts available for inspection.

1. A deterministic ranker with separate eligibility decisions, missing-data rules, evidence links and reproducible input snapshots.
2. A paired evaluation of expertise ranking and a separate replay of assignments under competing capacity demands. Both use identical candidate pools across methods.
3. A private, versioned workflow in which a reviewer can reject an unsupported suggestion and an editor can justify a decision without adopting an AI recommendation.

One institution-scale installation, English computing papers and initially three or four well-represented domains are the working scope. The domain catalogue is broader. Multi-journal tenancy, public hosting of accepted articles, payments, DOI registration, indexing and autonomous editorial decisions are outside the twelve-week study. Acceptance records a decision. Public distribution would require a separate release and rights workflow.

## Preliminary literature review

This targeted review uses primary papers and an operating platform's technical documentation. It is preliminary. A final review should record search dates, queries, databases, inclusion criteria and excluded studies, then update coverage of recent hybrid recommenders. No claim of being the first to combine these features is warranted.

| Evidence | What carries over | Question left for this project |
|---|---|---|
| Charlin and Zemel [1] derive reviewer expertise from papers in the Toronto Paper Matching System. | Publication language provides evidence beyond self-selected keywords. | Does a separate publication term add information after profile similarity? |
| PeerReview4All [2] studies how assignment affects the least well-served paper. | A locally strong match can consume a scarce reviewer's last slot. | What happens to coverage, worst-paper relevance and reviewer load in a capacity-constrained replay? Paper-side fairness and reviewer workload require separate measures. |
| Sentence-BERT [3] enables independent text encodings. SPECTER [4] learns scientific representations using citations. | Cache profile vectors and evaluate a scientific encoder if resources permit. | Does a small CPU encoder beat a lexical baseline given exactly the same input fields? |
| Stelmakh et al. [5] study self-assessed expertise and find that the relative performance of lexical and learned methods depends on text access. | Hold input length and fields constant in primary comparisons. Include an input ablation. | The observed judgments are sparse across reviewers for a given paper. They cannot establish full-pool recall here. |
| OpenReview's documented conflict logic [6] uses profile and publication evidence. | Incomplete profiles and identity errors can change the answer. | How many independently known cases does graph traversal recover at a given alert burden? |
| PeerRead [7] supplies drafts, decisions and some reviews. | Existing reviews can inform an annotation rubric if permitted. | A published decision does not label who else was qualified, or whether a specific criticism was supported. |
| Retrieval-augmented generation [8] combines retrieval with generation. ALCE [9] separates citation evaluation from other quality measures. CLAIMCHECK [10] studies support for scientific critiques. | Evaluate retrieval, quotation accuracy and substantive support independently. | Can a small local model improve support over direct prompting without simply saying less? |

**Research gap.** The cited work offers components and useful tests. It does not settle the joint relevance, capacity, conflict and evidence trade-off for this candidate pool, hardware and policy. Public bibliographies rarely provide availability, historical deadlines, complete conflicts or exhaustive judgments together. The defensible contribution is the controlled evaluation, failure analysis and inspectable implementation. A weighted sum by itself is weak evidence of novelty.

## Objectives and falsifiable questions

| ID | Objective and question | Directional hypothesis and test |
|---|---|---|
| RQ1 · primary | Can hybrid ranking improve reviewer relevance while keeping workloads balanced? | Against semantic ranking, higher held-out nDCG@5 and no material increase in utilization dispersion, with comparable filled slots and no confirmed conflicts. Test the joint rule in [E1](../../EXPERIMENTS.md). |
| RQ2 | Determine when sentence embeddings outperform TF-IDF. | On common fields and eligible pools, semantic nDCG@5 exceeds TF-IDF. Inspect terminology-heavy and cold-start errors. |
| RQ3 | Measure incremental value of relationship paths. | Adding verified graph evidence improves conflict-screening recall over direct rules at an acceptable false-alert rate. Evaluate confirmed blocks and investigation flags separately. |
| RQ4 | Measure whether retrieved evidence improves critique support. | Compared with direct prompting, verified retrieval lowers the proportion of unsupported observations while retaining useful supported observations per paper. |
| RQ5 | Test whether structured disagreement helps editors identify cases needing more review. | Showing criterion spreads improves agreement with an independent panel on escalation relative to reading the same reviews alone. Without editors and a panel this remains an interface hypothesis. |
| RQ6 | Determine whether specialization adds value beyond retrieval alone. | A bounded three-role workflow yields more useful supported observations per paper than one generator under a matched budget. Include time, tokens, duplication and failures. |

Each null allows equality or failure in the proposed direction. RQ1 requires both relevance and workload evidence. The remaining questions are exploratory. The project can yield a useful negative result. An unavailable comparison must stay untested.

## References

[1] L. Charlin and R. S. Zemel, “[The Toronto Paper Matching System: An automated paper-reviewer assignment system](https://www.cs.toronto.edu/~zemel/documents/tpms.pdf),” 2013.

[2] I. Stelmakh, N. Shah, and A. Singh, “[PeerReview4All: Fair and Accurate Reviewer Assignment in Peer Review](https://www.jmlr.org/papers/v22/20-190.html),” *J. Mach. Learn. Res.*, vol. 22, no. 163, pp. 1–66, 2021.

[3] N. Reimers and I. Gurevych, “[Sentence-BERT: Sentence Embeddings using Siamese BERT-Networks](https://aclanthology.org/D19-1410/),” in *Proc. EMNLP-IJCNLP*, 2019.

[4] A. Cohan, S. Feldman, I. Beltagy, D. Downey, and D. Weld, “[SPECTER: Document-level Representation Learning using Citation-informed Transformers](https://aclanthology.org/2020.acl-main.207/),” in *Proc. ACL*, 2020.

[5] I. Stelmakh, J. Wieting, S. Xi, G. Neubig, and N. B. Shah, “[A Gold Standard Dataset for the Reviewer Assignment Problem](https://arxiv.org/abs/2303.16750),” arXiv:2303.16750, rev. 2025.

[6] OpenReview, “[How to setup paper matching by calculating affinity scores and conflicts](https://docs.openreview.net/how-to-guides/paper-matching-and-assignment/how-to-do-automatic-assignments/how-to-setup-paper-matching-by-calculating-affinity-scores-and-conflicts),” technical documentation, accessed Dec. 16, 2026.

[7] D. Kang et al., “[A Dataset of Peer Reviews (PeerRead): Collection, Insights and NLP Applications](https://aclanthology.org/N18-1149/),” in *Proc. NAACL-HLT*, 2018.

[8] P. Lewis et al., “[Retrieval-Augmented Generation for Knowledge-Intensive NLP Tasks](https://proceedings.neurips.cc/paper/2020/hash/6b493230205f780e1bc26945df7481e5-Abstract.html),” in *Proc. NeurIPS*, 2020.

[9] T. Gao, H. Yen, J. Yu, and D. Chen, “[Enabling Large Language Models to Generate Text with Citations](https://aclanthology.org/2023.emnlp-main.398/),” in *Proc. EMNLP*, 2023.

[10] J. Ou et al., “[CLAIMCHECK: How Grounded are LLM Critiques of Scientific Papers?](https://aclanthology.org/2025.findings-emnlp.1185/),” in *Findings of EMNLP*, 2025.
