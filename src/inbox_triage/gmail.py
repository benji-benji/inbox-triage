"""Gmail access for the demo inbox. Never sends email."""
import os
from pathlib import Path

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build

ROOT = Path(__file__).resolve().parents[2]
SECRETS = ROOT / "secrets"

# modify: read, label and insert messages. compose: create drafts. No send scope.
SCOPES = [
    "https://www.googleapis.com/auth/gmail.modify",
    "https://www.googleapis.com/auth/gmail.compose",
]


def get_service():
    token_path = SECRETS / "token.json"
    creds = None
    if token_path.exists():
        creds = Credentials.from_authorized_user_file(str(token_path), SCOPES)
    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            flow = InstalledAppFlow.from_client_secrets_file(
                str(SECRETS / "credentials.json"), SCOPES
            )
            creds = flow.run_local_server(port=0, login_hint=os.environ.get("DEMO_GMAIL", ""))
        token_path.write_text(creds.to_json())
    return build("gmail", "v1", credentials=creds, cache_discovery=False)


def whoami(service) -> str:
    return service.users().getProfile(userId="me").execute()["emailAddress"]
