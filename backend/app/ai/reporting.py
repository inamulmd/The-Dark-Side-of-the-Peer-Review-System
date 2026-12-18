"""Explainable, editor-correctable English reporting cues. No execution claims."""

import re
from typing import Literal

from app.ai.rag import Data

Profile = Literal["machine_learning", "empirical", "conceptual"]
# Criterion, topic cue, more specific reporting cue. A topic alone earns partial credit.
CHECKS = {
    "dataset_name": (
        r"dataset|corpus|benchmark|MNIST|ImageNet|CIFAR",
        r"(?:dataset|corpus) (?:named |called )?[A-Z][\w-]+|\b(?:MNIST|ImageNet|CIFAR|SQuAD|COCO)\b|[A-Z][\w-]+ (?:dataset|corpus)",
    ),
    "dataset_source": (
        r"data(?:set)? (?:source|from|collected|obtained|downloaded)|repository|corpus",
        r"from \S+ \S+|https?://|doi:",
    ),
    "data_availability": (
        r"(?:data|dataset|corpus).{0,50}(?:access|available|public|released|shared|availability|request)",
        r"https?://|doi:|upon request|publicly available|restricted access",
    ),
    "code_availability": (
        r"source code|implementation|github|gitlab|\bcode\b",
        r"https?://(?:www\.)?(?:github|gitlab)\.\w+/\S+|doi:|code.{0,30}upon request",
    ),
    "model_architecture": (
        r"architecture|transformer|network|layers?|classifier",
        r"\d+ (?:hidden )?(?:layers?|heads?|units?)|resnet[- ]?\d+|bert-base|[a-z]+net-\d+",
    ),
    "hyperparameters": (
        r"hyperparameters?|learning rate|batch size|dropout",
        r"(?:learning rate|batch size|dropout).{0,14}\d",
    ),
    "training_procedure": (
        r"train(?:ed|ing)|optim[iz]er|epochs?",
        r"\d+ epochs?|adamw?|stochastic gradient|sgd\b",
    ),
    "hardware": (
        r"\b(?:gpu|cpu|tpu)s?\b|nvidia|hardware|memory",
        r"\d+ ?(?:GB|TB)|(?:RTX|A|H|V)\s?\d{2,4}|xeon|ryzen",
    ),
    "dependencies": (
        r"python|pytorch|tensorflow|scikit-learn|dependencies|software|numpy",
        r"(?:python|pytorch|tensorflow|scikit-learn|numpy) v?\d+\.\d+|requirements\.txt",
    ),
    "random_seeds": (r"\bseeds?\b", r"\bseeds?\b.{0,20}\d+"),
    "evaluation_metrics": (
        r"metrics?|accuracy|precision|recall|F1|latency|AUROC|RMSE",
        r"\b(?:accuracy|precision|recall|F1|latency|AUROC|RMSE)\b",
    ),
    "baselines": (
        r"baseline|compared (?:with|to)|control group",
        r"(?:baseline|compared (?:with|to)).{0,55}(?:regression|svm|forest|bert|knn|transformer)|control group.{0,20}\d",
    ),
    "train_test_split": (
        r"split|held.out|cross.validation|training and test",
        r"\d+\s*(?:%|:\d+|[- ]fold)",
    ),
    "experimental_configuration": (
        r"experiment|configuration|trials?|runs?|samples?",
        r"\d+ (?:independent )?(?:trials?|runs?|samples?|participants?)|configuration.{0,24}\d",
    ),
    "statistical_reporting": (
        r"confidence interval|standard deviation|significance|p[- ]value|\bp\s*[<=>]|±",
        r"\d+\s*% confidence|±\s*\d|p\s*[<=>]\s*[\d.]|standard deviation.{0,16}\d",
    ),
    "limitations": (
        r"limitation|limited by|threats to validity|generaliz",
        r"limited by .{5,}|limitation.{12,}|generaliz.{16,}",
    ),
}
MODEL_ONLY = {"training_procedure", "model_architecture", "hyperparameters", "train_test_split"}
CREDIT = {"Present": 1.0, "Partially Present": 0.5, "Missing": 0.0, "Insufficient Evidence": 0.0}
STATUSES = (*CREDIT, "Not Applicable")
NEGATIVE = re.compile(r"\b(?:no|never|not|unavailable|cannot|without|omitted|missing)\b", re.I)
PLANNED = re.compile(r"\b(?:future|could|plan(?:ned)?|propose to|intend|will|would)\b", re.I)


def assessment(sections: list[Data], profile: Profile, decisions: dict[str, Data]) -> Data:
    sentences = [
        (s, part.strip())
        for s in sections
        if s["name"] not in ("References", "Front matter", "Keywords")
        for part in re.split(r"(?<=[.!?])\s+|\n\n", s["text"])
        if part.strip()
    ]
    items = []
    scores = []
    for key, (topic, specific) in CHECKS.items():
        na = (profile == "conceptual" and key != "limitations") or (
            profile == "empirical" and key in MODEL_ONLY
        )
        status = "Not Applicable" if na else "Insufficient Evidence"
        evidence = None
        reason = "Outside this study profile." if na else "No clear cue in the extracted body."
        if not na:
            for s, line in sentences:
                line = " ".join(line.split())
                hit = re.search(topic, line, re.I)
                if not hit and not (key == "limitations" and "limitation" in s["name"].lower()):
                    continue
                offset = max(0, hit.start() - 160) if hit else 0
                sample = line[offset : offset + 420]
                if NEGATIVE.search(sample):
                    candidate = (
                        "Missing"
                        if re.search(
                            r"(?:not (?:provided|reported|available|shared|released)|unavailable|omitted|missing)",
                            sample,
                            re.I,
                        )
                        else "Insufficient Evidence"
                    )
                elif PLANNED.search(sample):
                    candidate = "Insufficient Evidence"
                elif re.search(specific, sample, 0 if key == "dataset_name" else re.I):
                    candidate = "Present"
                else:
                    candidate = "Partially Present"
                if evidence and CREDIT[candidate] <= CREDIT[status]:
                    continue
                status = candidate
                reason = {
                    "Present": "Specific detail matched.",
                    "Partially Present": "Topic mentioned with limited detail.",
                    "Missing": "Possible explicit omission. Check the wording.",
                    "Insufficient Evidence": "Planned or ambiguous statement.",
                }[status]
                evidence = {"page": s["page"], "section": s["name"], "quote": sample}
                if candidate == "Present":
                    break
        choice = decisions.get(key)
        final = choice["status"] if choice else status
        if final in CREDIT:
            scores.append(CREDIT[final])
        items.append(
            dict(
                key=key,
                status=final,
                suggested=status,
                evidence=evidence,
                reason=reason,
                decision=choice,
            )
        )
    return dict(
        profile=profile,
        items=items,
        applicable=len(scores),
        earned=sum(scores),
        percent=round(100 * sum(scores) / len(scores), 1) if scores else None,
    )
