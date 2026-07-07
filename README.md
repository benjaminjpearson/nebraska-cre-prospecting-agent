# Do This For Me

Give it one multi-sentence prompt in plain English and it carries out every
task inside it — text someone, schedule a meeting, send an email with an
attachment — after you review the plan.

> **Text Michaela that I'll be home in 20 minutes, schedule a meeting with
> Jared for 2pm and email him the marketing package in this folder.**

That single sentence becomes three tasks. You review them, edit anything, and
click **Run**.

## How it works

```
prompt ──▶ Claude API ──▶ task plan ──▶ you review/edit ──▶ execute
                (parse)                      (web UI)      (real integrations)
```

1. **Parse** — the prompt is sent to the Claude API, which returns a structured
   list of tasks (`sms`, `meeting`, `email`) with resolved times, messages, and
   attachment hints.
2. **Enrich** — each task is matched against your `contacts.json` (name → phone
   / email) and, for emails, against files in the attachments folder.
3. **Review** — the web UI shows every task as an editable card. Nothing is sent
   until you click **Run all tasks**.
4. **Execute** — tasks run through real integrations:
   - **SMS** → Twilio
   - **Meeting** → Google Calendar (with an invite to the attendee)
   - **Email** → Gmail (with attachments pulled from the folder)

## Integrations

| Task | Service | Env vars |
|---|---|---|
| Parse prompt | Anthropic Claude API | `ANTHROPIC_API_KEY` |
| Text | Twilio | `TWILIO_ACCOUNT_SID`, `TWILIO_AUTH_TOKEN`, `TWILIO_FROM_NUMBER` |
| Schedule | Google Calendar | `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET`, `GOOGLE_REFRESH_TOKEN` |
| Email | Gmail | (same Google credentials) |

**Safe by default:** any integration whose credentials are missing runs as a
**dry run** — the task is planned and shown to you with a "would text / would
schedule / would email…" note, but nothing is actually sent. Fill in the
credentials for a service to make it live. The status chips at the top of the
page show which integrations are live vs. dry-run.

## Setup

```bash
npm install
cp .env.example .env      # then fill in whichever credentials you have
npm start                 # http://localhost:3000
```

You can start with **no credentials at all** — the app runs, plans nothing
(the parser needs `ANTHROPIC_API_KEY`), and every executor dry-runs. Add
`ANTHROPIC_API_KEY` to get real plans; add the rest to actually send.

### Contacts

Edit `contacts.json`:

```json
[
  { "name": "Michaela Pearson", "phone": "+15550100123", "email": "michaela@example.com" },
  { "name": "Jared Olsen",      "phone": "+15550100456", "email": "jared@example.com" }
]
```

Names in prompts are matched case-insensitively by first or full name.

### Attachments

"…email him the marketing package **in this folder**" pulls files from
`sample-folder/` (override with `ATTACHMENTS_DIR`). The attachment phrase from
the prompt is matched against filenames, so `marketing package` finds
`Marketing_Package.pdf`. Drop your real files into that folder.

### Google credentials

Generate a refresh token once via the Google OAuth consent flow with scopes
`calendar.events` and `gmail.send`, then put the client id/secret/refresh token
in `.env`. See `.env.example` for the exact variable names.

## Project layout

```
server.js                 Express server + /api/parse and /api/execute
src/parser.js             Claude API → structured task plan (tool use)
src/orchestrator.js       Enrich tasks (contacts, attachments) + execute
src/contacts.js           Name → phone/email lookup
src/attachments.js        "this folder" file matching
src/executors/sms.js      Twilio
src/executors/calendar.js Google Calendar
src/executors/email.js    Gmail (MIME with attachments)
public/                   Single-page review-first web UI
contacts.json             Your contacts
sample-folder/            Default attachments folder
```

## API

- `POST /api/parse` — `{ prompt }` → `{ tasks: [...enriched], integrations }`
- `POST /api/execute` — `{ tasks: [...] }` → `{ results: [...] }`
- `GET /api/status` — which integrations are live

---

_The original Nebraska CRE Prospecting Agent brief now lives in
[`docs/Nebraska_CRE_Prospecting_Agent.md`](docs/Nebraska_CRE_Prospecting_Agent.md)._
