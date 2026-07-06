"""The researcher: run web-search research, then structure the findings.

Phase 1 (research): an agentic call with the server-side web_search tool, adaptive
thinking, and streaming. Claude searches for current signals and writes findings.
Phase 2 (structure): a structured-output pass (`messages.parse`) turns those free-form
findings into validated `Prospect` records. Scores are computed in Python from the
model's 0-3 dimension ratings — the model never invents the final number.
"""

from __future__ import annotations

import os

import anthropic

from .models import Prospect, ProspectList
from .prompts import research_system_prompt, research_task_prompt, structure_prompt

MODEL = "claude-opus-4-8"

# web_search_20260209 (dynamic filtering) is supported on Opus 4.8.
_WEB_SEARCH_TOOL = {
    "type": "web_search_20260209",
    "name": "web_search",
    "max_uses": 12,
    "user_location": {"type": "approximate", "country": "US", "region": "Nebraska"},
}

# Server-side tool loops cap out and return stop_reason "pause_turn"; re-send to resume.
_MAX_CONTINUATIONS = 6


class CREResearcher:
    def __init__(self, client: anthropic.Anthropic | None = None) -> None:
        if client is None:
            if not (
                os.environ.get("ANTHROPIC_API_KEY") or os.environ.get("ANTHROPIC_AUTH_TOKEN")
            ):
                raise RuntimeError(
                    "No Anthropic credentials found. Set ANTHROPIC_API_KEY (or run "
                    "`ant auth login`) before running research."
                )
            client = anthropic.Anthropic()
        self.client = client

    def research(
        self,
        *,
        market: str,
        segment: str,
        strategy: str,
        count: int = 10,
        notes: str | None = None,
        on_progress=None,
    ) -> list[Prospect]:
        findings = self._research_phase(
            market=market,
            segment=segment,
            strategy=strategy,
            count=count,
            notes=notes,
            on_progress=on_progress,
        )
        if on_progress:
            on_progress("Structuring findings into scored prospects...")
        prospects = self._structure_phase(findings)
        # Highest priority first.
        prospects.sort(key=lambda p: p.score, reverse=True)
        return prospects

    def _research_phase(
        self, *, market, segment, strategy, count, notes, on_progress
    ) -> str:
        messages = [
            {
                "role": "user",
                "content": research_task_prompt(
                    market=market,
                    segment=segment,
                    strategy=strategy,
                    count=count,
                    notes=notes,
                ),
            }
        ]
        for _ in range(_MAX_CONTINUATIONS):
            with self.client.messages.stream(
                model=MODEL,
                max_tokens=16000,
                system=research_system_prompt(),
                thinking={"type": "adaptive"},
                tools=[_WEB_SEARCH_TOOL],
                messages=messages,
            ) as stream:
                if on_progress:
                    for event in stream:
                        _report_stream_event(event, on_progress)
                response = stream.get_final_message()

            if response.stop_reason == "pause_turn":
                # Server tool loop paused; append and resume.
                messages.append({"role": "assistant", "content": response.content})
                continue
            return _extract_text(response)
        # Ran out of continuations; return whatever text we have.
        return _extract_text(response)

    def _structure_phase(self, findings: str) -> list[Prospect]:
        response = self.client.messages.parse(
            model=MODEL,
            max_tokens=16000,
            messages=[{"role": "user", "content": structure_prompt(findings)}],
            output_format=ProspectList,
        )
        parsed = response.parsed_output
        if parsed is None:
            raise RuntimeError("Structuring failed: model did not return valid output.")
        return list(parsed.prospects)


def _extract_text(response) -> str:
    return "\n".join(block.text for block in response.content if block.type == "text").strip()


def _report_stream_event(event, on_progress) -> None:
    """Surface a light progress signal for searches and thinking."""
    if event.type == "content_block_start":
        block = getattr(event, "content_block", None)
        if block is not None and getattr(block, "type", None) == "server_tool_use":
            on_progress("Searching the web...")
