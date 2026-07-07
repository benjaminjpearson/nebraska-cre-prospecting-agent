# Nebraska CRE Prospecting Agent

## Owner Lookup tool

A local web app that takes a property address and **dogs the public record until it finds the actual human owner and their contact information** — piercing LLCs, LPs, and trusts along the way. Built for the owner-prospecting workflow described below.

- **Input:** a street address (e.g. `1620 Dodge St, Omaha, NE 68102`).
- **What it does:** runs a persistent research loop with Claude (Opus 4.8) using live web search — assessor/parcel record → owner of record → Nebraska Secretary of State business search to pierce any entity → chase the ownership chain to a natural person → **free skip trace** (free public people-search aggregators — TruePeopleSearch, FastPeopleSearch, ThatsThem, etc. — cross-verified against the parcel mailing address and entity filings) → a scored CRE outreach angle with a draft message.
- **Output:** a structured dossier (owner, ownership chain, contacts with sources, confidence, gaps, and a draft outreach message for your review). Public records and the open web only — no paid skip-tracing, no non-public access.

### Run it

```bash
pip install -r requirements.txt
cp .env.example .env          # then put your key in .env
export ANTHROPIC_API_KEY=sk-ant-...   # or set it in .env
python -m owner_lookup.server
# open http://127.0.0.1:5000
```

Paste an address, hit **Find owner**, and watch the agent's searches and reasoning stream in the Activity panel while it works. The dossier renders on the right when the trail is exhausted. Always human-review the draft outreach before sending (see Outreach Rules below).

**Layout:** `owner_lookup/agent.py` (research loop + dossier structuring), `owner_lookup/server.py` (Flask + NDJSON stream), `owner_lookup/templates/index.html` (UI).

---

## Mission

Find, score, and prepare outreach for Nebraska commercial real estate prospects across brokerage, acquisitions, leasing, tenant representation, buyer representation, land development, and relationship building.

The agent should not send messages by itself. It should research, rank, and draft the next move for your review.

## Core Output

For each prospect, produce:

| Field | What It Means |
|---|---|
| Prospect | Company, owner entity, tenant, investor, broker, developer, or relationship source |
| Segment | Owner, tenant, investor, broker, developer, lender, or other |
| Market | Nebraska market or submarket |
| Property / Need | The asset, parcel, space need, acquisition target, or relationship reason |
| Trigger | The specific reason this person is worth contacting now |
| Strategy | Listing, acquisition, tenant rep, buyer rep, land development, or relationship |
| Score | 0-100 priority score using the scoring rubric |
| Contact Angle | The exact reason to reach out |
| Next Step | Call, email, intro request, research, meeting, site tour, or follow-up |
| Draft Outreach | A short personalized message based on the trigger |

## Target Segments

### Owners

Best prospects:
- Long-hold owners
- Absentee owners
- Family LLCs
- Tired operators
- Owners with vacancy, deferred maintenance, or older assets
- Land owners in the path of growth

Useful triggers:
- Long hold period
- Recent nearby comp
- Vacancy or for-lease signs
- Ownership transition
- Refinance or loan maturity clue
- Underutilized parcel
- Zoning, utility, road, or planning change nearby

Best angle:
Offer a quiet valuation, buyer demand read, listing strategy, or off-market acquisition conversation.

### Tenants

Best prospects:
- Growing local companies
- Franchise groups
- Medical, industrial, logistics, retail, and service firms
- Companies with space pain: parking, docks, yard, ceiling height, loading, visibility, or expansion limits

Useful triggers:
- Hiring
- New contract
- New location
- Operational growth
- Lease expiration clue
- Relocation or expansion news

Best angle:
Help them compare stay-vs-go options, renewal leverage, or market alternatives before the next lease decision.

### Investors

Best prospects:
- 1031 buyers
- Local private investors
- Family offices
- Small syndicators
- Operators already active in Nebraska

Useful triggers:
- Recent disposition
- New acquisition mandate
- Capital raise
- Existing Nebraska portfolio activity
- Repeated bidding on similar assets

