"""Triage the demo inbox: label, prioritise and draft replies for a person to approve.

Never sends email. Every reply is left as a Gmail draft.
"""
import base64
import json
import time
from datetime import datetime
from email.message import EmailMessage
from enum import Enum
from pathlib import Path

import os
import subprocess
from pydantic import BaseModel, Field

from .emails import body_text, header, received
from .gmail import get_service, whoami

ROOT = Path(__file__).resolve().parents[2]
RUNS = ROOT / "runs"
PROMPT = (ROOT / "prompts" / "triage.md").read_text()


class Category(str, Enum):
    connection_fault = "connection_fault"
    slow_speeds = "slow_speeds"
    billing = "billing"
    moving_home = "moving_home"
    cancellation = "cancellation"
    installation = "installation"
    complaint = "complaint"
    other = "other"


class Urgency(str, Enum):
    high = "high"
    medium = "medium"
    low = "low"


class Triage(BaseModel):
    category: Category
    urgency: Urgency
    summary: str = Field(description="One sentence a busy colleague can read in five seconds")
    account_ref: str | None = Field(description="Account or order reference if the email gives one")
    missing_info: list[str] = Field(description="What we need to ask the customer for, if anything")
    needs_human: bool = Field(description="True if a person must decide before anything is promised")
    reason: str = Field(description="Why this category and urgency, in one sentence")
    draft_reply: str = Field(description="Reply for a person to check, in plain British English, signed 'The support team'")


LABELS = {f"Triage/{c.value}" for c in Category} | {f"Urgency/{u.value}" for u in Urgency} | {"Triage/approved"}


def ensure_labels(service) -> dict[str, str]:
    existing = {l["name"]: l["id"] for l in service.users().labels().list(userId="me").execute()["labels"]}
    for name in sorted(LABELS - existing.keys()):
        created = service.users().labels().create(userId="me", body={"name": name}).execute()
        existing[name] = created["id"]
    return existing


def classify(sender: str, subject: str, body: str) -> Triage:
    """One model call through Claude Code in headless mode, with the answer held to the Triage schema."""
    schema = Triage.model_json_schema()
    # Run as a plain terminal would: Claude Code's own sign-in, no inherited session settings.
    env = {k: os.environ[k] for k in ("HOME", "PATH", "USER", "LANG") if k in os.environ}
    proc = subprocess.run(
        [
            "claude", "-p", f"From: {sender}\nSubject: {subject}\n\n{body}",
            "--system-prompt", PROMPT,
            "--json-schema", json.dumps(schema),
            "--output-format", "json",
            "--tools", "",
            "--no-session-persistence",
        ],
        capture_output=True, text=True, env=env, timeout=300,
    )
    out = json.loads(proc.stdout or "{}")
    if out.get("is_error") or not out.get("structured_output"):
        raise RuntimeError(f"Claude Code returned no triage: {out.get('result') or proc.stderr[:300]}")
    return Triage.model_validate(out["structured_output"])


def create_draft(service, msg: dict, me: str, text: str) -> str:
    reply = EmailMessage()
    reply["To"] = header(msg, "From")
    reply["From"] = me
    subject = header(msg, "Subject")
    reply["Subject"] = subject if subject.lower().startswith("re:") else f"Re: {subject}"
    reply["In-Reply-To"] = header(msg, "Message-ID")
    reply["References"] = header(msg, "Message-ID")
    reply.set_content(text)
    raw = base64.urlsafe_b64encode(reply.as_bytes()).decode()
    draft = service.users().drafts().create(
        userId="me", body={"message": {"raw": raw, "threadId": msg["threadId"]}}
    ).execute()
    return draft["id"]


def main(limit: int = 100):
    service = get_service()
    me = whoami(service)
    labels = ensure_labels(service)

    listed = service.users().messages().list(
        userId="me", q="in:inbox is:unread -label:Triage-approved", maxResults=limit
    ).execute().get("messages", [])
    RUNS.mkdir(exist_ok=True)
    out = RUNS / f"{datetime.now():%Y%m%d-%H%M%S}.jsonl"
    print(f"{me}: {len(listed)} unread to triage -> {out.name}")

    with out.open("w") as f:
        for ref in listed:
            msg = service.users().messages().get(userId="me", id=ref["id"], format="full").execute()
            label_names = {n for n, i in labels.items() if i in msg.get("labelIds", [])}
            if any(n.startswith("Triage/") for n in label_names):
                continue  # already triaged
            sender, subject, body = header(msg, "From"), header(msg, "Subject"), body_text(msg["payload"])
            start = time.perf_counter()
            t = classify(sender, subject, body)
            seconds = round(time.perf_counter() - start, 1)
            draft_id = create_draft(service, msg, me, t.draft_reply)
            service.users().messages().modify(
                userId="me", id=msg["id"],
                body={"addLabelIds": [labels[f"Triage/{t.category.value}"], labels[f"Urgency/{t.urgency.value}"]]},
            ).execute()
            row = {
                "gmail_id": msg["id"], "thread_id": msg["threadId"], "draft_id": draft_id,
                "message_id": header(msg, "Message-ID"), "from": sender, "subject": subject,
                "received": received(msg), "body": body, "seconds": seconds,
                **json.loads(t.model_dump_json()),
            }
            f.write(json.dumps(row) + "\n")
            print(f"  [{t.urgency.value:6}] {t.category.value:16} {subject[:50]}")


if __name__ == "__main__":
    main()
