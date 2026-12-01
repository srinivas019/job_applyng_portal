"""
dashboard/app.py — Real-Time Flask Monitoring Dashboard & REST API
==================================================================
Feature F8: Real-Time Monitoring Dashboard (Assignment Section 03 & 04)

Views:
    - /              → Overview (Metrics cards, Chart.js 7-day trends, status distribution)
    - /jobs          → Interactive Jobs Table with search, score badges, status filters
    - /emails        → Cold Emails & Recruiter Drip Outreach Log
    - /logs          → Live Auto-Refreshing Terminal Log Viewer
    - /report        → Latest Daily HTML Executive Summary Report

REST APIs (AJAX / No Page Reloads):
    - /api/metrics   → Live counters (total scraped, applied, emailed, success rate)
    - /api/jobs      → Filterable JSON jobs feed
    - /api/trends    → 7-day Chart.js time-series data
    - /api/logs      → Latest 100 log lines from logs/app.log
    - /api/run-now   → Triggers an immediate pipeline run in a background thread
"""

import os
import json
import threading
import functools
from datetime import date, datetime, timedelta
from pathlib import Path
from flask import Flask, render_template, jsonify, request, Response, session, redirect, url_for

from config import cfg
from database.db_manager import DatabaseManager
from logger import get_logger

log = get_logger(__name__)

app = Flask(
    __name__,
    template_folder="templates",
    static_folder="static",
)
app.config["SECRET_KEY"] = "autonomous-ai-job-agent-secret-key-2026"

# ── Session Timeout: 15 minutes ────────────────────────────────────────────
SESSION_TIMEOUT_MINUTES = 15
app.config["PERMANENT_SESSION_LIFETIME"] = timedelta(minutes=SESSION_TIMEOUT_MINUTES)
app.config["SESSION_REFRESH_EACH_REQUEST"] = False

# ── 4-digit PIN Authentication ──────────────────────────────────────────────
DASHBOARD_PIN = os.environ.get("DASHBOARD_PIN", "0222")

db = DatabaseManager()


def _is_session_valid() -> bool:
    """Checks if the user is authenticated and within the 15-minute session window."""
    if not session.get("authenticated"):
        return False
    login_time_str = session.get("login_time")
    if not login_time_str:
        session.clear()
        return False
    try:
        login_time = datetime.fromisoformat(login_time_str)
        if datetime.now() - login_time >= timedelta(minutes=SESSION_TIMEOUT_MINUTES):
            session.clear()
            log.info("⏰ Dashboard session expired after %d minutes", SESSION_TIMEOUT_MINUTES)
            return False
    except ValueError:
        session.clear()
        return False
    return True


def _is_safe_next_url(target: str) -> bool:
    """Allow only local relative paths for post-login redirects."""
    return bool(target) and target.startswith("/") and not target.startswith("//")


def login_required(f):
    """Decorator: redirect unauthenticated or expired users to the login page."""
    @functools.wraps(f)
    def decorated(*args, **kwargs):
        if not _is_session_valid():
            # For AJAX calls, return 401 JSON so JS can detect expiry
            if request.headers.get("X-Requested-With") == "XMLHttpRequest" or request.path.startswith("/api/"):
                return jsonify({"error": "session_expired", "message": "Session is over please login"}), 401
            next_url = request.full_path.rstrip("?")
            return redirect(url_for("login", next=next_url))
        return f(*args, **kwargs)
    return decorated


@app.route("/login", methods=["GET", "POST"])
def login():
    """PhonePe-style 4-digit PIN login page."""
    next_url = request.args.get("next") or request.form.get("next") or ""
    if _is_session_valid():
        return redirect(next_url if _is_safe_next_url(next_url) else url_for("overview"))

    error = None
    if request.method == "POST":
        pin = request.form.get("pin", "")
        if pin == DASHBOARD_PIN:
            session["authenticated"] = True
            session.permanent = True
            session["login_time"] = datetime.now().isoformat()
            log.info("🔓 Dashboard login successful (session expires in %d min)", SESSION_TIMEOUT_MINUTES)
            return redirect(next_url if _is_safe_next_url(next_url) else url_for("overview"))
        else:
            log.warning("🔒 Dashboard login failed — wrong PIN")
            error = "Incorrect PIN. Please try again."

    return render_template("login.html", error=error, next_url=next_url)


@app.route("/api/session-check")
def api_session_check():
    """Returns session status — called by JS to detect expiry."""
    if _is_session_valid():
        return jsonify({"authenticated": True})
    return jsonify({"authenticated": False, "error": "session_expired", "message": "Session is over please login"}), 401


@app.route("/logout")
def logout():
    """Clear session and redirect to login."""
    session.clear()
    return redirect(url_for("login"))


