"""Three bounded roles. Graph state contains routing signals only."""

from collections.abc import Callable
from typing import Literal, TypedDict

from langgraph.graph import END, START, StateGraph
from langsmith import tracing_context
from pydantic import BaseModel, ConfigDict

from app.ai.rag import RUBRIC, Data
from app.ai.rag.validation import validate
from app.integrations import providers


class State(TypedDict):
    error: str | None


class Judgment(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    verdict: Literal["supported", "contradicted", "uncertain"]


def priority(category: str) -> set[str]:
    if category in {"objectives", "contributions", "problem"}:
        return {"Abstract", "Introduction", "Conclusion"}
    if category in {"metrics", "results", "statistics", "baselines"}:
        return {
            "Results",
            "Results and discussion",
            "Experiments",
            "Evaluation",
            "Proposed evaluation",
        }
    if category in {"design", "data", "methodology", "reproducibility"}:
        return {
            "Methodology",
            "Experimental setup",
            "Proposed method",
            "Proposed framework",
            "Experiments",
        }
    if category == "limitations":
        return {"Discussion", "Limitations", "Conclusion"}
    return set()


def run(
    category: str, rows: list[Data], data: Data, trace: Data, recheck: Callable[[], None]
) -> tuple[Data, str | None]:
    # Private text is local to one invocation. No graph checkpoint, exports or model tools.
    result: Data = {}
    steps: list[Data] = []
    trace.update(steps=steps, tokens=0, model_ms=0)
    focus = RUBRIC[category]

    def analyze(state: State) -> State:
        # Rerank the hybrid pool by direct evidence and manuscript structure.
        preferred = priority(category)
        rows.sort(key=lambda r: (r["keyword"] <= 0, r["section"] not in preferred))
        steps.append(
            {
                "role": "Passage selection",
                "count": len(rows),
                "sections": list(dict.fromkeys(r["section"] for r in rows)),
            }
        )
        return {"error": None if rows else "insufficient_evidence"}

    def measure(role: str, reply: Data) -> None:
        steps.append({"role": role, "tokens": reply["tokens"], "ms": reply["ms"]})
        trace["tokens"] += reply["tokens"]
        trace["model_ms"] += reply["ms"]

    def review(state: State) -> State:
        recheck()
        result.update(providers.generate(category, focus, [r["quote"] for r in rows]))
        measure("Topic reviewer", result)
        trace["context"] = [r["chunk_id"] for r in rows[: result["used"]]]
        return {"error": None if result["used"] else "insufficient_evidence"}

    def verify(state: State) -> State:
        try:
            item = validate(result["text"], category, rows[: result["used"]], data, [])
            if not item:
                return {"error": "insufficient_evidence"}
            recheck()
            reply = providers.generate(
                "_verify", item.model_dump_json(exclude={"evidence"}), [item.evidence[0].quote]
            )
            measure("Evidence verifier", reply)
            verdict = Judgment.model_validate_json(reply["text"]).verdict
            steps[-1]["verdict"] = verdict
            if reply["used"] != 1 or verdict != "supported":
                return {"error": "withheld"}
        except ValueError:
            return {"error": "withheld"}
        result.update(tokens=trace["tokens"], ms=trace["model_ms"])
        return {"error": None}

    def proceed(state: State) -> bool:
        return state["error"] is None

    with tracing_context(enabled=False):
        graph = StateGraph(State)
        graph.add_node("analyze", analyze)
        graph.add_node("review", review)
        graph.add_node("verify", verify)
        graph.add_edge(START, "analyze")
        graph.add_conditional_edges("analyze", proceed, {True: "review", False: END})
        graph.add_conditional_edges("review", proceed, {True: "verify", False: END})
        graph.add_edge("verify", END)
        outcome = graph.compile().invoke({"error": None}, {"recursion_limit": 5})
    return result, outcome["error"]
