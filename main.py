"""
main.py — Autonomous AI Job Application Agent Master Entry Point
================================================================
Feature F7: Scheduler, CLI & Logging (Assignment Section 03 & 04)

Command-Line Interface (CLI):
    python main.py --run-now            → Runs the full LangGraph pipeline immediately
    python main.py --dry-run            → Enforces safe simulation (no emails or applies)
    python main.py --dashboard          → Starts the Flask monitoring web UI on port 5000
    python main.py                      → Starts APScheduler daily daemon (09:00 IST)

Architecture:
    - Centralized entry point controlling LangGraph workflow, APScheduler cron daemon,
      and Flask real-time dashboard.
    - Uses colorlog for readable terminal telemetry.
"""

import sys
import time
import argparse
from datetime import datetime
from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.cron import CronTrigger

from config import cfg
from logger import get_logger
from agent.graph import job_agent_app
from agent.state import create_initial_state

log = get_logger("main")


def run_pipeline() -> None:
    """
    Executes the full 9-node LangGraph pipeline.
    """
    log.info("\n" + "=" * 65)
    log.info("🤖 Starting Autonomous AI Job Application Agent Execution Cycle")
    log.info("   Timestamp : %s", datetime.now().strftime("%Y-%m-%d %H:%M:%S"))
    log.info("   Mode      : %s", "🔵 DRY-RUN (Safe Simulation)" if cfg.DRY_RUN else "🔴 LIVE (Real Submissions)")
    log.info("   Candidate : Mamidi Srinivas (mamidisrinivas025@gmail.com)")
    log.info("=" * 65)

    start_time = time.time()

    try:
        initial_state = create_initial_state()
        final_state = job_agent_app.invoke(initial_state)

        elapsed = time.time() - start_time
        log.info("\n" + "=" * 65)
        log.info("✅ Agent Cycle Complete in %.1f seconds!", elapsed)
        log.info("   • Total Discovered  : %d", final_state.get("total_scraped", 0))
        log.info("   • Fresh Qualified   : %d", final_state.get("total_new", 0))
        log.info("   • Auto-Applied      : %d", final_state.get("total_applied", 0))
        log.info("   • Cold Emailed      : %d", final_state.get("total_emailed", 0))
        log.info("   • Recruiter Drips   : %d", final_state.get("drip_emails_sent", 0))
        log.info("=" * 65 + "\n")

    except Exception as e:
        log.critical("❌ Pipeline execution crashed: %s", e, exc_info=True)


def start_scheduler():
    """
    Schedules the full pipeline with APScheduler at configurable daily time.
    """
    scheduler = BackgroundScheduler()

    # Parse HH:MM from config (default: "09:00")
    try:
        time_parts = cfg.SCHEDULE_TIME.split(":")
        hour = int(time_parts[0])
        minute = int(time_parts[1]) if len(time_parts) > 1 else 0
    except Exception:
        hour, minute = 9, 0

    trigger = CronTrigger(hour=hour, minute=minute)
    scheduler.add_job(run_pipeline, trigger=trigger, id="daily_job_hunter")
    scheduler.start()

    log.info("⏰ APScheduler initialized: Daily cron job set for %02d:%02d IST", hour, minute)
    return scheduler


def main():
    parser = argparse.ArgumentParser(
        description="Autonomous AI Job Application Agent — Multi-Agent LangGraph Platform"
    )
    parser.add_argument(
        "--run-now",
        action="store_true",
        help="Run the complete multi-agent pipeline immediately on CLI"
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Force DRY-RUN mode (safe simulation, no external emails or applications)"
    )
    parser.add_argument(
        "--dashboard",
        action="store_true",
        help="Launch the Flask monitoring dashboard on port 5000"
    )

    args = parser.parse_args()

    # Handle --dry-run override
    if args.dry_run:
        cfg.DRY_RUN = True
        log.info("🔒 Forced DRY-RUN mode via CLI flag.")

    # Print startup configuration summary
    print(cfg.summary())

    if args.run_now:
        run_pipeline()
        sys.exit(0)

    if args.dashboard:
        from dashboard.app import run_dashboard
        run_dashboard(port=cfg.FLASK_PORT, debug=cfg.FLASK_DEBUG)
        sys.exit(0)

    # Default Mode: Start APScheduler + Keep Process Alive
    scheduler = start_scheduler()
    log.info("🚀 Agent daemon is running in background. Press Ctrl+C to terminate.")

    try:
        while True:
            time.sleep(1)
    except (KeyboardInterrupt, SystemExit):
        log.info("🛑 Terminating Autonomous AI Agent daemon...")
        scheduler.shutdown()


if __name__ == "__main__":
    main()