@app.route("/go/<int:job_id>")
@login_required
def go_to_job_portal(job_id: int):
    """Session-authenticated redirect to the external job portal listing."""
    job = db.get_job_by_id(job_id)
    if not job:
        return redirect(url_for("jobs_view"))
    job_url = (job.get("job_url") or "").strip()
    if job_url.startswith("http://") or job_url.startswith("https://"):
        log.info("🔗 Redirecting to [%s] job portal: %s", job.get("portal", "portal"), job_url)
        return redirect(job_url)
    return redirect(url_for("jobs_view"))


# ── Page Routes ─────────────────────────────────────────────────────────────

@app.route("/")
@login_required
def overview():
    """Renders the main dashboard overview page."""
    health = db.get_database_health()
    today_stats = db.get_today_stats() or {}
    total_stats = db.get_total_stats() or {}
    recent_jobs = db.get_jobs_for_dashboard(limit=6)

    # Success rate calculation
    total_scraped = total_stats.get("total_scraped", 0) or 0
    total_applied = total_stats.get("total_applied", 0) or 0
    total_emailed = total_stats.get("total_emailed", 0) or 0
    success_rate = round(((total_applied + total_emailed) / max(total_scraped, 1)) * 100, 1)

    return render_template(
        "overview.html",
        active_page="overview",
        today=today_stats,
        totals=total_stats,
        success_rate=success_rate,
        recent_jobs=recent_jobs,
        health=health,
        dry_run=cfg.DRY_RUN,
        candidate_name="Mamidi Srinivas",
    )


@app.route("/jobs")
@login_required
def jobs_view():
    """Renders the jobs table with sorting and filtering."""
    status_filter = request.args.get("status", "all")
    if status_filter != "all":
        jobs = db.get_jobs_by_status(status_filter)
    else:
        jobs = db.get_jobs_for_dashboard(limit=150)

    return render_template(
        "jobs.html",
        active_page="jobs",
        jobs=jobs,
        status_filter=status_filter,
    )


@app.route("/emails")
@login_required
def emails_view():
    """Renders cold email logs and HR drip outreach queue."""
    applied_jobs = db.get_jobs_by_status("applied")
    emailed_jobs = db.get_jobs_by_status("email_sent")
    pending_drip = db.get_pending_drip_contacts(limit=50)

    return render_template(
        "emails.html",
        active_page="emails",
        outreach_jobs=applied_jobs + emailed_jobs,
        drip_contacts=pending_drip,
    )


@app.route("/logs")
@login_required
def logs_view():
    """Renders the live terminal log viewer."""
    return render_template("logs.html", active_page="logs")


@app.route("/report")
@login_required
def report_view():
    """Renders the latest HTML summary report inline."""
    today_stats = db.get_today_stats() or {}
    totals = db.get_total_stats() or {}

    return render_template(
        "report.html",
        active_page="report",
        today=today_stats,
        totals=totals,
        run_date=date.today().strftime("%B %d, %Y"),
    )


# ── REST API Endpoints (AJAX Live Updates) ──────────────────────────────────

@app.route("/api/metrics")
@login_required
def api_metrics():
    """Returns live counters for dashboard widgets."""
    today_stats = db.get_today_stats() or {}
    total_stats = db.get_total_stats() or {}
    health = db.get_database_health()

    return jsonify({
        "status": "success",
        "dry_run": cfg.DRY_RUN,
        "today": today_stats,
        "totals": total_stats,
        "row_counts": health.get("row_counts", {}),
        "db_size_kb": health.get("db_size_kb", 0),
        "timestamp": datetime.now().isoformat(),
    })


@app.route("/api/trends")
@login_required
def api_trends():
    """Returns past 7 days statistics for Chart.js rendering."""
    stats_rows = db.get_recent_stats(days=7)
    # Reverse to chronological order (oldest to newest)
    stats_rows = list(reversed(stats_rows))

    labels = [row.get("date", "")[5:] for row in stats_rows]  # MM-DD
    scraped = [row.get("total_scraped", 0) for row in stats_rows]
    applied = [row.get("total_applied", 0) for row in stats_rows]
    emailed = [row.get("total_emailed", 0) for row in stats_rows]

    # Fill default labels if today is the first run
    if not labels:
        labels = [(date.today()).strftime("%m-%d")]
        scraped = [0]
        applied = [0]
        emailed = [0]

    return jsonify({
        "labels": labels,
        "scraped": scraped,
        "applied": applied,
        "emailed": emailed,
    })


