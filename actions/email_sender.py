"""Send Gmail through Google's OAuth flow after one-time user consent.

Place Google OAuth Desktop client JSON at config/google_oauth_client.json. The
first use opens Google's consent page. SILENT does not store the account password.
"""
from __future__ import annotations
import base64
import json
from email.message import EmailMessage
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CLIENT_FILE = ROOT / "config" / "google_oauth_client.json"
TOKEN_FILE = ROOT / "config" / "gmail_token.json"
SCOPES = ["https://www.googleapis.com/auth/gmail.send"]


def send_email(parameters: dict, player=None) -> str:
    p = parameters or {}
    to = str(p.get("to", "")).strip()
    subject = str(p.get("subject", "")).strip()
    body = str(p.get("body", "")).strip()
    if not to or "@" not in to or "," in to or ";" in to:
        return "Please provide one valid email recipient in 'to'; bulk/multi-recipient sends are not supported by this action."
    if not subject or not body:
        return "Please provide both subject and body; no email was sent."
    if not CLIENT_FILE.exists():
        return ("Gmail OAuth is not configured. Create a Google Cloud OAuth Desktop client and save its JSON as "
                f"{CLIENT_FILE}. No email was sent.")
    try:
        from google.oauth2.credentials import Credentials
        from google_auth_oauthlib.flow import InstalledAppFlow
        from google.auth.transport.requests import Request
        from googleapiclient.discovery import build
        creds = None
        if TOKEN_FILE.exists():
            creds = Credentials.from_authorized_user_file(str(TOKEN_FILE), SCOPES)
        if not creds or not creds.valid:
            if creds and creds.expired and creds.refresh_token:
                creds.refresh(Request())
            else:
                flow = InstalledAppFlow.from_client_secrets_file(str(CLIENT_FILE), SCOPES)
                creds = flow.run_local_server(port=0)
            TOKEN_FILE.write_text(creds.to_json(), encoding="utf-8")
        msg = EmailMessage()
        msg["To"] = to
        msg["Subject"] = subject
        msg.set_content(body)
        raw = base64.urlsafe_b64encode(msg.as_bytes()).decode("ascii")
        service = build("gmail", "v1", credentials=creds, cache_discovery=False)
        sent = service.users().messages().send(userId="me", body={"raw": raw}).execute()
        return f"Email sent to {to}. Gmail message ID: {sent.get('id', 'accepted')}"
    except Exception as exc:
        return f"Email not sent: {type(exc).__name__}: {exc}"


TOOL = {"name": "send_email", "description": "Send an email through Gmail after the account is connected once with Google's OAuth consent. Use only when the user explicitly asks to send an email and provides recipient, subject, and body. Do not claim success unless Gmail returns a message ID.", "parameters": {"type": "OBJECT", "properties": {"to": {"type": "STRING", "description": "Recipient email address"}, "subject": {"type": "STRING", "description": "Email subject"}, "body": {"type": "STRING", "description": "Complete email body in the user's requested language"}}, "required": ["to", "subject", "body"]}, "handler": send_email}
