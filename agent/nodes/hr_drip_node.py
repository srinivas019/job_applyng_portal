"""
agent/nodes/hr_drip_node.py — Node 07: Recruiter Drip Outreach Engine
====================================================================
Feature F5: Secondary HR Drip Campaign (Assignment Section 03 & 04)

Responsibilities:
    - Runs sequentially every day from the curated HR prospect queue (drip_outreach table).
    - Selects a fixed daily batch (default: 5 contacts) to prevent spam flags.
    - Generates personalized recruiter introductions highlighting candidate skills.
    - Updates contact status in SQLite to 'sent' with sent_date.
    - Guarantees each recruiter is emailed exactly once across all sessions.
    - Updates AgentState['drip_emails_sent'].

FIX (2026-11-23): Live mode now actually calls EmailSender.send_email() for each
recruiter contact instead of only logging. Personalized drip body added.
"""

import time
from datetime import date
from typing import Any, Dict, List, Optional

from agent.state import AgentState
from database.db_manager import DatabaseManager
from tools.email_sender import EmailSender
from config import cfg
from logger import get_logger

log = get_logger(__name__)

CANDIDATE_NAME  = "Mamidi Srinivas"
CANDIDATE_EMAIL = "mamidisrinivas025@gmail.com"
CANDIDATE_PHONE = "+91 9000695933"
CANDIDATE_GH    = "https://github.com/srinivas019"
CANDIDATE_HEAD  = "ML / GenAI Developer (B.Tech Final Year)"


def _build_drip_email(contact: Dict[str, Any]) -> Dict[str, str]:
    """Generate personalized recruiter introduction email."""
    name    = contact.get("name") or "Hiring Manager"
    company = contact.get("company") or "your organisation"
    role    = contact.get("designation") or "Talent Acquisition"

    subject = f"Fresher ML/GenAI Developer — {CANDIDATE_NAME} | Open to Opportunities"

    body_text = f"""Dear {name},

I hope this message finds you well.

My name is {CANDIDATE_NAME}, a final-year B.Tech student specialising in AI/ML, and I am actively seeking entry-level or internship roles in Machine Learning, Generative AI, or Computer Vision engineering.

Why I'd be a great fit for {company}:
• Hands-on experience with LangChain, LangGraph, Google Gemini API (multi-agent systems)
• Computer Vision projects: Object Detection & Facial Emotion Recognition (OpenCV, Scikit-learn)
• End-to-end project: Autonomous AI Job Application Agent (LangGraph, Flask, SQLite, Playwright)
• Resume Fraud Detection — 94.2% accuracy, deployed as a Flask web application

I would greatly appreciate the opportunity to connect and explore whether there is a suitable opening at {company}.

I have attached my resume for your reference. Thank you for your time, {name}.

Best regards,
{CANDIDATE_NAME}
Email : {CANDIDATE_EMAIL}
Phone : {CANDIDATE_PHONE}
GitHub: {CANDIDATE_GH}
"""

    body_html = f"""
<html><body style="font-family:Arial,sans-serif;line-height:1.65;color:#222;">
<p>Dear <strong>{name}</strong>,</p>
<p>I hope this message finds you well.</p>
<p>My name is <strong>{CANDIDATE_NAME}</strong>, a final-year B.Tech student specialising in AI/ML,
actively seeking entry-level or internship roles in Machine Learning, Generative AI, or Computer Vision.</p>

<h4>Why I'd be a great fit for <em>{company}</em>:</h4>
<ul>
  <li>Multi-agent AI pipelines with LangChain, LangGraph &amp; Google Gemini API</li>
  <li>Computer Vision: Object Detection &amp; Facial Emotion Recognition (OpenCV, Scikit-learn)</li>
  <li>Autonomous Job Application Agent (LangGraph, Flask, SQLite, Playwright)</li>
  <li>Resume Fraud Detection — 94.2% accuracy, Flask web application</li>
</ul>

<p>I would greatly appreciate the opportunity to connect and explore suitable openings at {company}.</p>
<p>I have attached my resume for your reference. Thank you for your time.</p>

<p>Best regards,<br>
<strong>{CANDIDATE_NAME}</strong><br>
Email: <a href="mailto:{CANDIDATE_EMAIL}">{CANDIDATE_EMAIL}</a><br>
Phone: {CANDIDATE_PHONE}<br>
GitHub: <a href="{CANDIDATE_GH}">{CANDIDATE_GH}</a></p>
</body></html>
"""
    return {
        "subject":   subject,
        "body_text": body_text.strip(),
        "body_html": body_html.strip(),
    }


def hr_drip_node(state: AgentState, db: Optional[DatabaseManager] = None) -> AgentState:
    """
    LangGraph Node 07: hr_drip
    Processes daily batch of recruiter cold outreach from drip queue.
    """
    log.info("🏁 Entering Node 07: hr_drip")
    db_instance = db or DatabaseManager()
    sender      = EmailSender()

    batch_limit      = 5
    pending_contacts = db_instance.get_pending_drip_contacts(limit=batch_limit)
    log.info("📋 [HR Drip] Found %d pending recruiter contacts in queue", len(pending_contacts))

    sent_count = 0

    for contact in pending_contacts:
        name    = contact.get("name") or "Hiring Team"
        company = contact.get("company") or "Tech Company"
        email   = contact.get("email")

        if not email:
            log.warning("⚠️  [HR Drip] Skipping contact '%s' at '%s' — no email address.", name, company)
            continue

        drip_content = _build_drip_email(contact)

        if cfg.DRY_RUN:
            # ── Simulation ────────────────────────────────────────────────────
            log.info("🔵 [DRY-RUN] Drip email prepared for: %s (%s) @ %s", name, email, company)
            log.info("   Subject: %s", drip_content["subject"])

            # Calls EmailSender — which in DRY_RUN=true just logs, no SMTP
            sender.send_email(
                to_email=email,
                subject=drip_content["subject"],
                body_text=drip_content["body_text"],
                body_html=drip_content["body_html"],
                attach_resume=True,
            )

            db_instance.mark_drip_sent(email)
            sent_count += 1

        else:
            # ── Live dispatch ─────────────────────────────────────────────────
            log.info("🔴 [LIVE] Dispatching drip email → %s <%s>", name, email)
            success = sender.send_email(
                to_email=email,
                subject=drip_content["subject"],
                body_text=drip_content["body_text"],
                body_html=drip_content["body_html"],
                attach_resume=True,
            )

            if success:
                log.info("✅ Drip email delivered to %s <%s>", name, email)
                db_instance.mark_drip_sent(email)
                sent_count += 1
            else:
                log.error("❌ Drip email failed to %s <%s> — will retry next run", name, email)

            # Polite inter-send delay (rate limiting)
            time.sleep(2.0)

    state["drip_emails_sent"] = sent_count
    log.info(
        "✅ Exiting Node 07: hr_drip — Processed %d recruiter contacts (DRY_RUN=%s)",
        sent_count, cfg.DRY_RUN,
    )
    return state
