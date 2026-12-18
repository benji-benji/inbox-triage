# Inbox triage

An agent that reads a customer inbox, sorts each email by type and urgency, and drafts a reply. A person checks each draft and approves it. Nothing is sent automatically.

**Demo:** [ben-bethell.com/builds/inbox-triage](https://ben-bethell.com/builds/inbox-triage/), a saved run on 30 made-up broadband customer emails.

![Review screen](https://ben-bethell.com/builds/images/inbox-triage.jpg)

## What it does

For each unread email it records:

- **category:** connection fault, slow speeds, billing, moving home, cancellation, installation, complaint or other
- **urgency:** high, medium or low, using the rules in [`prompts/triage.md`](prompts/triage.md)
- a one-line summary, the account reference, any missing details to ask for, and whether a person needs to handle it
- a draft reply, saved as a threaded draft in Gmail

The review screen lists emails by urgency. Approving a draft labels it `Triage/approved` in Gmail and leaves it in drafts.

## Safety

- The code never calls Gmail's send methods. It only reads, labels, inserts test emails and creates or updates drafts.
- Test emails are added with `messages.insert`, so nothing goes through mail servers.
- The prompt tells it never to promise refunds, credits or engineer dates.

## How it works

| File | Job |
|---|---|
| `seed.py` | Puts the test emails from `data/emails.json` into the demo inbox |
| `triage.py` | Reads unread emails, calls Claude, applies labels, saves drafts, logs the run to `runs/` |
| `evaluate.py` | Scores the latest run against the answer key in `data/emails.json` |
| `app.py`, `static/` | Review screen (FastAPI) |
| `export_static.py` | Builds the static demo page from the latest run |

Claude is called through Claude Code in headless mode (`claude -p --json-schema`), so each answer is checked against the `Triage` schema in `triage.py`.

## Results

30 test emails, written and labelled by a separate model (Gemini):

| Measure | Result |
|---|---|
| Category correct | 30 / 30 |
| Time per email | about 19 seconds |

## Run it

Needs Python 3.12+, [uv](https://docs.astral.sh/uv/), Claude Code signed in, and a Google Cloud OAuth client for a test Gmail account saved as `secrets/credentials.json`.

```bash
uv sync
DEMO_GMAIL=you@example.com uv run python -m inbox_triage.seed
uv run python -m inbox_triage.triage
uv run python -m inbox_triage.evaluate
uv run uvicorn inbox_triage.app:app --port 8765
```
