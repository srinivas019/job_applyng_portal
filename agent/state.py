"""
agent/state.py — LangGraph Shared Agent State Contract
======================================================
Purpose:
    Defines the central TypedDict shared by all 9 nodes in the LangGraph
    StateGraph. In LangGraph, nodes do not call each other directly;
    instead, each node reads from and mutates this single state dictionary.

Assignment Reference:
    Section 02 (System Architecture), Page 4 of the project specification.

Contract Design:
    All 9 nodes follow a strict input/output contract against this state.
    - load_memory: Populates `memory_context`
    - scrape: Populates `raw_jobs` and `total_scraped`
    - filter: Populates `new_jobs` and `total_new`
    - score: Populates `scored_jobs` and `jobs_to_apply`
    - apply: Populates `application_results`, `total_applied`, `total_failed`
    - email: Populates `emails_sent` and `total_emailed`
    - hr_drip: Populates `drip_emails_sent`
    - save_memory: Reads all metrics, saves to SQLite
    - report: Populates `report_html` and sends daily email

Usage:
    from agent.state import AgentState, create_initial_state

    initial_state = create_initial_state()
"""

from typing import Any, Dict, List, Optional
from typing_extensions import TypedDict


class AgentState(TypedDict):
    """
    Shared state contract for the 9-node LangGraph pipeline.

    Every field is typed to ensure deterministic runtime execution
    and prevent KeyError exceptions across graph transitions.
    """

    # ── Memory (Node 01: load_memory & Node 08: save_memory) ────────────────
    # Context loaded from previous runs (e.g. recent applications, lifetime stats)
    memory_context: str

    # ── Scrape (Node 02: scrape) ────────────────────────────────────────────
    # List of raw job listing dicts gathered across all portals
    raw_jobs: List[Dict[str, Any]]
    # Total count of listings scraped today
    total_scraped: int

    # ── Filter (Node 03: filter) ────────────────────────────────────────────
    # Filtered, deduplicated, entry-level eligible jobs
    new_jobs: List[Dict[str, Any]]
    # Count of fresh, eligible listings passing filter
    total_new: int

    # ── Score (Node 04: score) ──────────────────────────────────────────────
    # Jobs evaluated by Gemini with relevance scores (0.0 - 10.0)
    scored_jobs: List[Dict[str, Any]]
    # Top-N candidates selected for application/outreach today
    jobs_to_apply: List[Dict[str, Any]]

    # ── Apply (Node 05: apply) ──────────────────────────────────────────────
    # Outcomes per application attempt (status: applied, failed, manual_required)
    application_results: List[Dict[str, Any]]
    # Count of successful automated browser submissions
    total_applied: int
    # Count of failed application attempts
    total_failed: int

    # ── Email (Node 06: email) ──────────────────────────────────────────────
    # Cold outreach email records dispatched to recruiters
    emails_sent: List[Dict[str, Any]]
    # Total count of cold emails sent
    total_emailed: int

    # ── HR Drip (Node 07: hr_drip) ──────────────────────────────────────────
    # Count of cold drip outreach emails sent from curated contact list
    drip_emails_sent: int

    # ── Report (Node 09: report) ────────────────────────────────────────────
    # Rendered executive HTML summary content dispatched to candidate email
    report_html: str


def create_initial_state() -> AgentState:
    """
    Creates a clean, initialized AgentState dictionary with safe defaults.

    Returns:
        AgentState: A freshly initialized dictionary matching the TypedDict contract.
    """
    return {
        "memory_context": "",
        "raw_jobs": [],
        "total_scraped": 0,
        "new_jobs": [],
        "total_new": 0,
        "scored_jobs": [],
        "jobs_to_apply": [],
        "application_results": [],
        "total_applied": 0,
        "total_failed": 0,
        "emails_sent": [],
        "total_emailed": 0,
        "drip_emails_sent": 0,
        "report_html": "",
    }
