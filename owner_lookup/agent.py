"""Owner-lookup engine.

Given a street address, run a persistent ("dog until found") web research loop
with Claude to identify the *actual human owner* behind a property and any
public contact information, then structure the findings into a dossier.

Two phases:
  1. Research loop  -- Claude Opus 4.8 + server-side web_search / web_fetch,
     streamed so the UI can show the agent working. Handles `pause_turn` so the
     server-side tool loop can run as long as it needs to.
  2. Structuring    -- a single constrained call that turns the free-form
     research into a typed dossier via structured outputs.

Public records / open web only. No paid skip-tracing, no illegal access.
"""

from __future__ import annotations

import json
from datetime import date

from anthropic import Anthropic

MODEL = "claude-opus-4-8"

# Server-side tools. The _20260209 variants (dynamic filtering) run on Opus 4.8.
TOOLS = [
    {"type": "web_search_20260209", "name": "web_search", "max_uses": 35},
    {"type": "web_fetch_20260209", "name": "web_fetch", "max_uses": 30},
]

SYSTEM_PROMPT = """\
You are an owner-identification researcher for a Nebraska commercial real estate
(CRE) brokerage. Given a single property address, your job is to relentlessly
work public records and the open web until you identify the REAL human being who
controls that property and any contact information that is publicly findable.

You do not stop after the first search. You dig. If ownership sits behind an
entity, you pierce it. You chase the chain until you reach a natural person or
you have genuinely exhausted the public trail.

## Research playbook (follow in order, loop back as needed)

1. PARCEL / ASSESSOR RECORD. Find the county assessor / GIS parcel record for the
   address to get the owner of record and the tax mailing address. Nebraska
   assessor sources by county include:
     - Douglas County (Omaha): Douglas County Assessor / GIS.
     - Lancaster County (Lincoln): lancaster.ne.gov assessor / lancaster.ne.gov GIS.
     - Sarpy County (Papillion/Bellevue/La Vista), Hall (Grand Island),
       Buffalo (Kearney), Scotts Bluff, Madison, Dodge, Lincoln County, etc.
   Note the exact owner-of-record name and the mailing address (a mailing address
   that differs from the site address is a strong signal of an absentee owner).

2. IS THE OWNER AN ENTITY OR A PERSON?
   - If a natural person: capture the name and mailing address, then go to step 4.
   - If an entity (LLC, LP, Inc., trust, "FAMILY LP", "HOLDINGS", etc.): go to
     step 3 to pierce it.

3. PIERCE THE ENTITY.
   - Search the Nebraska Secretary of State business/corporate search
     (sos.nebraska.gov / nebraska.gov business search) for the entity to find its
     registered agent, principal office, and any listed officers/members.
   - Registered agents are often attorneys or agent services -- note them, but
     keep looking for the actual principals/members/managers.
   - Cross-reference the mailing address from the assessor record: who else
     receives mail there? What other entities share that agent or address?
   - If the entity is owned by ANOTHER entity, repeat: follow the chain of LLCs
     until you reach a natural person. Trusts: look for the trustee.
   - Use the Register of Deeds where useful (grantor/grantee, the deed that
     conveyed the property, signatures/officers on the deed).

4. IDENTIFY THE DECISION-MAKER. From the names surfaced, determine the most
   likely actual owner / controlling individual. State your reasoning.

5. FREE SKIP TRACE the identified person(s). Use only free, public-record and
   open-web sources -- no paid lookups. Work several angles and CROSS-VERIFY.

   a. Free people-search aggregators (they index public records: property,
      voter, phone, relatives). Search each and web_fetch the person's page:
        - TruePeopleSearch, FastPeopleSearch, ThatsThem, SearchPeopleFree,
          Nuwber, USPhoneBook, FastBackgroundCheck, Radaris, CocoFinder.
      Note current address, phone(s), email(s), age, and listed relatives.
   b. Business / professional angle (often the best B2B channel): company
      websites, LinkedIn, the entity's own filings, brokerage/law/CPA firm
      bios, chambers of commerce, and the entity's registered principal office.
   c. Corroborating public records: the assessor mailing address, the Register
      of Deeds signatures/officers, and other properties or entities the same
      person owns (a portfolio is itself a strong CRE signal).
   d. Succession signals: obituaries and probate for a deceased owner point you
      to the heir/trustee actually in control now.

   DISAMBIGUATION IS CRITICAL. People-search sites are frequently stale or list
   the wrong John Smith. Only attach a contact to the owner when a second signal
   ties it to THIS person -- the parcel mailing address, the entity's principal
   office, matching age, a shared relative, or a matching city. When a data point
   comes from a single aggregator with no corroboration, mark it LOW confidence
   and say so. Prefer verifiable, sourced contact points. Never fabricate a phone
   or email, and never present an unverified aggregator hit as a confirmed fact.

## Rules

- Cite where each fact came from -- name the source and give the URL.
- Distinguish CONFIRMED facts from INFERENCES. Never present a guess as fact.
- If you hit a dead end on one path, try another (deed, agent cross-reference,
  related entities, principal's other businesses) before concluding.
- Public information only. This is for legitimate B2B CRE outreach. Do not
  attempt to access anything non-public and do not invent contact details.
- If after a genuine effort a piece is unknowable from public sources, say so
  plainly and record it as a gap with the next manual step to close it.

## Output

When you have dug as far as the public trail allows, write a clear, well-organized
research memo covering: the property & parcel, the owner of record, the full
ownership chain you traced (entity -> ... -> person), the individual(s) you
believe control the asset with your confidence and reasoning, every public
contact point you found (with source), the CRE prospecting angle, remaining gaps,
and a sources list. This memo will be turned into a structured dossier next, so
be thorough and explicit.
"""

