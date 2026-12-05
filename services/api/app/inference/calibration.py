"""Turn a model's raw score into a probability you can read as "chance of TB".

A raw score of 0.9 doesn't mean a 90% chance of TB. Training picks scores that separate TB
from not-TB well, not ones that match real chances. Platt calibration fixes this with two
numbers (a, b) fitted on development data:

    probability = sigmoid(a * logit(score) + b)

Think of the raw score as an oven dial, and the two numbers as the sticker that says what
temperature each mark on the dial really is.

The probability still reflects the TB share in the training data (about a third), which is
far higher than among people walking into a pharmacy. So it is shown for comparison
between people, not as a diagnosis.
"""

import math

EDGE = 1e-6


def logit(p: float) -> float:
    p = min(max(p, EDGE), 1 - EDGE)
    return math.log(p / (1 - p))


def sigmoid(z: float) -> float:
    return 1 / (1 + math.exp(-z))


def calibrated(score: float, platt: tuple[float, float] | None) -> float | None:
    """The calibrated probability, or None if the model has no calibration numbers."""
    if platt is None:
        return None
    a, b = platt
    return sigmoid(a * logit(score) + b)
