"""Pydantic models for the structured prospect output.

These map directly onto the "Core Output" table in README.md, plus the six
scoring dimensions. The model fills these in; ``scoring.py`` derives the final
score and band from ``ScoreBreakdown``.
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

from .scoring import compute_score, priority_band

Segment = Literal["owner", "tenant", "investor", "broker", "developer", "lender", "other"]
Strategy = Literal[
    "listing",
    "acquisition",
    "tenant_rep",
    "buyer_rep",
    "land_development",
    "relationship",
]
NextStep = Literal[
    "call",
    "email",
    "intro_request",
    "research",
    "meeting",
    "site_tour",
    "follow_up",
]


class ScoreBreakdown(BaseModel):
    """The six scoring dimensions, each 0-3. See the rubric in README.md."""

    warmth: int = Field(ge=0, le=3, description="Referral/relationship strength (3) vs cold (0)")
    timing: int = Field(ge=0, le=3, description="Clear current reason to talk (3) vs none (0)")
    fit: int = Field(ge=0, le=3, description="Match to your Nebraska market and CRE lane")
    motivation: int = Field(ge=0, le=3, description="Likely reason to transact or talk")
    contact_confidence: int = Field(ge=0, le=3, description="Decision maker and channel known")
    deal_potential: int = Field(ge=0, le=3, description="Commercial value of the opportunity")

    def as_dict(self) -> dict[str, int]:
        return self.model_dump()


class Prospect(BaseModel):
    """One prospect row. Fields mirror the Core Output table in README.md."""

    prospect: str = Field(description="Company, owner entity, tenant, investor, broker, or developer")
    segment: Segment
    market: str = Field(description="Nebraska market or submarket (e.g. Omaha industrial)")
    property_or_need: str = Field(
        description="The asset, parcel, space need, acquisition target, or relationship reason"
    )
    trigger: str = Field(
        description="The specific, current reason this person is worth contacting now. "
        "No trigger means no outreach."
    )
    strategy: Strategy
    contact_angle: str = Field(description="The exact reason to reach out")
    next_step: NextStep
    draft_outreach: str = Field(
        description="A short, personalized message tied to the trigger. No generic 'checking in'."
    )
    scores: ScoreBreakdown
    sources: list[str] = Field(
        default_factory=list,
        description="URLs or citations backing the trigger and key facts",
    )

    @property
    def score(self) -> int:
        return compute_score(self.scores.as_dict())

    @property
    def priority(self) -> str:
        band = priority_band(self.score)
        return f"{band.grade} - {band.label}"

    @property
    def action(self) -> str:
        return priority_band(self.score).action


class ProspectList(BaseModel):
    """Container so structured output returns a top-level object, not a bare array."""

    prospects: list[Prospect]
