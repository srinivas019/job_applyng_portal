"""
agent/nodes/scrape_node.py — Node 02: Multi-Portal Job Scraper Runner
====================================================================
Responsibilities:
    - Runs all configured portal scrapers (RemoteOK, Internshala, LinkedIn).
    - Collects raw listings into a unified list.
    - Updates AgentState['raw_jobs'] and AgentState['total_scraped'].

Input:  AgentState
Output: Updates AgentState['raw_jobs'] and AgentState['total_scraped']
"""

from agent.state import AgentState
from scrapers import scrape_all_portals
from config import cfg
from logger import get_logger

log = get_logger(__name__)


def scrape_node(state: AgentState) -> AgentState:
    """
    LangGraph Node 02: scrape
    Executes all scrapers and aggregates raw job listings.
    """
    log.info("🏁 Entering Node 02: scrape")

    # In dry-run or rapid test mode, limit per portal can be tuned
    limit = 5
    raw_listings = scrape_all_portals(keywords=cfg.KEYWORD_WHITELIST, limit_per_portal=limit)

    state["raw_jobs"] = raw_listings
    state["total_scraped"] = len(raw_listings)

    log.info("✅ Exiting Node 02: scrape — Gathered %d raw listings across all portals", len(raw_listings))
    return state
