"""
agent/nodes/email_node.py — Node 06: Personalized Cold Email Outreach
=====================================================================
Feature F5: HR Email Discovery and Cold Email System (Assignment Section 03 & 04)

Responsibilities:
    - Identifies listings routed for cold email outreach.
    - Generates highly personalized, job-specific email content.
    - Attaches candidate's resume PDF (data/resumes/resume.pdf).
    - Enforces DRY-RUN safety protection (simulates email without sending).
    - In LIVE mode, dispatches via Gmail SMTP SSL (port 465) using tools/email_sender.py.
    - Updates AgentState['emails_sent'] and AgentState['total_emailed'].

FIX (2026-11-23): Live mode now actually calls EmailSender.send_email() instead of
only logging.  Resume attachment, HTML body, and proper to_email inference added.
"""

import time
import json
from pathlib import Path
from datetime import date
from typing import Any, Dict, List, Optional

from agent.state import AgentState
from database.db_manager import DatabaseManager
from tools.email_sender import EmailSender
from config import cfg
from logger import get_logger

log = get_logger(__name__)


# ── Candidate HR contact email guesser ───────────────────────────────────────
# Attempts a reasonable guess at a company careers email.
# In production you would source these from hr_contacts.csv instead.

def _guess_hr_email(job: Dict[str, Any]) -> str:
    """Infer a careers/hr email from job data or company name."""
    # Use hr_email field if present (populated from hr_contacts.csv)
    if job.get("hr_email"):
        return job["hr_email"]
    company = job.get("company", "company").lower()
    # Strip punctuation / spaces for domain slug
    slug = "".join(c for c in company if c.isalnum())
    return f"careers@{slug}.com"


# ── Email body generator ──────────────────────────────────────────────────────

class ColdEmailGenerator:
    """
    Generates tailored, conversational cold emails grounded in candidate's resume.
    """

    def __init__(self, profile_path: Optional[Path] = None):
        self.profile = self._load_profile(profile_path or cfg.PROFILE_PATH)

    def _load_profile(self, path: Path) -> Dict[str, Any]:
        if path.exists():
            try:
                with open(path, encoding="utf-8") as f:
                    return json.load(f)
            except Exception:
                pass
        return {}

    def generate_email(self, job: Dict[str, Any]) -> Dict[str, str]:
        """
        Creates a custom email subject + plain-text body + HTML body
        tailored to the job opening.
        """
        personal        = self.profile.get("personal", {})
        candidate_name  = personal.get("name", "Mamidi Srinivas")
        candidate_email = personal.get("email", "mamidisrinivas025@gmail.com")
        candidate_phone = personal.get("phone", "+91 9000695933")
        candidate_gh    = personal.get("github", "https://github.com/srinivas019")
        headline        = personal.get("headline", "ML / GenAI Developer")

        job_title = job.get("job_title", "Machine Learning Engineer")
        company   = job.get("company", "Hiring Team")
        portal    = job.get("portal", "")

        subject = f"Application: {job_title} — {candidate_name} | ML/GenAI Developer"

        # ── Plain-text body ───────────────────────────────────────────────────
        body_text = f"""Dear Hiring Team at {company},

I hope this email finds you well.

I am writing to express my strong interest in the **{job_title}** role at {company}. As a {headline} with hands-on experience in Computer Vision and Generative AI, my background directly aligns with your requirements.

Key Highlights:
• Object Detection & Facial Emotion Detection (Python, OpenCV, Scikit-learn)
• Multi-Agent AI Pipelines with LangChain, LangGraph & Google Gemini API
• Resume Fraud Detection System — 94.2% accuracy (Flask + ML)
• Autonomous Job Application Agent (this very system — LangGraph, SQLite, Playwright)

I have attached my resume for your review. I would love to discuss how I can contribute to {company}'s AI engineering team.

Thank you for your time.

Best regards,
{candidate_name}
Email : {candidate_email}
Phone : {candidate_phone}
GitHub: {candidate_gh}
Portal: {portal}
"""

        # ── HTML body ─────────────────────────────────────────────────────────
        body_html = f"""
<html><body style="font-family:Arial,sans-serif;line-height:1.65;color:#222;">
<p>Dear Hiring Team at <strong>{company}</strong>,</p>
<p>I hope this email finds you well.</p>
<p>I am writing to express my strong interest in the <strong>{job_title}</strong> role at {company}.
As a <em>{headline}</em> with hands-on experience in Computer Vision and Generative AI,
my background directly aligns with your requirements.</p>

<h4 style="margin-bottom:6px;">Key Highlights:</h4>
<ul>
  <li>Object Detection &amp; Facial Emotion Detection (Python, OpenCV, Scikit-learn)</li>
  <li>Multi-Agent AI Pipelines with LangChain, LangGraph &amp; Google Gemini API</li>
  <li>Resume Fraud Detection System — 94.2% accuracy (Flask + ML)</li>
  <li>Autonomous Job Application Agent (LangGraph, SQLite, Playwright)</li>
</ul>

<p>I have attached my resume for your review. I would love to discuss how I can contribute to
<strong>{company}</strong>'s AI engineering team.</p>

<p>Thank you for your time.</p>
<p>Best regards,<br>
<strong>{candidate_name}</strong><br>
Email: <a href="mailto:{candidate_email}">{candidate_email}</a><br>
Phone: {candidate_phone}<br>
GitHub: <a href="{candidate_gh}">{candidate_gh}</a></p>
</body></html>
"""
        return {
            "subject":   subject,
            "body_text": body_text.strip(),
            "body_html": body_html.strip(),
        }


