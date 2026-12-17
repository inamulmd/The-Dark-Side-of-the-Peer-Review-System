# Reviewer ranking · development protocol v1

**Frozen on 17 December 2026.** The engineering question is whether four methods can score the same permitted pool, preserve eligibility under ablation and expose missing evidence. This exercise uses original synthetic text. No test accounts, manuscript PDFs, human grades or real publication claims enter the runner.

## Reproduce on Windows

Use the locked backend environment and local encoder described in [setup](../../../README.md). Run from the repository root.

```powershell
uv run --directory backend --locked python ../research/experiments/ranking/run.py
```

The script checks the canonical SHA-256 of [development.json](development.json) before scoring. The five `fit` entries fix IDF for both profile text and tags. Four development queries share ten profiles. R8 has a declared conflict, R9 a shared institution and R10 both slots occupied. All seven eligible profiles have equal capacity, zero load and neutral timeliness. R6 supplies text only and R7 supplies tags only. No eligible profile has publication evidence. The input cutoff is 1 January 2025.

Under the ignored `research/results/ranking-development/` folder the run replaces `manifest.json`, `predictions.json`, `coverage.csv` and `ablations.csv`. The manifest includes the model contract, scoring policy, source and prediction digests and elapsed times. Timings include the first local model load and exclude ablation reruns. They are diagnostics only. The runner requires seven eligible profiles and refuses any rank for a blocked or held profile. Check full score arithmetic and the publication cutoff independently with `uv run --directory backend --locked pytest tests/test_matching.py` after starting the [isolated test stack](../../../README.md).

## Frozen comparison and future judgments

- Score A, B, C and D on identical eligible IDs using the [M3 definitions](../../../docs/architecture/AI.md). Order by descending score rounded to eight decimal places, higher available fraction, then ascending ID. Record missing scores separately. Never relax a constraint to fill five slots.
- Start D at 40% profile, 25% tag coverage, 15% publication support, 10% capacity and 10% timeliness. Remove one term at a time and scale all remaining original weights proportionally. Preserve missing-content redistribution. Report losses of coverage with each variant.
- Keep these fixtures outside the research split. Before obtaining test grades, register a separate rights-cleared, disjoint pool and freeze its family IDs, cutoffs, versions, exclusions and split hashes. Use independent blinded grades 0–3 across every eligible candidate and adjudicate before analysis. Never use the rankings as labels. An incomplete pool cannot establish recall.
- Follow [E1](../../../EXPERIMENTS.md) for the primary paired D versus C nDCG@5 comparison, secondary Precision@3/5, Recall@5/10 and reciprocal rank, and separate workload replay with fixed order and seed 42. Treat grades at least 2 as relevant. Report contributing pools, unfilled slots, zero-positive cases and shared scorable subsets. Withhold a conclusion without independent judgments and enough panels. Record changes to the protocol as a new version before accessing test results.

The [experiment register](../../../EXPERIMENTS.md) records the observed development output. Unexpected ordering should prompt a check of the input checksum, encoder fingerprint, vocabulary fitting split and tie rule. Missing publication support is expected in this fixture.