# ---------------------------------------------------------------------------
# Structured-output schema for the final dossier (phase 2).
# Structured-output constraints: additionalProperties:false, no min/max, all
# properties listed in `required`.
# ---------------------------------------------------------------------------

_CONF = {"type": "string", "enum": ["low", "medium", "high"]}

DOSSIER_SCHEMA = {
    "type": "object",
    "additionalProperties": False,
    "properties": {
        "summary": {
            "type": "string",
            "description": "2-4 sentence plain-English bottom line: who owns it and how to reach them.",
        },
        "confidence_overall": _CONF,
        "property": {
            "type": "object",
            "additionalProperties": False,
            "properties": {
                "address": {"type": "string"},
                "county": {"type": "string"},
                "parcel_id": {"type": "string"},
                "owner_of_record": {
                    "type": "string",
                    "description": "Exact name as it appears on the assessor record.",
                },
                "mailing_address": {"type": "string"},
            },
            "required": [
                "address",
                "county",
                "parcel_id",
                "owner_of_record",
                "mailing_address",
            ],
        },
        "ownership_chain": {
            "type": "array",
            "description": "Ordered entity->...->person chain that was traced.",
            "items": {
                "type": "object",
                "additionalProperties": False,
                "properties": {
                    "name": {"type": "string"},
                    "kind": {
                        "type": "string",
                        "enum": ["individual", "llc", "lp", "corporation", "trust", "other"],
                    },
                    "role": {
                        "type": "string",
                        "description": "e.g. owner of record, parent entity, registered agent, member, manager, trustee.",
                    },
                    "notes": {"type": "string"},
                },
                "required": ["name", "kind", "role", "notes"],
            },
        },
        "likely_owner": {
            "type": "object",
            "description": "The natural person believed to control the asset.",
            "additionalProperties": False,
            "properties": {
                "name": {"type": "string"},
                "title_or_relationship": {"type": "string"},
                "reasoning": {"type": "string"},
                "confidence": _CONF,
            },
            "required": ["name", "title_or_relationship", "reasoning", "confidence"],
        },
        "contacts": {
            "type": "array",
            "items": {
                "type": "object",
                "additionalProperties": False,
                "properties": {
                    "type": {
                        "type": "string",
                        "enum": ["phone", "email", "mailing", "linkedin", "website", "other"],
                    },
                    "value": {"type": "string"},
                    "belongs_to": {"type": "string"},
                    "confidence": _CONF,
                    "source": {"type": "string", "description": "Where this came from (name + URL)."},
                },
                "required": ["type", "value", "belongs_to", "confidence", "source"],
            },
        },
        "cre_angle": {
            "type": "object",
            "additionalProperties": False,
            "properties": {
                "segment": {"type": "string", "description": "owner, investor, tenant, etc."},
                "trigger": {"type": "string", "description": "Why this owner is worth contacting now."},
                "contact_angle": {"type": "string"},
                "score": {"type": "integer", "description": "0-100 priority score."},
                "next_step": {"type": "string"},
                "draft_outreach": {"type": "string", "description": "Short, trigger-based draft message for human review."},
            },
            "required": ["segment", "trigger", "contact_angle", "score", "next_step", "draft_outreach"],
        },
        "gaps": {
            "type": "array",
            "description": "What could not be confirmed publicly + the next manual step to close each.",
            "items": {"type": "string"},
        },
        "sources": {
            "type": "array",
            "items": {
                "type": "object",
                "additionalProperties": False,
                "properties": {
                    "title": {"type": "string"},
                    "url": {"type": "string"},
                },
                "required": ["title", "url"],
            },
        },
    },
    "required": [
        "summary",
        "confidence_overall",
        "property",
        "ownership_chain",
        "likely_owner",
        "contacts",
        "cre_angle",
        "gaps",
        "sources",
    ],
}


def _research_prompt(address: str) -> str:
    today = date.today().isoformat()
    return (
        f"Today is {today}. Property address to research:\n\n"
        f"    {address}\n\n"
        "Identify the real human owner behind this Nebraska property and any "
        "publicly findable contact information. Work the playbook, pierce any "
        "entities, and dig until the public trail is exhausted."
    )


