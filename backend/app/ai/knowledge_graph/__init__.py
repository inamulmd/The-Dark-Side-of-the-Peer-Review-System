"""Project cited coauthorship records onto bounded person–work paths."""

from datetime import date
from typing import Any

import networkx as nx  # type: ignore[import-untyped]

Row = dict[str, Any]


def paths(links: list[Row], authors: list[Row], as_of: date) -> list[Row]:
    graph = nx.MultiGraph()
    for link in links:
        if link["kind"] not in {"reviewer_work", "author_work"} or not link["verified"]:
            continue
        day = link["occurred"]
        if not day or day > as_of.isoformat():
            continue
        endpoint = "reviewer" if link["kind"] == "reviewer_work" else link["author_index"]
        # The editor supplies a stable collaborator identifier, never inferred from a name.
        graph.add_edge(endpoint, ("collaborator", link["via"]), work=link)
    output: list[Row] = []
    if not graph.has_node("reviewer"):
        return output
    for partner in graph.neighbors("reviewer"):
        for index, author in enumerate(authors):
            if not graph.has_edge(index, partner):
                continue
            for a in graph["reviewer"][partner].values():
                for b in graph[index][partner].values():
                    first, second = a["work"], b["work"]
                    if first["label"].casefold() == second["label"].casefold():
                        continue
                    output.append(
                        {
                            "rule": "shared_collaborator",
                            "category": "indirect",
                            "path": [first["label"], first["via"], second["label"], author["name"]],
                            "sources": [first, second],
                        }
                    )
    return output