Best angle:
Qualify buy box and timing, then bring relevant off-market or lightly marketed opportunities.

### Brokers

Best prospects:
- Adjacent asset-class specialists
- Submarket experts
- Brokers with owner, tenant, land, or buyer relationships

Useful triggers:
- Recent listings
- Recent closings
- Repeated activity in a target submarket
- Overlapping client needs

Best angle:
Trade market notes and develop referral or collaboration relationships where incentives align.

## Scoring Rubric

Score each dimension from 0 to 3.

| Dimension | Weight | 3 Means | 0 Means |
|---|---:|---|---|
| Warmth | 10% | Referral, existing relationship, or credible mutual connection | Cold with no path to the decision maker |
| Timing | 20% | Clear current reason to talk | No timing signal |
| Fit | 25% | Strong match to your Nebraska market and CRE lane | Weak or outside target |
| Motivation | 20% | Likely reason to sell, buy, lease, list, develop, or talk | No visible motivation |
| Contact Confidence | 10% | Correct decision maker and channel known | No reliable contact path |
| Deal Potential | 15% | Could create a listing, acquisition, tenant rep, buyer rep, land development opportunity, or valuable relationship | Low commercial value |

Priority bands:

| Score | Priority | Action |
|---:|---|---|
| 80-100 | A - pursue now | Call or warm intro within 24-48 hours |
| 60-79 | B - research/follow | Improve research, then contact |
| 40-59 | C - nurture | Add to relationship cadence |
| 0-39 | D - pass | Do not spend time now |

## Agent Workflow

1. Start with one market, target segment, and strategy.
2. Pull prospects from your notes, public records, broker emails, referrals, OMs, city planning agendas, permit data, local business news, job postings, and field notes.
3. For each prospect, identify the trigger first. No trigger means no outreach yet.
4. Score the lead using the six scoring dimensions.
5. Draft one specific outreach angle and one next step.
6. Put the prospect into the lead tracker.
7. After every call or reply, update status, next step, follow-up date, and notes.

## Research Prompts

Use these prompts when asking the agent to work.

### Owner Prospecting

Find Nebraska owner prospects for listings or acquisitions in [market / submarket]. Prioritize long-hold owners, underutilized assets, vacancy, nearby sale comps, and ownership-transition signals. Return a table with prospect, property, owner entity, source, trigger, likely motivation, score, contact angle, and next step.

### Tenant Prospecting

Find Nebraska tenant prospects in [industry / market] that may need lease, renewal, relocation, expansion, or site-selection help. Prioritize hiring, expansion, new contracts, operational constraints, and location growth. Return a table with company, decision maker if known, current location, trigger, space need hypothesis, score, outreach angle, and next step.

### Investor Prospecting

Find investors or buyers likely to acquire [asset class / deal size] in Nebraska. Prioritize 1031 buyers, active local operators, recent sellers, family offices, and investors with existing Nebraska exposure. Return buy-box hypothesis, likely motivation, score, contact angle, and next step.

### Broker Relationship Prospecting

Find brokers who are active in [asset class / market] and could be useful relationship sources for owner, tenant, buyer, land, or development opportunities. Return recent activity, overlap, relationship angle, score, and next step.

## Outreach Rules

- Keep every message tied to a real trigger.
- Do not use generic "checking in" language.
- Make one clear ask.
- Use short messages for cold outreach.
- Do not imply confidential knowledge you do not have.
- Do not send outreach without human review.
- After outreach, create a follow-up date immediately.

## First 30-Day Operating Cadence

Week 1:
- Build 50 owner leads and 25 tenant leads.
- Score everything.
- Contact only A-priority leads.

Week 2:
- Add 25 investors and 25 brokers.
- Start relationship meetings with the highest-fit brokers and referral sources.

Week 3:
- Re-score leads based on replies and call notes.
- Build first market-specific target list, such as Omaha industrial owners or Lincoln growth tenants.

Week 4:
- Review conversion: leads added, contacts made, conversations, meetings, listings, buyer/tenant requirements, and relationship sources.
- Tighten the scoring model based on what actually produced conversations.

