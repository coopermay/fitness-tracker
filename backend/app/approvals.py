"""Approving new logins by email.

A login with the right username and password starts out pending. The owner
gets an email with a link; it opens a page with Approve and Deny (the
frontend's ApprovePage, using the /auth/approvals endpoints). Only approved
devices can use the app.

Email goes through Gmail with an App Password (GMAIL_ADDRESS,
GMAIL_APP_PASSWORD; APPROVAL_EMAIL_TO defaults to GMAIL_ADDRESS). Without them,
in local development or before they're set up, the email is printed to the
server log instead, link included.
"""

import os
import smtplib
from datetime import timedelta
from email.message import EmailMessage

# How long the emailed link works.
APPROVAL_LINK_LIFETIME = timedelta(minutes=15)
# Logins with the right password that may send an email per hour, per account,
# so bots that find the login page can't flood the owner's inbox. Per account,
# so filling the blank owner login's allowance doesn't block Mom.
MAX_APPROVAL_EMAILS_PER_HOUR = 5

# Checked in order; the first match wins (e.g. Chrome's user agent also says "Safari").
DEVICES = [("iPhone", "iPhone"), ("iPad", "iPad"), ("Android", "Android phone"),
           ("Macintosh", "Mac"), ("Windows", "Windows PC"), ("Linux", "Linux computer")]
BROWSERS = [("EdgiOS", "Edge"), ("Edg/", "Edge"), ("CriOS", "Chrome"), ("FxiOS", "Firefox"),
            ("Firefox/", "Firefox"), ("GSA/", "Google app"), ("Chrome/", "Chrome"), ("Safari/", "Safari")]


def describe_device(user_agent: str | None) -> str:
    """A rough, readable name like "iPhone, Safari" from the browser's User-Agent."""
    user_agent = user_agent or ""
    device = next((name for key, name in DEVICES if key in user_agent), "Unknown device")
    browser = next((name for key, name in BROWSERS if key in user_agent), None)
    return f"{device}, {browser}" if browser else device


def app_url() -> str:
    """The app's public address, for the link. Configured, never taken from the request:
    a forged Host header could otherwise point the link at someone else's site."""
    return os.environ.get("APP_URL", "http://localhost:5173").rstrip("/")


def approval_email(username: str, device: str, ip_address: str | None, approval_token: str) -> EmailMessage:
    who = username or "you (blank username)"
    message = EmailMessage()
    message["Subject"] = f"Lift Tracker: approve a login for {who}?"
    message.set_content(
        f"Someone logged in to Lift Tracker as {who}.\n"
        f"\n"
        f"Device: {device}\n"
        f"IP address: {ip_address or 'unknown'}\n"
        f"\n"
        f"Open this link within {int(APPROVAL_LINK_LIFETIME.total_seconds() // 60)} minutes "
        f"to approve or deny it:\n"
        f"{app_url()}/approve/{approval_token}\n"
        f"\n"
        f"If you don't know who this is, tap Deny, or ignore this email and the link expires.\n"
    )
    return message


def send_email(message: EmailMessage) -> None:
    address = os.environ.get("GMAIL_ADDRESS")
    password = os.environ.get("GMAIL_APP_PASSWORD")
    if not (address and password):
        # The decoded text: str(message) would wrap long lines with "=", breaking the link.
        print(
            f"Approval email NOT sent (GMAIL_APP_PASSWORD isn't set):\n"
            f"Subject: {message['Subject']}\n\n{message.get_content()}",
            flush=True,
        )
        return
    message["From"] = address
    message["To"] = os.environ.get("APPROVAL_EMAIL_TO") or address
    with smtplib.SMTP_SSL("smtp.gmail.com", 465, timeout=15) as smtp:
        smtp.login(address, password)
        smtp.send_message(message)


def send_approval_email(username: str, device: str, ip_address: str | None, approval_token: str) -> None:
    # Looks send_email up at call time, so tests can replace it.
    send_email(approval_email(username, device, ip_address, approval_token))
