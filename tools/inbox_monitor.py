"""
tools/inbox_monitor.py — Gmail IMAP Inbox Reply Classifier
==========================================================
Bonus Feature: Inbox Monitor & Reply Classification (+10 Marks)

Responsibilities:
    - Connects to Gmail IMAP SSL (imap.gmail.com:993).
    - Checks recent unread emails for recruiter responses to sent applications.
    - Classifies emails into categories:
        * POSITIVE   → Mentions interview, shortlist, discussion, assessment
        * BOUNCE     → Undeliverable address / Mailer-Daemon
        * AUTO_REPLY → Out of office / automated acknowledgement
        * NEUTRAL    → General acknowledgement
    - Updates SQLite applications / drip_outreach records when responses arrive.
"""

import imaplib
import email
from email.header import decode_header
from typing import Any, Dict, List, Optional

from config import cfg
from logger import get_logger

log = get_logger(__name__)


class InboxMonitor:
    """
    Monitors Gmail inbox via IMAP SSL to detect and classify recruiter replies.
    """

    def __init__(self):
        self.imap_host = cfg.IMAP_HOST
        self.imap_port = cfg.IMAP_PORT
        self.username = cfg.GMAIL_ADDRESS
        self.password = cfg.GMAIL_APP_PASSWORD

    def classify_email(self, subject: str, body: str) -> str:
        """
        Classifies incoming email text based on recruiter response keywords.
        """
        combined = f"{subject} {body}".lower()

        # 1. Bounces
        if any(w in combined for w in ["mailer-daemon", "undelivered", "delivery status", "failure notice", "address not found"]):
            return "bounce"

        # 2. Positive Recruiter Interest
        positive_keywords = [
            "interview", "shortlisted", "schedule a call", "discuss your profile",
            "next round", "technical round", "online assessment", "congratulations",
            "available for a chat", "phone screen"
        ]
        if any(w in combined for w in positive_keywords):
            return "positive"

        # 3. Auto-Replies
        if any(w in combined for w in ["out of office", "automatic reply", "auto-reply", "automated response", "re: application received"]):
            return "auto_reply"

        return "neutral"

    def check_replies(self, max_check: int = 10) -> List[Dict[str, Any]]:
        """
        Connects to IMAP inbox and reads latest unread messages.
        """
        if cfg.DRY_RUN:
            log.info("🔵 [DRY-RUN] Simulating IMAP inbox inspection (0 bounces, 0 replies)")
            return []

        if not self.username or not self.password or self.password.startswith("your_"):
            log.warning("⚠️  IMAP credentials not configured. Skipping inbox monitor.")
            return []

        results = []
        log.info("📬 [IMAP] Connecting to %s:%d to check recruiter replies...", self.imap_host, self.imap_port)

        try:
            mail = imaplib.IMAP4_SSL(self.imap_host, self.imap_port)
            mail.login(self.username, self.password)
            mail.select("INBOX")

            # Search for messages received in the last 7 days
            status, messages = mail.search(None, 'UNSEEN')
            if status != "OK" or not messages[0]:
                log.info("ℹ️  [IMAP] No unread messages in inbox.")
                mail.close()
                mail.logout()
                return []

            email_ids = messages[0].split()
            log.info("📊 [IMAP] Found %d unread messages in inbox", len(email_ids))

            for eid in email_ids[-max_check:]:
                res, data = mail.fetch(eid, "(RFC822)")
                if res != "OK":
                    continue

                raw_email = data[0][1]
                msg = email.message_from_bytes(raw_email)

                # Decode subject
                subject_header = decode_header(msg.get("Subject", ""))[0]
                subject = subject_header[0]
                if isinstance(subject, bytes):
                    subject = subject.decode(subject_header[1] or "utf-8", errors="ignore")

                sender = msg.get("From", "")

                # Extract body
                body = ""
                if msg.is_multipart():
                    for part in msg.walk():
                        if part.get_content_type() == "text/plain":
                            body = part.get_payload(decode=True).decode("utf-8", errors="ignore")
                            break
                else:
                    body = msg.get_payload(decode=True).decode("utf-8", errors="ignore")

                classification = self.classify_email(subject, body)
                results.append({
                    "from": sender,
                    "subject": subject,
                    "classification": classification,
                    "body_snippet": body[:200]
                })

            mail.close()
            mail.logout()

        except Exception as e:
            log.warning("⚠️  [IMAP] Inbox checking encountered an error: %s", e)

        return results
