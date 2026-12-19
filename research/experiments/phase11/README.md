# Phase 11 | Evaluation and testing

The default run uses only the four synthetic Phase 6 ranking cases, a fixed training vocabulary and the controlled inputs in this directory. The ranking study uses a separate private snapshot. Neither path imports submitted manuscripts from the application database.

## Run a local check

Use PowerShell from the repository root after [installing the project and encoder](../../../README.md). Keep the repository's local environment file in place. Python 3.12, the locked backend environment and the pinned MiniLM artifacts are required. Run from a checkout with Git available.

```powershell
Set-Location backend
$env:PEERLENS_TEST = "1"
$p = "../research/experiments/phase11"
uv run --locked pytest -q "$p/test_phase11.py"
uv run --locked python "$p/run.py" check
```

Open the printed `report.html` path. Each invocation creates a fresh, ignored directory under `research/results/`. Keep that directory private. The dashboard works offline. Expand tables or scroll them horizontally for the detailed numbers. The basic check skips local text generation, timing and live jobs.

## Include all engineering measurements

Run these commands in the same backend shell. The API must be running separately on 127.0.0.1 port 8000 for `--api`. Stop any other test workers or Playwright runs using the test database first. Use the [project setup](../../../README.md) for the isolated parser image and optional local Qwen installation. The job test uses synthetic credentials, resets test rate limits and writes to the disposable database only.

```powershell
docker compose --profile test up -d --wait test-db test-inbox
uv run --locked alembic upgrade head
uv run --locked pytest -q "$p/jobs.py"
uv run --locked python "$p/run.py" review
uv run --locked python "$p/run.py" check --reviews --bench --api --jobs
docker compose --profile test stop test-db test-inbox
```

The job and review commands replace their respective local measurement caches. Each report captures their hashes and rows. Rerun the measurements after a model, code, dataset or environment change. The script checks each measurement script's digest and the review model fingerprint. Omit `--reviews` to skip the generator entirely. When the provider cannot run, the comparison records unavailable attempts. A health request failure appears in the timing table and error list. The test target is fixed to the local health route.

## Read and verify outputs

- `manifest.json` holds UTC run ID, scope, code and input hashes, Git base revision, lockfile, settings and model contracts. Uncommitted code is identified by its individual source hashes.
- `predictions.json` includes rankings, eligibility reasons, simulated assignments, generated text, safeguards, confusion counts, paired comparison and raw timing samples when requested. `inputs.json` records the source identifiers. `split.json` lists evaluated cases by panel.
- `metrics.csv` and `denominators.csv` contain aggregate values and contributing ranking cases. A blank means undefined or unsupported. `coverage.csv`, `eligibility.csv` and `workload.csv` show ordered IDs, exclusions and added assignments. `confusion.csv` has one binary matrix per domain and method. `errors.csv` lists discrepancies for inspection.
- Run `uv run --locked python "$p/run.py" verify $first $second` with one or more output directory paths. Each file is checked against the local manifest. The deterministic digest covers ranking, conflict, similarity and classification results. Review generation and timings are excluded from cross-run equality. The manifest is a reproducibility record and has no external signature.

## Interpret the measurements

