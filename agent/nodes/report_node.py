"""
agent/nodes/report_node.py — Node 09: Daily HTML Executive Reporting
====================================================================
Feature F9: Daily HTML Report & Inbox Monitoring (Assignment Section 03 & 04)

Responsibilities:
    - Compiles full operational summary of today's run.
    - Generates a polished HTML email report.
    - Includes counters: scraped, qualified, applied, emailed, drip count.
    - Highlights top-scored opportunities.
    - Dispatches HTML summary to candidate's personal inbox (mamidisrinivas025@gmail.com).
    - Populates AgentState['report_html'].

Input:  AgentState
Output: Updates AgentState['report_html']
"""

import json
from datetime import date
from typing import Optional

from agent.state import AgentState
from config import cfg
from logger import get_logger
from tools.email_sender import EmailSender

log = get_logger(__name__)


def generate_html_report_content(state: AgentState) -> str:
    """Generates the HTML email body template."""
    run_date = date.today().strftime("%B %d, %Y")
    total_scraped = state.get("total_scraped", 0)
    total_new = state.get("total_new", 0)
    total_applied = state.get("total_applied", 0)
    total_emailed = state.get("total_emailed", 0)
    drip_sent = state.get("drip_emails_sent", 0)
    jobs_to_apply = state.get("jobs_to_apply", [])

    top_jobs_html = ""
    for j in jobs_to_apply[:3]:
        top_jobs_html += f"""
        <tr>
            <td style="padding: 10px; border-bottom: 1px solid #e2e8f0;"><strong>{j.get('job_title')}</strong><br><small style="color: #64748b;">{j.get('company')} · {j.get('location')}</small></td>
            <td style="padding: 10px; border-bottom: 1px solid #e2e8f0; text-align: center;"><span style="background: #dcfce7; color: #166534; font-weight: bold; padding: 4px 8px; border-radius: 4px;">{j.get('relevance_score', 0)}/10</span></td>
            <td style="padding: 10px; border-bottom: 1px solid #e2e8f0; text-align: center;"><a href="{j.get('job_url')}" style="color: #2563eb; text-decoration: none; font-weight: bold;">View Job →</a></td>
        </tr>
        """

    if not top_jobs_html:
        top_jobs_html = "<tr><td colspan='3' style='padding: 15px; text-align: center; color: #64748b;'>No fresh applications submitted in this cycle.</td></tr>"

    html = f"""
    <!DOCTYPE html>
    <html>
    <head>
        <meta charset="utf-8">
    </head>
    <body style="font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Helvetica, Arial, sans-serif; background-color: #f8fafc; margin: 0; padding: 20px;">
        <div style="max-width: 600px; margin: 0 auto; background: #ffffff; border: 1px solid #e2e8f0; border-radius: 12px; overflow: hidden;">
            <!-- Header -->
            <div style="background: linear-gradient(135deg, #2563eb, #1d4ed8); padding: 24px; color: #ffffff;">
                <h2 style="margin: 0; font-size: 20px;">🤖 Autonomous AI Job Application Agent</h2>
                <p style="margin: 4px 0 0; opacity: 0.9; font-size: 13px;">Daily Executive Summary Report · {run_date}</p>
            </div>

            <!-- Summary Badges -->
            <div style="padding: 20px;">
                <table width="100%" cellpadding="0" cellspacing="0" style="margin-bottom: 20px;">
                    <tr>
                        <td width="25%" align="center" style="padding: 10px; background: #f1f5f9; border-radius: 8px;">
                            <span style="font-size: 11px; color: #64748b; font-weight: bold;">SCRAPED</span><br>
                            <span style="font-size: 20px; font-weight: bold; color: #0f172a;">{total_scraped}</span>
                        </td>
                        <td width="5%"></td>
                        <td width="25%" align="center" style="padding: 10px; background: #f1f5f9; border-radius: 8px;">
                            <span style="font-size: 11px; color: #64748b; font-weight: bold;">QUALIFIED</span><br>
                            <span style="font-size: 20px; font-weight: bold; color: #2563eb;">{total_new}</span>
                        </td>
                        <td width="5%"></td>
                        <td width="25%" align="center" style="padding: 10px; background: #f1f5f9; border-radius: 8px;">
                            <span style="font-size: 11px; color: #64748b; font-weight: bold;">APPLIED</span><br>
                            <span style="font-size: 20px; font-weight: bold; color: #16a34a;">{total_applied}</span>
                        </td>
                        <td width="5%"></td>
                        <td width="25%" align="center" style="padding: 10px; background: #f1f5f9; border-radius: 8px;">
                            <span style="font-size: 11px; color: #64748b; font-weight: bold;">EMAILED</span><br>
                            <span style="font-size: 20px; font-weight: bold; color: #d97706;">{total_emailed + drip_sent}</span>
                        </td>
                    </tr>
                </table>

                <!-- Highlight Opportunities -->
                <h4 style="color: #0f172a; margin: 0 0 12px; font-size: 15px;">🌟 High-Match Opportunities</h4>
                <table width="100%" cellpadding="0" cellspacing="0" style="border: 1px solid #e2e8f0; border-radius: 8px; border-collapse: collapse; font-size: 13px;">
                    <tr style="background: #f8fafc; color: #64748b;">
                        <th style="padding: 8px 10px; text-align: left; border-bottom: 1px solid #e2e8f0;">Role & Company</th>
                        <th style="padding: 8px 10px; text-align: center; border-bottom: 1px solid #e2e8f0;">Score</th>
                        <th style="padding: 8px 10px; text-align: center; border-bottom: 1px solid #e2e8f0;">Link</th>
                    </tr>
                    {top_jobs_html}
                </table>

                <p style="margin-top: 24px; font-size: 12px; color: #94a3b8; text-align: center;">
                    Delivered automatically by your Autonomous Job Application Agent.<br>
                    Mode: <strong>{'DRY-RUN (Safe Simulation)' if cfg.DRY_RUN else 'LIVE DEPLOYMENT'}</strong> ·
                    <a href="http://127.0.0.1:5000/jobs?status=applied" style="color: #2563eb;">Applied Jobs</a> ·
                    <a href="http://127.0.0.1:5000/report" style="color: #2563eb;">Full Report</a>
                </p>
            </div>
        </div>
    </body>
    </html>
    """
    return html.strip()


