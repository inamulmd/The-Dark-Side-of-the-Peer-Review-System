# Phase 5 data and annotation register

`phase5-smoke.json` contains four original synthetic inputs used for an engineering timing check. The split is fixed as `engineering-only`. Its canonical SHA-256 is `1657438ca312e183a5449cad1948ef11e00f9960de2b317b9a482f5b85501a96`, computed using sorted JSON keys, UTF-8 and the Python JSON default separators. Do not include these strings, the automated test accounts or the generated PDFs in training, validation or test sets.

## Independent domain labels

The research snapshot is pending. There are zero approved research works and zero independent labels in the repository. No development submission is automatically included.

1. Record the source, permission, expiry and allowed operations using the [data plan](../../../docs/research/DATA.md). Keep authorized text and identity mappings in the ignored `research/datasets/private/` directory.
2. Assign pseudonymous work and family IDs. Group near duplicates, translations and versions before a chronological train, validation and held-out test split. Freeze all family assignments and record a checksum per input and a checksum for the split manifest before tuning. Retain a signed-off snapshot separately.
3. Give each independent assessor a separate copy of [the blank form](domain-annotations.csv) and the permitted text. Hide author tags, predictions, model scores, other assessors and split names. For each work, select all domains central to the question or method. Use the twelve labels from [the taxonomy](../../../backend/app/ai/classification/__init__.py), separated by a vertical bar. Enter `uncertain` for insufficient evidence or `other` for an unrepresented topic. Provide a short reason and page. A passing mention is insufficient.
4. Preserve independent rows. Review disagreements separately, record adjudication, then report coverage, agreement and label support. Use validation for thresholds. Open the held-out labels only for a frozen run. Follow [E5](../../../EXPERIMENTS.md) for metrics. Store completed forms outside Git.
