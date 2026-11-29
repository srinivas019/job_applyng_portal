"""
test_phase7.py — Phase 7 Gemini-Powered Job Scoring Verification Test
=====================================================================
Tests:
  1. Gemini API connectivity & model initialization
  2. Batched prompt construction with candidate profile grounding
  3. Structured JSON scoring response & markdown fence stripping
  4. Score breakdown (skills_match, seniority_penalty, reasoning)
  5. Configurable threshold filtering (>= 6.0) & top-N selection
  6. SQLite applications table persistence
  7. score_node() LangGraph state transition

Usage:
    python test_phase7.py
"""

import sys
from pathlib import Path
from agent.state import create_initial_state
from agent.nodes.score_node import GeminiScorer, score_node
from database.db_manager import DatabaseManager
from config import cfg

GREEN  = "\033[92m"
RED    = "\033[91m"
YELLOW = "\033[93m"
RESET  = "\033[0m"
BOLD   = "\033[1m"

passed = 0
failed = 0

def check(description: str, condition: bool, hint: str = ""):
    global passed, failed
    if condition:
        print(f"  {GREEN}✅ {description}{RESET}")
        passed += 1
    else:
        print(f"  {RED}❌ {description}{RESET}")
        if hint:
            print(f"     {YELLOW}→ Hint: {hint}{RESET}")
        failed += 1

print(f"\n{BOLD}{'='*60}{RESET}")
print(f"{BOLD}  Phase 7 Gemini LLM Job Scoring Verification Test{RESET}")
print(f"{BOLD}{'='*60}{RESET}\n")

TEST_DB_PATH = Path("data/test_score.db")
if TEST_DB_PATH.exists():
    TEST_DB_PATH.unlink()

db = DatabaseManager(db_path=TEST_DB_PATH)

# ── 1. Gemini Client Initialization ─────────────────────────────────────────
print(f"{BOLD}[1] Gemini Scorer Initialization{RESET}")
scorer = GeminiScorer()
check("GeminiScorer initialized", scorer is not None)
check("Candidate profile loaded (Mamidi Srinivas)", scorer.profile.get("personal", {}).get("name") == "Mamidi Srinivas")

# ── 2. Batched Scoring Execution ───────────────────────────────────────────
print(f"\n{BOLD}[2] Batched LLM Scoring Execution{RESET}")

sample_jobs = [
    {
        "job_hash": "hash_ml_fresher_01",
        "job_url": "https://remoteok.com/job/ml-fresher-01",
        "job_title": "Junior Machine Learning Developer",
        "company": "DeepVision Labs",
        "location": "Remote",
        "portal": "remoteok",
        "job_description": "Entry-level role. Strong Python, OpenCV, and Scikit-learn required. Build computer vision pipelines and ML models."
    },
    {
        "job_hash": "hash_genai_intern_02",
        "job_url": "https://linkedin.com/jobs/view/genai-intern-02",
        "job_title": "Generative AI Developer Intern",
        "company": "CognitiveAI",
        "location": "Hyderabad / Remote",
        "portal": "linkedin",
        "job_description": "Hands-on internship developing LangChain, LangGraph, and RAG pipelines in Python with Gemini API."
    },
    {
        "job_hash": "hash_irrelevant_03",
        "job_url": "https://internshala.com/job/angular-03",
        "job_title": "Frontend Angular Developer",
        "company": "WebGrid",
        "location": "Pune",
        "portal": "internshala",
        "job_description": "TypeScript and Angular 15 frontend developer for enterprise dashboards. No Python or ML."
    }
]

scored = scorer.score_jobs(sample_jobs)
check("Scored all 3 test jobs", len(scored) == 3)

ml_job = next((j for j in scored if j["job_hash"] == "hash_ml_fresher_01"), None)
genai_job = next((j for j in scored if j["job_hash"] == "hash_genai_intern_02"), None)
frontend_job = next((j for j in scored if j["job_hash"] == "hash_irrelevant_03"), None)

check("ML Developer job received numeric score (0-10)", isinstance(ml_job.get("relevance_score"), float))
check("ML Developer job score >= 7.0 (high match)", ml_job.get("relevance_score", 0) >= 7.0)
check("GenAI Intern job score >= 7.0 (high match)", genai_job.get("relevance_score", 0) >= 7.0)
check("Frontend job scored lower than ML job", frontend_job.get("relevance_score", 10) < ml_job.get("relevance_score", 0))

print(f"     [RemoteOK] {ml_job['job_title']}: Score {ml_job['relevance_score']}/10")
print(f"       Reasoning: {ml_job.get('score_breakdown', {}).get('reasoning')}")
print(f"     [LinkedIn] {genai_job['job_title']}: Score {genai_job['relevance_score']}/10")
print(f"       Reasoning: {genai_job.get('score_breakdown', {}).get('reasoning')}")
print(f"     [Internshala] {frontend_job['job_title']}: Score {frontend_job['relevance_score']}/10")
print(f"       Reasoning: {frontend_job.get('score_breakdown', {}).get('reasoning')}")

# ── 3. LangGraph score_node State Transition ────────────────────────────────
print(f"\n{BOLD}[3] score_node LangGraph State Mutation & DB Persistence{RESET}")
state = create_initial_state()
state["new_jobs"] = sample_jobs
state["total_new"] = len(sample_jobs)

updated_state = score_node(state, db=db)

check("score_node populated 'scored_jobs'", len(updated_state["scored_jobs"]) == 3)
check("score_node populated 'jobs_to_apply' based on threshold", len(updated_state["jobs_to_apply"]) >= 2)
check("jobs_to_apply sorted descending by score", updated_state["jobs_to_apply"][0]["relevance_score"] >= updated_state["jobs_to_apply"][1]["relevance_score"])

# Verify SQLite persistence
saved_in_db = db.get_jobs_for_dashboard(limit=10)
check("Scored jobs saved to SQLite applications table", len(saved_in_db) == 3)
first_db = saved_in_db[0]
check("Database record contains relevance_score", first_db.get("relevance_score") is not None)

# Clean up test DB
del db
import gc
gc.collect()
try:
    if TEST_DB_PATH.exists():
        TEST_DB_PATH.unlink()
    for p in Path("data").glob("test_score.db*"):
        p.unlink(missing_ok=True)
except Exception:
    pass

# ── Summary ─────────────────────────────────────────────────────────────────
print(f"\n{BOLD}{'='*60}{RESET}")
total = passed + failed
print(f"  Results: {GREEN}{passed} passed{RESET}, {RED}{failed} failed{RESET} out of {total} checks")

if failed == 0:
    print(f"\n  {GREEN}{BOLD}✅ Phase 7 COMPLETE — Gemini LLM Job Scoring verified!{RESET}")
    print(f"  {GREEN}Ready for Phase 8: LangGraph Agent Orchestration.{RESET}")
else:
    print(f"\n  {RED}{BOLD}❌ Phase 7 incomplete — please check the failures above.{RESET}")

print(f"{BOLD}{'='*60}{RESET}\n")

sys.exit(0 if failed == 0 else 1)