# ── LangGraph Node ────────────────────────────────────────────────────────────

def email_node(state: AgentState, db: Optional[DatabaseManager] = None) -> AgentState:
    """
    LangGraph Node 06: email
    Generates personalized cold emails and dispatches them (DRY-RUN or LIVE).
    """
    log.info("🏁 Entering Node 06: email")
    db_instance = db or DatabaseManager()
    generator   = ColdEmailGenerator()
    sender      = EmailSender()

    # Jobs that passed scoring but weren't applied via portal form
    scored_jobs    = state.get("scored_jobs", [])
    applied_hashes = {
        r.get("job_hash")
        for r in state.get("application_results", [])
        if r.get("status") == "applied"
    }

    email_candidates = [
        j for j in scored_jobs
        if j.get("job_hash") not in applied_hashes
        and j.get("relevance_score", 0) >= cfg.SCORE_THRESHOLD
    ]

    emails_dispatched: List[Dict[str, Any]] = []
    max_emails = getattr(cfg, "MAX_EMAILS_PER_RUN", 10)

    for job in email_candidates[:max_emails]:
        title    = job.get("job_title", "")
        company  = job.get("company", "")
        job_hash = job.get("job_hash", "")
        to_email = _guess_hr_email(job)

        email_content = generator.generate_email(job)

        if cfg.DRY_RUN:
            # ── Simulation mode ───────────────────────────────────────────────
            log.info("🔵 [DRY-RUN] Cold email prepared for: %s @ %s", title, company)
            log.info("   To      : %s", to_email)
            log.info("   Subject : %s", email_content["subject"])
            log.info("   Resume  : %s", cfg.RESUME_PATH.name if cfg.RESUME_PATH.exists() else "resume.pdf (not found)")

            # Call EmailSender in dry-run — it logs but doesn't connect SMTP
            sender.send_email(
                to_email=to_email,
                subject=email_content["subject"],
                body_text=email_content["body_text"],
                body_html=email_content["body_html"],
                attach_resume=True,
            )

            record = {
                "job_hash":  job_hash,
                "company":   company,
                "job_title": title,
                "recipient": to_email,
                "subject":   email_content["subject"],
                "status":    "email_sent (simulated)",
                "date":      date.today().isoformat(),
            }
            emails_dispatched.append(record)
            db_instance.update_job_status(
                job_hash, status="email_sent",
                notes="DRY-RUN: simulated cold email (no SMTP connection)"
            )

        else:
            # ── Live dispatch mode ────────────────────────────────────────────
            log.info("🔴 [LIVE] Dispatching cold email → %s @ %s (%s)", title, company, to_email)
            success = sender.send_email(
                to_email=to_email,
                subject=email_content["subject"],
                body_text=email_content["body_text"],
                body_html=email_content["body_html"],
                attach_resume=True,
            )

            if success:
                status_str = "email_sent"
                notes      = f"Live email dispatched via Gmail SMTP to {to_email}"
                log.info("✅ Cold email delivered to %s for %s @ %s", to_email, title, company)
            else:
                status_str = "email_failed"
                notes      = f"SMTP dispatch failed to {to_email} — check Gmail App Password"
                log.error("❌ Email delivery failed to %s for %s @ %s", to_email, title, company)

            record = {
                "job_hash":  job_hash,
                "company":   company,
                "job_title": title,
                "recipient": to_email,
                "subject":   email_content["subject"],
                "status":    status_str,
                "date":      date.today().isoformat(),
            }
            emails_dispatched.append(record)
            db_instance.update_job_status(job_hash, status=status_str, notes=notes)

    state["emails_sent"]  = emails_dispatched
    state["total_emailed"] = len([e for e in emails_dispatched if "sent" in e.get("status", "")])

    log.info(
        "✅ Exiting Node 06: email — Prepared/Sent %d cold emails (DRY_RUN=%s)",
        len(emails_dispatched), cfg.DRY_RUN,
    )
    return state
