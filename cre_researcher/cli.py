"""Command-line interface for the Nebraska CRE prospecting researcher."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from .scoring import DIMENSIONS, priority_band
from .tracker import LeadTracker, render_markdown

DEFAULT_TRACKER = "leads.csv"

_SEGMENTS = ["owner", "tenant", "investor", "broker", "developer", "lender", "other"]
_STRATEGIES = [
    "listing",
    "acquisition",
    "tenant_rep",
    "buyer_rep",
    "land_development",
    "relationship",
]


def _progress(message: str) -> None:
    print(f"  … {message}", file=sys.stderr, flush=True)


def cmd_research(args: argparse.Namespace) -> int:
    # Imported here so `show` and `--help` work without anthropic installed/keyed.
    from .agent import CREResearcher

    try:
        researcher = CREResearcher()
    except RuntimeError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    print(
        f"Researching up to {args.count} {args.segment} prospects in "
        f"{args.market} ({args.strategy})...",
        file=sys.stderr,
    )
    prospects = researcher.research(
        market=args.market,
        segment=args.segment,
        strategy=args.strategy,
        count=args.count,
        notes=args.notes,
        on_progress=None if args.quiet else _progress,
    )

    markdown = render_markdown(prospects)
    if args.out:
        Path(args.out).write_text(markdown + "\n", encoding="utf-8")
        print(f"Wrote report to {args.out}", file=sys.stderr)
    else:
        print(markdown)

    if not args.no_track and prospects:
        tracker = LeadTracker(args.tracker)
        added, updated = tracker.upsert(prospects)
        tracker.save()
        print(
            f"Lead tracker {args.tracker}: {added} added, {updated} updated "
            f"({len(tracker.rows)} total).",
            file=sys.stderr,
        )
    return 0


def cmd_show(args: argparse.Namespace) -> int:
    tracker = LeadTracker(args.tracker)
    if not tracker.rows:
        print(f"No leads in {args.tracker} yet. Run `cre research` first.", file=sys.stderr)
        return 0

    rows = sorted(tracker.rows, key=lambda r: int(r.get("score") or 0), reverse=True)
    if args.min_score:
        rows = [r for r in rows if int(r.get("score") or 0) >= args.min_score]
    if args.priority:
        rows = [r for r in rows if r.get("priority", "").startswith(args.priority.upper())]

    cols = [
        ("prospect", "Prospect"),
        ("segment", "Segment"),
        ("market", "Market"),
        ("score", "Score"),
        ("priority", "Priority"),
        ("status", "Status"),
        ("next_step", "Next Step"),
        ("follow_up_date", "Follow-up"),
    ]
    print("| " + " | ".join(label for _, label in cols) + " |")
    print("|" + "|".join(["---"] * len(cols)) + "|")
    for r in rows:
        cells = [(r.get(key, "") or "").replace("|", "\\|") for key, _ in cols]
        print("| " + " | ".join(cells) + " |")
    print(f"\n{len(rows)} lead(s).", file=sys.stderr)
    return 0


def cmd_rubric(_: argparse.Namespace) -> int:
    print("Scoring rubric — each dimension 0-3, weighted to a 0-100 score:\n")
    for _, (label, weight) in DIMENSIONS.items():
        print(f"  {label:<20} {weight:>3}%")
    print("\nPriority bands:")
    for score in (85, 70, 50, 20):
        band = priority_band(score)
        print(f"  {band.floor:>3}+  {band.grade} - {band.label:<16} {band.action}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="cre",
        description="Nebraska CRE prospecting researcher — find, score, and draft outreach.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    r = sub.add_parser("research", help="Research and score prospects via web search.")
    r.add_argument("--market", required=True, help="Market or submarket, e.g. 'Omaha industrial'")
    r.add_argument("--segment", required=True, choices=_SEGMENTS, help="Target segment")
    r.add_argument(
        "--strategy", required=True, choices=_STRATEGIES, help="Prospecting strategy"
    )
    r.add_argument("--count", type=int, default=10, help="Max prospects to find (default 10)")
    r.add_argument("--notes", help="Extra context to steer the search")
    r.add_argument("--out", help="Write the Markdown report to this file instead of stdout")
    r.add_argument("--tracker", default=DEFAULT_TRACKER, help="Lead tracker CSV path")
    r.add_argument("--no-track", action="store_true", help="Do not write to the lead tracker")
    r.add_argument("--quiet", action="store_true", help="Suppress progress output")
    r.set_defaults(func=cmd_research)

    s = sub.add_parser("show", help="Show the current lead tracker.")
    s.add_argument("--tracker", default=DEFAULT_TRACKER, help="Lead tracker CSV path")
    s.add_argument("--min-score", type=int, help="Only show leads at or above this score")
    s.add_argument("--priority", help="Filter by band letter, e.g. A")
    s.set_defaults(func=cmd_show)

    rb = sub.add_parser("rubric", help="Print the scoring rubric.")
    rb.set_defaults(func=cmd_rubric)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
