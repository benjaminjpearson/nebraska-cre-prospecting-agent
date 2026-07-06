"""The scoring rubric from the mission spec.

Each of the six dimensions is scored 0-3 by the model. This module turns those
raw dimension scores into the weighted 0-100 priority score and the A/B/C/D
priority band. Keeping the math here (not in the model) makes the score
deterministic, auditable, and testable without hitting the API.
"""

from __future__ import annotations

from dataclasses import dataclass

# Dimension key -> (human label, weight as a percentage). Weights sum to 100.
# Mirrors the "Scoring Rubric" table in README.md.
DIMENSIONS: dict[str, tuple[str, int]] = {
    "warmth": ("Warmth", 10),
    "timing": ("Timing", 20),
    "fit": ("Fit", 25),
    "motivation": ("Motivation", 20),
    "contact_confidence": ("Contact Confidence", 10),
    "deal_potential": ("Deal Potential", 15),
}

MAX_DIMENSION = 3  # each dimension is scored 0..3

assert sum(weight for _, weight in DIMENSIONS.values()) == 100


@dataclass(frozen=True)
class PriorityBand:
    grade: str
    label: str
    action: str
    floor: int


# Ordered high -> low. Mirrors the "Priority bands" table in README.md.
PRIORITY_BANDS: list[PriorityBand] = [
    PriorityBand("A", "pursue now", "Call or warm intro within 24-48 hours", 80),
    PriorityBand("B", "research/follow", "Improve research, then contact", 60),
    PriorityBand("C", "nurture", "Add to relationship cadence", 40),
    PriorityBand("D", "pass", "Do not spend time now", 0),
]


def compute_score(dimensions: dict[str, int]) -> int:
    """Weighted 0-100 priority score from raw 0-3 dimension scores.

    Each dimension contributes ``weight * (raw / 3)``. With every dimension at 3
    the total is exactly 100. Returns a rounded integer.
    """
    total = 0.0
    for key, (_, weight) in DIMENSIONS.items():
        raw = dimensions.get(key, 0)
        if not 0 <= raw <= MAX_DIMENSION:
            raise ValueError(
                f"dimension {key!r} must be between 0 and {MAX_DIMENSION}, got {raw}"
            )
        total += weight * (raw / MAX_DIMENSION)
    return round(total)


def priority_band(score: int) -> PriorityBand:
    """Map a 0-100 score to its priority band."""
    for band in PRIORITY_BANDS:
        if score >= band.floor:
            return band
    return PRIORITY_BANDS[-1]
