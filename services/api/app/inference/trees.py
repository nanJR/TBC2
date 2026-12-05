"""Walk XGBoost's decision trees in plain Python, and credit each move to a fact.

Kept apart from dropout.py with no imports, so the ml/ export script can run the exact same
code to check it against XGBoost.

Each tree is a list of nodes: [feature index (-1 for a leaf), split value, yes, no, value].
For a leaf, value is its answer; for a split, the average answer of the leaves below it.
"""

import math


def predict(
    trees: list[list[list[float]]], base_margin: float, x: list[float]
) -> tuple[float, list[float]]:
    """The probability of a bad outcome, and how much each fact pushed it (log-odds)."""
    margin = base_margin
    pushes = [0.0] * len(x)
    for tree in trees:
        node = 0
        margin += tree[0][4]  # start from the tree's average answer...
        while tree[node][0] >= 0:  # ...and walk down until a leaf
            feature, split, yes, no, value = tree[node]
            child = int(yes) if x[int(feature)] < split else int(no)
            # The move from this node's average to the child's is credited to the fact.
            pushes[int(feature)] += tree[child][4] - value
            margin += tree[child][4] - value
            node = child
    return 1 / (1 + math.exp(-margin)), pushes
