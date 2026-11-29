"""
tools/email_sender.py — Gmail SMTP SSL Email Dispatcher with PDF Attachment
============================================================================
Feature F5: Cold Email System (Assignment Section 03 & 04)

Responsibilities:
    - Connects securely to Gmail SMTP SSL (smtp.gmail.com:465).
    - Authenticates using App Password from environment (.env).
    - Builds MIME Multipart messages with:
        * Plain text & HTML dual-part body
        * Candidate resume PDF attachment (data/resumes/resume.pdf)
    - Enforces DRY-RUN safety mode (logs transmission details without actual delivery).
    - Enforces 15-30 second delay between consecutive sends to respect Gmail rate limits.
"""

import time
import smtplib
from pathlib import Path
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from email.mime.application import MIMEApplication
from typing import Optional

from config import cfg
from logger import get_logger

log = get_logger(__name__)


class EmailSender:
    """
    Handles secure email dispatch with resume PDF attachments via Gmail SMTP.
    """

    def __init__(self):
        self.smtp_host = cfg.SMTP_HOST
        self.smtp_port = cfg.SMTP_PORT
        self.username = cfg.GMAIL_ADDRESS
        self.password = cfg.GMAIL_APP_PASSWORD
        self.resume_path = cfg.RESUME_PATH

    def send_email(
        self,
        to_email: str,
        subject: str,
        body_text: str,
        body_html: Optional[str] = None,
        attach_resume: bool = True,
    ) -> bool:
        """
        Sends an email with optional resume PDF attachment.

        Args:
            to_email: Recipient address
            subject: Email subject line
            body_text: Plain-text fallback body
            body_html: Rich HTML body (optional)
            attach_resume: Whether to attach data/resumes/resume.pdf

        Returns:
            True on successful dispatch (or successful dry-run simulation), False on error.
        """
        # 1. Safety Check: Dry-Run Mode
        if cfg.DRY_RUN:
            log.info("🔵 [DRY-RUN] Simulating email transmission to: %s", to_email)
            log.info("   Subject: %s", subject)
            log.info("   Resume Attached: %s (%s)", attach_resume, self.resume_path.name)
            time.sleep(1.0)
            return True

        # 2. Live Validation: Credentials check
        if not self.username or not self.password or self.password.startswith("your_"):
            log.error("❌ Gmail credentials not configured in .env. Cannot dispatch live email.")
            return False

        log.info("🔴 [LIVE] Connecting to Gmail SMTP SSL (%s:%d)...", self.smtp_host, self.smtp_port)

        try:
            # Build MIME Multipart message
            msg = MIMEMultipart("mixed")
            msg["From"] = f"Mamidi Srinivas <{self.username}>"
            msg["To"] = to_email
            msg["Subject"] = subject

            # Body alternative container
            alt_container = MIMEMultipart("alternative")
            alt_container.attach(MIMEText(body_text, "plain", "utf-8"))
            if body_html:
                alt_container.attach(MIMEText(body_html, "html", "utf-8"))
            msg.attach(alt_container)

            # Attach Resume PDF
            if attach_resume and self.resume_path.exists():
                try:
                    pdf_data = self.resume_path.read_bytes()
                    part = MIMEApplication(pdf_data, _subtype="pdf")
                    part.add_header(
                        "Content-Disposition",
                        "attachment",
                        filename="Mamidi_Srinivas_ML_Resume.pdf"
                    )
                    msg.attach(part)
                    log.debug("📎 Attached resume PDF (%d bytes)", len(pdf_data))
                except Exception as attach_err:
                    log.warning("⚠️  Could not attach resume: %s", attach_err)

            # Dispatch via SSL
            with smtplib.SMTP_SSL(self.smtp_host, self.smtp_port, timeout=20) as server:
                server.login(self.username, self.password)
                server.send_message(msg)

            log.info("✅ [SMTP] Email successfully delivered to: %s", to_email)

            # Enforce 15-30 second rate limit spacing between sends
            log.info("⏳ Pausing 15 seconds to respect Gmail rate limit policies...")
            time.sleep(15.0)
            return True

        except smtplib.SMTPAuthenticationError as auth_err:
            log.error("❌ [SMTP] Authentication failed: %s — Check your Gmail App Password.", auth_err)
            return False
        except Exception as e:
            log.error("❌ [SMTP] Failed to send email to %s: %s", to_email, e)
            return False
