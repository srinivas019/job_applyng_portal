"""
agent/nodes/load_memory_node.py — Node 01: Memory Context Loader
================================================================
Responsibilities:
    - Reads previous run statistics from SQLite daily_stats.
    - Loads historical application count and success metrics.
    - Grounding context for subsequent agent decisions.

Input:  AgentState
Output: Updates AgentState['memory_context']
"""

from agent.state import AgentState
from database.db_manager import DatabaseManager
from logger import get_logger

log = get_logger(__name__)


def load_memory_node(state: AgentState) -> AgentState:
    """
    LangGraph Node 01: load_memory
    Pulls recent history and lifetime metrics from SQLite into state.
    """
    log.info("🏁 Entering Node 01: load_memory")
    db = DatabaseManager()

    total_stats = db.get_total_stats()
    today_stats = db.get_today_stats()

    scraped_total = total_stats.get("total_scraped", 0) or 0
    applied_total = total_stats.get("total_applied", 0) or 0
    emailed_total = total_stats.get("total_emailed", 0) or 0

    context_str = (
        f"Lifetime History: {scraped_total} total jobs discovered across sessions, "
        f"{applied_total} submitted applications, {emailed_total} cold outreach emails sent. "
    )

    if today_stats:
        context_str += f"Previous activity recorded today: {today_stats.get('total_scraped', 0)} scraped."
    else:
        context_str += "First pipeline execution for today."

    state["memory_context"] = context_str
    log.info("🧠 Loaded memory context: %s", context_str)
    log.info("✅ Exiting Node 01: load_memory")
    return state