@app.route("/api/logs")
@login_required
def api_logs():
    """Streams the last 150 lines from logs/app.log."""
    log_file = cfg.LOG_FILE
    if not log_file.exists():
        return jsonify({"lines": ["No logs generated yet. Run the agent to generate logs."]})

    try:
        with open(log_file, "r", encoding="utf-8", errors="ignore") as f:
            lines = f.readlines()
            recent_lines = [line.strip() for line in lines[-150:]]
            return jsonify({"lines": recent_lines})
    except Exception as e:
        return jsonify({"lines": [f"Error reading log file: {e}"]})


# Global execution tracking state
pipeline_state = {
    "is_running": False,
    "last_run": None,
    "last_result": None,
}
_scheduler = None
_scheduler_lock = threading.Lock()


def _execute_pipeline(trigger_source: str = "manual") -> None:
    """Runs the full 9-node LangGraph pipeline safely in a background thread."""
    if pipeline_state["is_running"]:
        log.warning("⏳ Pipeline already running — skipping %s trigger.", trigger_source)
        return

    log.info("🚀 Pipeline execution started (source: %s)", trigger_source)
    pipeline_state["is_running"] = True
    pipeline_state["last_run"] = datetime.now().isoformat()
    try:
        from agent.graph import job_agent_app
        from agent.state import create_initial_state

        initial_state = create_initial_state()
        final_state = job_agent_app.invoke(initial_state)

        summary = {
            "scraped": final_state.get("total_scraped", 0),
            "qualified": final_state.get("total_new", 0),
            "applied": final_state.get("total_applied", 0),
            "emailed": final_state.get("total_emailed", 0),
            "drip": final_state.get("drip_emails_sent", 0),
        }
        pipeline_state["last_result"] = {"status": "success", "summary": summary}
        log.info(
            "✅ End-to-end LangGraph pipeline completed! Scraped: %d | Qualified: %d | Applied: %d | Emailed: %d | Drip: %d",
            summary["scraped"],
            summary["qualified"],
            summary["applied"],
            summary["emailed"],
            summary["drip"],
        )
    except Exception as err:
        log.error("❌ Pipeline execution error (%s): %s", trigger_source, err, exc_info=True)
        pipeline_state["last_result"] = {"status": "error", "error": str(err)}
    finally:
        pipeline_state["is_running"] = False


def _ensure_daily_scheduler() -> None:
    """Starts the daily 9:00 AM IST APScheduler job inside the dashboard process."""
    global _scheduler
    with _scheduler_lock:
        if _scheduler is not None:
            return
        try:
            from apscheduler.schedulers.background import BackgroundScheduler
            from apscheduler.triggers.cron import CronTrigger

            time_parts = cfg.SCHEDULE_TIME.split(":")
            hour = int(time_parts[0])
            minute = int(time_parts[1]) if len(time_parts) > 1 else 0

            scheduler = BackgroundScheduler(timezone="Asia/Kolkata")
            scheduler.add_job(
                _execute_pipeline,
                trigger=CronTrigger(hour=hour, minute=minute, timezone="Asia/Kolkata"),
                args=["daily_9am_scheduler"],
                id="dashboard_daily_job_hunter",
                replace_existing=True,
                misfire_grace_time=3600,
            )
            scheduler.start()
            _scheduler = scheduler
            log.info("⏰ Dashboard APScheduler active: Daily run at %02d:%02d IST", hour, minute)
        except Exception as err:
            log.warning("⚠️  Could not start dashboard APScheduler: %s", err)


_ensure_daily_scheduler()


@app.route("/api/status")
@login_required
def api_status():
    """Returns current pipeline execution status."""
    return jsonify({
        "is_running": pipeline_state["is_running"],
        "last_run": pipeline_state["last_run"],
        "last_result": pipeline_state["last_result"],
        "timestamp": datetime.now().isoformat(),
    })


@app.route("/api/run-now", methods=["POST"])
@login_required
def api_run_now():
    """Triggers an immediate end-to-end pipeline run through LangGraph."""
    if pipeline_state["is_running"]:
        return jsonify({
            "status": "busy",
            "message": "Pipeline is already running in background! Please wait for it to complete."
        }), 409

    thread = threading.Thread(target=_execute_pipeline, args=("dashboard_run_now",), daemon=True)
    thread.start()

    return jsonify({
        "status": "started",
        "message": "LangGraph multi-agent pipeline initiated in background! Check Terminal Logs for live execution."
    })


def run_dashboard(host: str = "127.0.0.1", port: int = 5000, debug: bool = False):
    """Entry point to launch the Flask server."""
    log.info("🌐 Launching Flask Monitoring Dashboard at http://%s:%d", host, port)
    app.run(host=host, port=port, debug=debug)


if __name__ == "__main__":
    run_dashboard(port=cfg.FLASK_PORT, debug=cfg.FLASK_DEBUG)
