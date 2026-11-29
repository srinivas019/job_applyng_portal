"""
agent/graph.py — LangGraph Stateful Directed Graph Orchestration
================================================================
Section 02 & Section 07 (LangGraph Agent Graph: 15 Marks)

Architecture:
    StateGraph(AgentState)
    - 9 Specialized Agent Nodes
    - Strict TypedDict Contract
    - Conditional Routing after 'filter':
        * If fresh jobs found (total_new > 0) → route to 'score' → 'apply' → 'email' → 'hr_drip'
        * If 0 fresh jobs found → skip heavy steps and jump directly to 'hr_drip'
    - Resilient Exception Handling & Safe Fallbacks

Nodes:
    1. load_memory  (Node 01)
    2. scrape       (Node 02)
    3. filter       (Node 03)
    4. score        (Node 04)
    5. apply        (Node 05)
    6. email        (Node 06)
    7. hr_drip      (Node 07)
    8. save_memory  (Node 08)
    9. report       (Node 09)
"""

from typing import Literal
from langgraph.graph import StateGraph, START, END

from agent.state import AgentState, create_initial_state
from agent.nodes.load_memory_node import load_memory_node
from agent.nodes.scrape_node import scrape_node
from agent.nodes.filter_node import filter_node
from agent.nodes.score_node import score_node
from agent.nodes.apply_node import apply_node
from agent.nodes.email_node import email_node
from agent.nodes.hr_drip_node import hr_drip_node
from agent.nodes.save_memory_node import save_memory_node
from agent.nodes.report_node import report_node
from logger import get_logger

log = get_logger(__name__)


# ── Conditional Routing Function ────────────────────────────────────────────

def should_score_jobs(state: AgentState) -> Literal["score", "hr_drip"]:
    """
    Conditional Edge Decision Router (Assignment Section 02, Page 3):

    'After the filter node, if no new jobs are found today, the pipeline skips
    scoring → apply → email and jumps directly to the HR drip campaign —
    so outreach always runs regardless of scraping results.'

    Returns:
        'score': If fresh, qualified jobs were found today (total_new > 0)
        'hr_drip': If 0 new jobs were found (jumps directly to drip outreach)
    """
    total_new = state.get("total_new", 0)
    if total_new > 0:
        log.info("🔀 [Conditional Router] Fresh jobs detected (%d). Routing to 'score'.", total_new)
        return "score"
    else:
        log.info("🔀 [Conditional Router] Zero new jobs found today. Skipping scoring/apply, routing to 'hr_drip'.")
        return "hr_drip"


# ── Graph Builder & Compiler ────────────────────────────────────────────────

def build_job_agent_graph():
    """
    Constructs and compiles the full 9-node LangGraph StateGraph.
    """
    workflow = StateGraph(AgentState)

    # 1. Register all 9 Nodes
    workflow.add_node("load_memory", load_memory_node)
    workflow.add_node("scrape", scrape_node)
    workflow.add_node("filter", filter_node)
    workflow.add_node("score", score_node)
    workflow.add_node("apply", apply_node)
    workflow.add_node("email", email_node)
    workflow.add_node("hr_drip", hr_drip_node)
    workflow.add_node("save_memory", save_memory_node)
    workflow.add_node("report", report_node)

    # 2. Add Standard Edges (Sequential Ingestion)
    workflow.add_edge(START, "load_memory")
    workflow.add_edge("load_memory", "scrape")
    workflow.add_edge("scrape", "filter")

    # 3. Add Conditional Edge from 'filter'
    workflow.add_conditional_edges(
        "filter",
        should_score_jobs,
        {
            "score": "score",
            "hr_drip": "hr_drip",
        }
    )

    # 4. Add Execution Pipeline Edges (When Jobs Exist)
    workflow.add_edge("score", "apply")
    workflow.add_edge("apply", "email")
    workflow.add_edge("email", "hr_drip")

    # 5. Add Convergence & Finalization Edges
    workflow.add_edge("hr_drip", "save_memory")
    workflow.add_edge("save_memory", "report")
    workflow.add_edge("report", END)

    # Compile StateGraph into an executable Runnable
    compiled_app = workflow.compile()
    log.info("✅ LangGraph StateGraph compiled successfully with 9 nodes & conditional routing.")
    return compiled_app


# Pre-compiled application instance ready for execution
job_agent_app = build_job_agent_graph()
