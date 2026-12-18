"""Review screen: a person checks each triaged email and approves or edits the draft.

Approving updates the Gmail draft and labels the email Triage/approved. It does not send.
"""
import base64
import json
from email.message import EmailMessage
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel

from .evaluate import latest_run
from .gmail import get_service, whoami
from .triage import ensure_labels

ROOT = Path(__file__).resolve().parents[2]
app = FastAPI(title="Inbox triage review")
service = get_service()
ME = whoami(service)
LABELS = ensure_labels(service)


@app.get("/")
def index():
    return FileResponse(ROOT / "static" / "index.html")


@app.get("/api/items")
def items():
    rows = [json.loads(l) for l in latest_run().read_text().splitlines()]
    # One Gmail call for every approved message, not one call per email.
    res = service.users().messages().list(userId="me", labelIds=[LABELS["Triage/approved"]], maxResults=500).execute()
    approved = {m["id"] for m in res.get("messages", [])}
    for r in rows:
        r["approved"] = r["gmail_id"] in approved
    order = {"high": 0, "medium": 1, "low": 2}
    rows.sort(key=lambda r: (r["approved"], order[r["urgency"]], r["received"]))
    return {"me": ME, "items": rows}


class Approval(BaseModel):
    text: str


@app.post("/api/approve/{gmail_id}")
def approve(gmail_id: str, body: Approval):
    rows = {r["gmail_id"]: r for r in (json.loads(l) for l in latest_run().read_text().splitlines())}
    r = rows.get(gmail_id)
    if not r:
        raise HTTPException(404, "Not in the latest run")
    reply = EmailMessage()
    reply["To"], reply["From"] = r["from"], ME
    reply["Subject"] = r["subject"] if r["subject"].lower().startswith("re:") else f"Re: {r['subject']}"
    reply["In-Reply-To"] = reply["References"] = r["message_id"]
    reply.set_content(body.text)
    raw = base64.urlsafe_b64encode(reply.as_bytes()).decode()
    service.users().drafts().update(
        userId="me", id=r["draft_id"], body={"message": {"raw": raw, "threadId": r["thread_id"]}}
    ).execute()
    service.users().messages().modify(
        userId="me", id=gmail_id, body={"addLabelIds": [LABELS["Triage/approved"]], "removeLabelIds": ["UNREAD"]}
    ).execute()
    return {"ok": True}