1. **Ranking.** A uses keywords, B training-fitted TF-IDF, C MiniLM and D the deployed weighted ranker. All share the same eligibility gate. A static comparison is followed by two distinct selections per case in input order with capacity recomputed after each slot. No releases occur within a batch. Utilization includes starting and reserved load for all available positive-capacity profiles. The sensitivity run drops each feature and shifts each original weight by 0.05 in each direction, scaling other weights proportionally. The content-only control removes workload and punctuality score contributions while retaining the capacity gate and normal tie breaking. Rank stability compares ordered top fives. The built-in profile set has little history and no verified publications, so some perturbations cannot affect order.
2. **Conflicts.** Both methods inspect identical dated facts. Direct rules omit indirect findings. The graph variant includes the bounded shared-collaborator path. The synthetic labels distinguish a confirmed block from any review alert. A block also counts as an alert.
3. **Similarity.** Four source passages each have an exact, paraphrased and attributed variant. Compare each against all four sources. Five-word overlap, TF-IDF at 0.45 and cosine at 0.65 are compared with the production combination. An attributed quote is a positive text match. The benchmark checks attribution separately. It measures pair detection, not misconduct or exact span quality.
4. **Review.** Two questions use a single constructed document with the target passages near the end. Direct prompting sees the first four allowed passages. Retrieval uses reciprocal-rank fusion over local word overlap and dense cosine. This offline approximation differs from PostgreSQL text ranking. The team adds passage selection and a separate verification call using the same local generator. Every arm uses the application citation validator. The position of the targets favors retrieval. The team can spend more tokens. Total tokens include the verifier when used. API charges exclude hardware and electricity. A matching quote alone cannot verify an interpretation.
5. **Domains.** Eight English examples include one mixed case. Exact domain-name rules, TF-IDF against fixed taxonomy descriptions and MiniLM prototypes share the same taxonomy. Both similarity baselines keep up to three labels above or equal to 0.32. Macro F1 includes supported labels only. Vocabulary overlaps the descriptions. These checks cannot establish generalization.
6. **Performance.** The first encoder call includes model load. Warm embedding of one abstract, joint ranking of ten profiles and health checks each use five warmups and 30 timed repetitions. HTTP requests open fresh connections at concurrency 1, 5 and 10. Three one-page runs include Docker startup. A malformed input is followed by one valid extraction. Three index jobs measure enqueue through result fetch using immediate manual worker dispatch, including the first encoder load. The runner's peak resident memory excludes the services and model subprocesses. Percentiles use nearest rank.

## Independent ranking protocol

Keep a rights-cleared UTF-8 JSON snapshot under `research/datasets/private/`. The [study protocol](../../../EXPERIMENTS.md) and [data plan](../../../docs/research/DATA.md) describe permissions, labels and independence. Human reviewers must confirm provenance, near duplicates, publication dates, permissions and panel independence. A script cannot establish those facts from ID strings.

- Set `purpose` to `independent`, `authorized` to true and `provenance` to an approval and label record identifier. Include arrays `fit` and `panels`.
- Each training profile needs a pseudonymous string `id`, `family`, ISO date `as_of`, `interests` text and `tags` string array.
- Each panel needs a distinct `id`, `split` of `validation` or `test`, ISO `cutoff`, `pool` and ordered `cases`. Training precedes validation, which precedes testing. Keep reviewer IDs disjoint across panels and all versions of a family together. One panel is the independent sampling unit.
- Candidate fields are `id`, `interests`, `tags` and optional `available`, `capacity`, `assigned`, `reserved`, `completed`, `on_time`, `overdue` and `works`. Defaults are available, capacity two, zero counts and no works. Each prior work uses `id`, `title`, `abstract`, `verified` and ISO `published`. Only verified earlier works contribute.
- Each case has `id`, `family`, `title`, `abstract`, `keywords`, optional `methodology`, and optional `blocks` and `holds` mappings from candidate ID to a list of reason codes. Keep the known policy inputs separate from the independent `confirmed` array of conflict IDs. Set `conflicts_complete` true only for fully assessed conflict labels. Supply `grades` as a mapping from candidate ID to adjudicated 0–3 relevance. Missing labels must stay absent.

```powershell
$data = "../research/datasets/private/panels.json"
$hash = uv run --locked python "$p/run.py" freeze --snapshot $data
uv run --locked python "$p/run.py" study --snapshot $data --sha256 $hash --split validation
```

Retain the approved digest outside the checkout. Use the same saved digest and `--split test` only after freezing all design choices. A changed file fails verification. The freeze command validates and fingerprints the provided split. It does not randomly divide or rewrite the source.

Incomplete pools contribute to coverage only. Precision requires at least K eligible candidates. Recall requires full judgments, a positive candidate and more than K eligible candidates. Grades of 2 and 3 are relevant. MRR requires a positive candidate. Graded nDCG requires positive ideal gain. D minus C compares paired nDCG@5, averaging within each panel first. At least ten independent contributing panels enable a seed-42 percentile interval from 2,000 panel resamples. Smaller samples remain descriptive.

Optional independent human review scores use `check --reviews --ratings <private-json-path>`. Set `review_sha256` to the SHA-256 of the exact local review cache and `independent` to true. Supply `ratings` keyed by `topic/arm` for every displayed observation after blinded adjudication. Each entry has `support` (supported, contradicted, unverifiable or uncited), integer `usefulness` and `relevance` from 1 to 5. Unrated observations have no reported support or human quality estimate.
