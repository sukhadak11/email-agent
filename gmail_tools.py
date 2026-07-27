"""Thin wrapper around the Gmail API: auth, fetch unread mail, send replies.

Uses the official google-api-python-client rather than a heavier toolkit so
it's easy to see exactly what's happening. Requires a Google Cloud OAuth
"Desktop app" client (email-agent.json) — see README.md for setup.
"""

import base64
import os
from email.mime.text import MIMEText

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build

SCOPES = ["https://www.googleapis.com/auth/gmail.modify"]
TOKEN_PATH = os.getenv("GMAIL_TOKEN_PATH", "token.json")
CREDENTIALS_PATH = os.getenv("GMAIL_CREDENTIALS_PATH", "Credentials.json")


def get_gmail_service():
    """Authenticate and return a Gmail API service object.

    First run opens a browser for OAuth consent and caches the resulting
    token in token.json so subsequent runs are silent.
    """
    creds = None
    if os.path.exists(TOKEN_PATH):
        creds = Credentials.from_authorized_user_file(TOKEN_PATH, SCOPES)

    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            flow = InstalledAppFlow.from_client_secrets_file(CREDENTIALS_PATH, SCOPES)
            creds = flow.run_local_server(port=0)
        with open(TOKEN_PATH, "w") as f:
            f.write(creds.to_json())

    return build("gmail", "v1", credentials=creds)


def _header(headers: list[dict], name: str) -> str:
    for h in headers:
        if h["name"].lower() == name.lower():
            return h["value"]
    return ""


def _extract_body(payload: dict) -> str:
    """Pull the plain-text body out of a Gmail message payload."""
    if payload.get("mimeType") == "text/plain" and "data" in payload.get("body", {}):
        return base64.urlsafe_b64decode(payload["body"]["data"]).decode("utf-8", errors="replace")

    for part in payload.get("parts", []) or []:
        text = _extract_body(part)
        if text:
            return text
    return ""


def fetch_unread_emails(service, max_results: int = 10) -> list[dict]:
    """Return unread inbox emails as simple dicts: id, thread_id, sender, subject, body."""
    resp = service.users().messages().list(
        userId="me", labelIds=["INBOX", "UNREAD"], maxResults=max_results
    ).execute()

    emails = []
    for msg_ref in resp.get("messages", []):
        msg = service.users().messages().get(
            userId="me", id=msg_ref["id"], format="full"
        ).execute()
        headers = msg["payload"]["headers"]
        emails.append({
            "id": msg["id"],
            "thread_id": msg["threadId"],
            "sender": _header(headers, "From"),
            "subject": _header(headers, "Subject"),
            "body": _extract_body(msg["payload"]) or msg.get("snippet", ""),
        })
    return emails


def mark_as_read(service, message_id: str) -> None:
    service.users().messages().modify(
        userId="me", id=message_id, body={"removeLabelIds": ["UNREAD"]}
    ).execute()


def send_reply(service, to: str, subject: str, body: str, thread_id: str) -> None:
    """Send a reply in the same Gmail thread as the original message."""
    if not subject.lower().startswith("re:"):
        subject = f"Re: {subject}"

    message = MIMEText(body)
    message["to"] = to
    message["subject"] = subject
    raw = base64.urlsafe_b64encode(message.as_bytes()).decode("utf-8")

    service.users().messages().send(
        userId="me", body={"raw": raw, "threadId": thread_id}
    ).execute()
