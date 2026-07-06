"""Tests for the scoring math and tracker — no API access required."""

from pathlib import Path

import pytest

from cre_researcher.models import Prospect, ScoreBreakdown
from cre_researcher.scoring import DIMENSIONS, compute_score, priority_band
from cre_researcher.tracker import LeadTracker


def test_weights_sum_to_100():
    assert sum(w for _, w in DIMENSIONS.values()) == 100


def test_all_threes_is_100():
    assert compute_score({k: 3 for k in DIMENSIONS}) == 100


def test_all_zeros_is_0():
    assert compute_score({k: 0 for k in DIMENSIONS}) == 0


def test_weighted_partial_score():
    # fit (25%) at 3, everything else 0 -> 25.
    dims = {k: 0 for k in DIMENSIONS}
    dims["fit"] = 3
    assert compute_score(dims) == 25


def test_missing_dimension_treated_as_zero():
    assert compute_score({"fit": 3}) == 25


def test_out_of_range_raises():
    with pytest.raises(ValueError):
        compute_score({**{k: 0 for k in DIMENSIONS}, "fit": 4})


@pytest.mark.parametrize(
    "score,grade",
    [(100, "A"), (80, "A"), (79, "B"), (60, "B"), (59, "C"), (40, "C"), (39, "D"), (0, "D")],
)
def test_priority_bands(score, grade):
    assert priority_band(score).grade == grade


def _sample_prospect(name="Acme Cold Storage", fit=3) -> Prospect:
    return Prospect(
        prospect=name,
        segment="owner",
        market="Omaha industrial",
        property_or_need="Aging 40k sqft warehouse near new interchange",
        trigger="City approved an interchange expansion 0.5mi away",
        strategy="listing",
        contact_angle="Offer a quiet valuation given the road-driven value bump",
        next_step="call",
        draft_outreach="Saw the interchange approval by your building — worth a quick value read?",
        scores=ScoreBreakdown(
            warmth=0, timing=3, fit=fit, motivation=2, contact_confidence=1, deal_potential=3
        ),
        sources=["https://example.gov/agenda"],
    )


def test_prospect_score_and_priority():
    p = _sample_prospect()
    # timing 3*20 + fit 3*25 + motivation 2/3*20 + contact 1/3*10 + deal 3*15 = 20+25+13.33+3.33+15
    assert p.score == 77
    assert p.priority.startswith("B")


def test_tracker_upsert_and_dedupe(tmp_path: Path):
    csv_path = tmp_path / "leads.csv"
    tracker = LeadTracker(csv_path)

    added, updated = tracker.upsert([_sample_prospect()])
    assert (added, updated) == (1, 0)
    tracker.save()

    # Reload and set a manual column, then re-upsert the same prospect.
    tracker = LeadTracker(csv_path)
    tracker.rows[0]["status"] = "called"
    tracker.rows[0]["notes"] = "left voicemail"
    tracker.save()

    tracker = LeadTracker(csv_path)
    added, updated = tracker.upsert([_sample_prospect()])
    assert (added, updated) == (0, 1)
    # Manual columns preserved across re-research.
    assert tracker.rows[0]["status"] == "called"
    assert tracker.rows[0]["notes"] == "left voicemail"
    assert len(tracker.rows) == 1


def test_tracker_adds_distinct_property(tmp_path: Path):
    tracker = LeadTracker(tmp_path / "leads.csv")
    tracker.upsert([_sample_prospect()])

    # Same owner, a different asset -> a new row (dedupe key is prospect + property).
    other = _sample_prospect()
    other.property_or_need = "Vacant retail pad on Dodge St"
    added, updated = tracker.upsert([other])
    assert (added, updated) == (1, 0)
    assert len(tracker.rows) == 2
