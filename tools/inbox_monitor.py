import email
import imaplib
from typing import Dict
from config import Config


def check_inbox_replies(max_check: int = 15) -> Dict[str, int]:
    """Read recent Gmail inbox messages via IMAP and classify recruiter replies[cite: 6, 8]."""
    counts = {"positive": 0, "bounce": 0, "auto-reply": 0}
    if max_check <= 0 or not Config.GMAIL_USER or not Config.GMAIL_APP_PASSWORD or "your_email" in Config.GMAIL_USER:
        return counts

    try:
        with imaplib.IMAP4_SSL("imap.gmail.com", 993, timeout=20) as mail:
            mail.login(Config.GMAIL_USER, Config.GMAIL_APP_PASSWORD)
            status, _ = mail.select("INBOX", readonly=True)
            if status != "OK":
                return counts

            status, data = mail.search(None, "UNSEEN")
            if status != "OK" or not data or not data[0]:
                return counts

            for num in data[0].split()[-max_check:]:
                status, msg_data = mail.fetch(num, "(BODY.PEEK[HEADER.FIELDS (FROM SUBJECT)])")
                if status != "OK" or not msg_data or not isinstance(msg_data[0], tuple):
                    continue
                parsed = email.message_from_bytes(msg_data[0][1])
                sender = (parsed.get("From") or "").lower()
                subject = (parsed.get("Subject") or "").lower()

                if "mailer-daemon" in sender or "delivery status" in subject or "undeliverable" in subject:
                    counts["bounce"] += 1
                elif any(k in subject for k in ("out of office", "automatic reply", "auto-reply", "received your application")):
                    counts["auto-reply"] += 1
                elif any(k in subject for k in ("interview", "shortlisted", "opportunity", "schedule", "call", "assessment")):
                    counts["positive"] += 1
    except Exception as exc:
        print(f"[IMAP Monitor] Warning: {exc}")

    return counts
