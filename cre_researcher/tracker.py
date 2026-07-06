"""Lead tracker: persist prospects to CSV, dedupe, and render Markdown tables.

The CSV is the durable lead list. Re-running research appends new prospects and
refreshes existing ones (keyed by prospect + property/need), preserving any
manually maintained status/follow-up columns.
"""

from __future__ import annotations

import csv
import datetime
from pathlib import Path

from .models import Prospect

# Derived columns written on top of the model's fields, plus manual workflow columns.
FIELDNAMES = [
    "prospect",
    "segment",
    "market",
    "property_or_need",
    "trigger",
    "strategy",
    "score",
    "priority",
    "contact_angle",
    "next_step",
    "draft_outreach",
    "sources",
    "first_added",
    "last_researched",
    # Manual workflow columns — never overwritten once set by the user.
    "status",
    "follow_up_date",
    "notes",
]

_MANUAL_COLUMNS = ("status", "follow_up_date", "notes")


def _key(prospect: str, property_or_need: str) -> str:
    return f"{prospect.strip().lower()}||{property_or_need.strip().lower()}"


def _today() -> str:
    return datetime.date.today().isoformat()


def prospect_to_row(p: Prospect) -> dict[str, str]:
    return {
        "prospect": p.prospect,
        "segment": p.segment,
        "market": p.market,
        "property_or_need": p.property_or_need,
        "trigger": p.trigger,
        "strategy": p.strategy,
        "score": str(p.score),
        "priority": p.priority,
        "contact_angle": p.contact_angle,
        "next_step": p.next_step,
        "draft_outreach": p.draft_outreach,
        "sources": " ; ".join(p.sources),
    }


class LeadTracker:
    def __init__(self, path: str | Path) -> None:
        self.path = Path(path)
        self.rows: list[dict[str, str]] = []
        self._index: dict[str, int] = {}
        if self.path.exists():
            self._load()

    def _load(self) -> None:
        with self.path.open(newline="", encoding="utf-8") as f:
            for row in csv.DictReader(f):
                normalized = {name: row.get(name, "") or "" for name in FIELDNAMES}
                self._index[_key(normalized["prospect"], normalized["property_or_need"])] = len(
                    self.rows
                )
                self.rows.append(normalized)

    def upsert(self, prospects: list[Prospect]) -> tuple[int, int]:
        """Add new prospects, refresh existing ones. Returns (added, updated)."""
        added = updated = 0
        today = _today()
        for p in prospects:
            row = prospect_to_row(p)
            key = _key(row["prospect"], row["property_or_need"])
            row["last_researched"] = today
            if key in self._index:
                existing = self.rows[self._index[key]]
                # Preserve manual workflow columns and the original add date.
                row["first_added"] = existing.get("first_added") or today
                for col in _MANUAL_COLUMNS:
                    row[col] = existing.get(col, "")
                self.rows[self._index[key]] = {name: row.get(name, "") for name in FIELDNAMES}
                updated += 1
            else:
                row["first_added"] = today
                for col in _MANUAL_COLUMNS:
                    row[col] = ""
                self._index[key] = len(self.rows)
                self.rows.append({name: row.get(name, "") for name in FIELDNAMES})
                added += 1
        return added, updated

    def save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.path.open("w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=FIELDNAMES)
            writer.writeheader()
            writer.writerows(self.rows)


# --- Markdown rendering ------------------------------------------------------

_MD_COLUMNS = [
    ("prospect", "Prospect"),
    ("segment", "Segment"),
    ("market", "Market"),
    ("trigger", "Trigger"),
    ("strategy", "Strategy"),
    ("score", "Score"),
    ("priority", "Priority"),
    ("next_step", "Next Step"),
]


def _md_escape(value: str) -> str:
    return value.replace("|", "\\|").replace("\n", " ").strip()


def render_markdown(prospects: list[Prospect]) -> str:
    if not prospects:
        return "_No prospects with a real trigger were found. Try a broader market or segment._"

    header = "| " + " | ".join(label for _, label in _MD_COLUMNS) + " |"
    divider = "|" + "|".join(["---"] * len(_MD_COLUMNS)) + "|"
    lines = [header, divider]
    for p in prospects:
        row = prospect_to_row(p)
        cells = [_md_escape(row[key]) for key, _ in _MD_COLUMNS]
        lines.append("| " + " | ".join(cells) + " |")

    detail = ["", "### Details", ""]
    for p in prospects:
        detail.append(f"**{_md_escape(p.prospect)}** — {p.score} ({p.priority})")
        detail.append(f"- Property / Need: {_md_escape(p.property_or_need)}")
        detail.append(f"- Trigger: {_md_escape(p.trigger)}")
        detail.append(f"- Contact angle: {_md_escape(p.contact_angle)}")
        detail.append(f"- Next step: {p.next_step}")
        detail.append(f"- Draft outreach: {_md_escape(p.draft_outreach)}")
        if p.sources:
            detail.append(f"- Sources: {_md_escape(' ; '.join(p.sources))}")
        detail.append("")
    return "\n".join(lines + detail)