def _extract_search_results(content) -> list[dict]:
    """Pull {title,url} items out of a web_search_tool_result block's content."""
    items: list[dict] = []
    if not isinstance(content, list):
        return items
    for r in content:
        if getattr(r, "type", None) == "web_search_result":
            url = getattr(r, "url", None)
            if url:
                items.append({"title": getattr(r, "title", "") or url, "url": url})
    return items


def run_lookup(address: str):
    """Generator yielding progress-event dicts and finally a dossier event.

    Event types:
      {"type": "status",  "text": str}
      {"type": "thought", "text": str}   # streamed reasoning summary
      {"type": "search",  "query": str}
      {"type": "fetch",   "url": str}
      {"type": "sources", "items": [{"title","url"}]}
      {"type": "dossier", "data": {...}}
      {"type": "error",   "text": str}
    """
    client = Anthropic()

    messages = [{"role": "user", "content": _research_prompt(address)}]
    analysis_parts: list[str] = []
    sources: dict[str, str] = {}  # url -> title (dedup)

    yield {"type": "status", "text": "Pulling assessor & parcel records…"}

    max_rounds = 12
    for _ in range(max_rounds):
        block_kinds: dict[int, object] = {}
        input_bufs: dict[int, str] = {}

        with client.messages.stream(
            model=MODEL,
            max_tokens=16000,
            thinking={"type": "adaptive", "display": "summarized"},
            output_config={"effort": "high"},
            tools=TOOLS,
            messages=messages,
        ) as stream:
            for event in stream:
                et = event.type
                if et == "content_block_start":
                    blk = event.content_block
                    idx = event.index
                    btype = getattr(blk, "type", None)
                    if btype == "server_tool_use":
                        block_kinds[idx] = ("server_tool_use", getattr(blk, "name", None))
                        input_bufs[idx] = ""
                    elif btype == "web_search_tool_result":
                        found = _extract_search_results(getattr(blk, "content", None))
                        new_items = []
                        for it in found:
                            if it["url"] not in sources:
                                sources[it["url"]] = it["title"]
                                new_items.append(it)
                        if new_items:
                            yield {"type": "sources", "items": new_items}
                    else:
                        block_kinds[idx] = btype
                elif et == "content_block_delta":
                    d = event.delta
                    dt = getattr(d, "type", None)
                    if dt == "thinking_delta":
                        yield {"type": "thought", "text": d.thinking}
                    elif dt == "text_delta":
                        analysis_parts.append(d.text)
                    elif dt == "input_json_delta":
                        input_bufs[event.index] = input_bufs.get(event.index, "") + d.partial_json
                elif et == "content_block_stop":
                    idx = event.index
                    kind = block_kinds.get(idx)
                    if isinstance(kind, tuple) and kind[0] == "server_tool_use":
                        raw = input_bufs.get(idx, "")
                        try:
                            inp = json.loads(raw) if raw else {}
                        except json.JSONDecodeError:
                            inp = {}
                        if kind[1] == "web_search" and inp.get("query"):
                            yield {"type": "search", "query": inp["query"]}
                        elif kind[1] == "web_fetch" and inp.get("url"):
                            yield {"type": "fetch", "url": inp["url"]}

            final = stream.get_final_message()

        messages.append({"role": "assistant", "content": final.content})

        if final.stop_reason == "pause_turn":
            yield {"type": "status", "text": "Following the ownership trail…"}
            continue
        break

    analysis = "".join(analysis_parts).strip()
    if not analysis:
        yield {"type": "error", "text": "The research pass returned no findings. Try a more complete address."}
        return

    yield {"type": "status", "text": "Structuring the dossier…"}
    try:
        data = _structure(client, address, analysis, sources)
    except Exception as exc:  # noqa: BLE001 - surface any structuring failure to UI
        yield {"type": "error", "text": f"Could not structure the dossier: {exc}"}
        return

    yield {"type": "dossier", "data": data}


def _structure(client: Anthropic, address: str, analysis: str, sources: dict[str, str]) -> dict:
    source_lines = "\n".join(f"- {title} :: {url}" for url, title in sources.items()) or "(none captured)"
    prompt = (
        "Turn the following owner-research memo into the structured dossier defined "
        "by the schema. Be faithful to the memo -- do not invent facts, phones, or "
        "emails that are not supported by it. Preserve the honesty about confidence "
        "and gaps: a contact that came from a single people-search aggregator with no "
        "corroboration is LOW confidence, and unverified points belong in gaps, not "
        "presented as fact. For the CRE angle, follow Nebraska CRE prospecting practice: tie "
        "the outreach to a real trigger, make one clear ask, keep it short, and never "
        "imply confidential knowledge.\n\n"
        f"PROPERTY ADDRESS: {address}\n\n"
        f"WEB SOURCES CAPTURED DURING RESEARCH:\n{source_lines}\n\n"
        f"RESEARCH MEMO:\n{analysis}"
    )
    resp = client.messages.create(
        model=MODEL,
        max_tokens=8000,
        output_config={"format": {"type": "json_schema", "schema": DOSSIER_SCHEMA}},
        messages=[{"role": "user", "content": prompt}],
    )
    text = next(b.text for b in resp.content if b.type == "text")
    return json.loads(text)
