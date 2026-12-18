"""Turn the synthetic dataset into Gmail messages and back."""
import base64
import json
from email.message import EmailMessage
from email.utils import format_datetime, parsedate_to_datetime
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "data" / "emails.json"
DEMO_DOMAIN = "inbox-triage.demo"


def load_dataset(path: Path = DATA) -> list[dict]:
    return json.loads(path.read_text())


def demo_message_id(item_id) -> str:
    return f"<demo-{item_id}@{DEMO_DOMAIN}>"


def to_raw(item: dict, to_addr: str) -> str:
    msg = EmailMessage()
    msg["From"] = f'{item["from_name"]} <{item["from_email"]}>'
    msg["To"] = to_addr
    msg["Subject"] = item["subject"]
    msg["Date"] = format_datetime(datetime.fromisoformat(item["received_at"]).astimezone())
    msg["Message-ID"] = demo_message_id(item["id"])
    msg.set_content(item["body"])
    return base64.urlsafe_b64encode(msg.as_bytes()).decode()


def header(msg: dict, name: str) -> str:
    for h in msg["payload"].get("headers", []):
        if h["name"].lower() == name.lower():
            return h["value"]
    return ""


def body_text(payload: dict) -> str:
    """Plain-text body of a Gmail message payload."""
    if payload.get("mimeType") == "text/plain" and payload.get("body", {}).get("data"):
        return base64.urlsafe_b64decode(payload["body"]["data"]).decode(errors="replace")
    for part in payload.get("parts", []) or []:
        text = body_text(part)
        if text:
            return text
    return ""


def received(msg: dict) -> str:
    try:
        return parsedate_to_datetime(header(msg, "Date")).isoformat()
    except Exception:
        return ""