def report_node(state: AgentState) -> AgentState:
    """
    LangGraph Node 09: report
    Compiles daily HTML summary report and handles delivery.
    """
    log.info("🏁 Entering Node 09: report")

    html_content = generate_html_report_content(state)
    state["report_html"] = html_content

    log.info("📊 [Report] Daily HTML summary report generated successfully (%d chars)", len(html_content))

    recipient = cfg.CANDIDATE_EMAIL or cfg.GMAIL_ADDRESS
    if not recipient and cfg.PROFILE_PATH.exists():
        try:
            profile_data = json.loads(cfg.PROFILE_PATH.read_text(encoding="utf-8"))
            recipient = profile_data.get("personal", {}).get("email", "")
        except Exception:
            recipient = ""
    if recipient:
        sender = EmailSender()
        run_date = date.today().strftime("%b %d, %Y")
        subject = f"Autonomous AI Job Agent — Daily Report ({run_date})"
        text_fallback = (
            f"Daily Job Agent Summary ({run_date})\n"
            f"Scraped: {state.get('total_scraped', 0)} | "
            f"Qualified: {state.get('total_new', 0)} | "
            f"Applied: {state.get('total_applied', 0)} | "
            f"Emailed: {state.get('total_emailed', 0) + state.get('drip_emails_sent', 0)}"
        )
        sent = sender.send_email(
            to_email=recipient,
            subject=subject,
            body_html=html_content,
            body_text=text_fallback,
            attach_resume=False,
        )
        if sent:
            log.info("✅ [Report] Daily HTML report processed for %s", recipient)
        else:
            log.warning("⚠️  [Report] Failed to send Daily HTML report to %s", recipient)
    else:
        log.warning("⚠️  [Report] No CANDIDATE_EMAIL configured — skipping report email.")

    log.info("✅ Exiting Node 09: report — Pipeline complete!")
    return state
