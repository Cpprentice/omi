"""Blank-node-safe graph comparison for crosswalk tests (see fork issue #4)."""

from collections import Counter

from rdflib import BNode, Graph
from rdflib.compare import graph_diff


def _nt(graph: Graph) -> list[str]:
    return sorted(line for line in graph.serialize(format="nt").splitlines() if line.strip())


def _squashed(graph: Graph) -> Counter:
    # every bnode -> "_:b": label-free view, immune to canonical-label cascades (rdflib#1797)
    return Counter(" ".join("_:b" if isinstance(t, BNode) else t.n3() for t in triple) for triple in graph)


def assert_isomorphic(result: Graph, expected: Graph) -> None:
    """Assert graph equality up to blank-node labels. Pass plain Graphs, not a Dataset."""
    _, missing, extra = graph_diff(expected, result)  # canonical (RGDA1) bnode labels on both sides
    if not (len(missing) or len(extra)):
        return
    sq_missing, sq_extra = _squashed(expected) - _squashed(result), _squashed(result) - _squashed(expected)
    raise AssertionError(
        "\n".join(
            [
                f"graphs differ: {len(missing)} triple(s) missing, {len(extra)} extra (canonical bnode labels)",
                "-- summary, bnodes squashed to _:b --",
                *(f"- {t}" for t in sorted(sq_missing.elements())),
                *(f"+ {t}" for t in sorted(sq_extra.elements())),
                "-- missing (in expected, not in result) --",
                *_nt(missing),
                "-- extra (in result, not in expected) --",
                *_nt(extra),
            ]
        )
    )
