"""
test_phase6.py — Phase 6 Intelligent Filtering & Deduplication Verification Test
================================================================================
Tests:
  1. SHA-256 cross-session deduplication against SQLite
  2. Blacklist keyword filtration (PHP, WordPress, BPO)
  3. Senior role exclusion (5+ years, Lead, Director, VP)
  4. Whitelist tech stack filtering
  5. Skills-gap detector (Bonus)
  6. filter_node() LangGraph state transition

Usage:
    python test_phase6.py
"""

import sys
from pathlib import Path
from agent.state import create_initial_state
from agent.nodes.filter_node import FilterEngine, filter_node
from database.db_manager import DatabaseManager
from scrapers.base_scraper import BaseScraper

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
print(f"{BOLD}  Phase 6 Filtering & Deduplication Engine Verification Test{RESET}")
print(f"{BOLD}{'='*60}{RESET}\n")

TEST_DB_PATH = Path("data/test_filter.db")
if TEST_DB_PATH.exists():
    TEST_DB_PATH.unlink()

db = DatabaseManager(db_path=TEST_DB_PATH)
engine = FilterEngine(db=db)

# Pre-populate SQLite with one existing job to test cross-session deduplication
existing_url = "https://example.com/jobs/already-applied-001"
existing_hash = BaseScraper.generate_job_hash(existing_url)
db.save_job({
    "job_hash": existing_hash,
    "job_url": existing_url,
    "job_title": "Existing ML Job",
    "company": "Old Corp",
    "portal": "remoteok"
})

# ── 1. Senior Role Detection Tests ─────────────────────────────────────────
print(f"{BOLD}[1] Senior Role Exclusion Tests{RESET}")
is_sr, reason = engine.is_senior_role("Lead Machine Learning Architect", "Exciting role")
check("Identified 'Lead Machine Learning Architect' as senior", is_sr is True)

is_sr2, reason2 = engine.is_senior_role("AI Engineer", "Requires at least 6+ years experience with PyTorch")
check("Identified '6+ years experience' in description as senior", is_sr2 is True)

is_jr, _ = engine.is_senior_role("Junior Python / ML Developer", "Entry level role for fresh graduates 0-1 years")
check("Accepted 'Junior Python / ML Developer' (not senior)", is_jr is False)

# ── 2. Blacklist Filtering Tests ───────────────────────────────────────────
print(f"\n{BOLD}[2] Negative Keyword Blacklist Tests{RESET}")
is_bl, b_reason = engine.matches_blacklist("WordPress & PHP Developer", "Build websites")
check("Blacklisted 'WordPress & PHP Developer'", is_bl is True)

is_bl2, _ = engine.matches_blacklist("Sales & BPO Representative", "Customer telecalling")
check("Blacklisted 'Sales & BPO Representative'", is_bl2 is True)

is_ok, _ = engine.matches_blacklist("Computer Vision Engineer", "Develop OpenCV and PyTorch inspection algorithms")
check("Allowed 'Computer Vision Engineer' through blacklist", is_ok is False)

# ── 3. Tech Stack Whitelist Tests ──────────────────────────────────────────
print(f"\n{BOLD}[3] Tech Stack Whitelist Tests{RESET}")
is_wl = engine.matches_whitelist("Junior AI Developer", "Building LangChain RAG pipelines with Python")
check("Whitelisted 'Junior AI Developer' matching Python & LangChain", is_wl is True)

is_wl_mismatch = engine.matches_whitelist("Accountant", "Manage corporate tax ledgers and payroll")
check("Rejected 'Accountant' (unrelated tech stack)", is_wl_mismatch is False)

# ── 4. Skills-Gap Detector Tests (Bonus) ───────────────────────────────────
print(f"\n{BOLD}[4] Skills-Gap Detector Tests (Bonus Feature){RESET}")
sample_desc = "Seeking ML Developer with hands-on Python, OpenCV, and PyTorch. Experience with Docker and AWS is preferred."
gap_res = engine.detect_skills_gap(sample_desc)
check("Skills-gap detector identified matched skills (Python, OpenCV)", "python" in gap_res["matched_skills"] or "opencv" in gap_res["matched_skills"])
check("Skills-gap detector computed match ratio", "match_ratio" in gap_res and gap_res["match_ratio"] > 0)
print(f"     Matched: {gap_res['matched_skills']} | Missing: {gap_res['missing_skills']} | Ratio: {gap_res['match_ratio']}")

# ── 5. End-to-End Node Execution (AgentState Mutation) ─────────────────────
print(f"\n{BOLD}[5] LangGraph filter_node Execution on AgentState{RESET}")
state = create_initial_state()
state["raw_jobs"] = [
    # 1. Duplicate (already in SQLite)
    {
        "job_hash": existing_hash,
        "job_url": existing_url,
        "job_title": "Existing ML Job",
        "company": "Old Corp",
        "portal": "remoteok",
        "job_description": "Python ML job"
    },
    # 2. Senior role (should be dropped)
    {
        "job_hash": BaseScraper.generate_job_hash("https://example.com/job/senior-lead"),
        "job_url": "https://example.com/job/senior-lead",
        "job_title": "Director of Artificial Intelligence",
        "company": "MegaCorp",
        "portal": "linkedin",
        "job_description": "10+ years required leading ML engineering teams."
    },
    # 3. Blacklisted role (should be dropped)
    {
        "job_hash": BaseScraper.generate_job_hash("https://example.com/job/php-wp"),
        "job_url": "https://example.com/job/php-wp",
        "job_title": "WordPress & PHP Freelance Developer",
        "company": "WebStudio",
        "portal": "remoteok",
        "job_description": "PHP and MySQL customization."
    },
    # 4. Valid entry-level ML job (SHOULD PASS)
    {
        "job_hash": BaseScraper.generate_job_hash("https://example.com/job/ml-fresher-valid"),
        "job_url": "https://example.com/job/ml-fresher-valid",
        "job_title": "Junior Machine Learning Developer",
        "company": "InnovateAI Labs",
        "portal": "internshala",
        "job_description": "Entry-level fresher position. Work with Python, Scikit-learn, OpenCV, and Flask to build computer vision solutions."
    },
    # 5. Valid GenAI / AI Intern job (SHOULD PASS)
    {
        "job_hash": BaseScraper.generate_job_hash("https://example.com/job/genai-intern-valid"),
        "job_url": "https://example.com/job/genai-intern-valid",
        "job_title": "Generative AI Developer Intern",
        "company": "CognitiveFlow",
        "portal": "linkedin",
        "job_description": "Internship building agentic AI applications with LangChain, LangGraph, and Google Gemini API in Python."
    }
]
state["total_scraped"] = len(state["raw_jobs"])

# Execute filter_node with injected test db
updated_state = filter_node(state, db=db)

check("filter_node returned updated state", isinstance(updated_state, dict))
check("total_scraped remains 5", updated_state["total_scraped"] == 5)
check("total_new is exactly 2 (filtered out duplicate, senior, blacklisted)", updated_state["total_new"] == 2)
check("new_jobs contains exactly the 2 eligible openings", len(updated_state["new_jobs"]) == 2)

for nj in updated_state["new_jobs"]:
    print(f"     Passed: [{nj.get('portal')}] {nj.get('job_title')} @ {nj.get('company')}")

# Clean up test DB
del db
import gc
gc.collect()
try:
    if TEST_DB_PATH.exists():
        TEST_DB_PATH.unlink()
    for p in Path("data").glob("test_filter.db*"):
        p.unlink(missing_ok=True)
except Exception:
    pass

# ── Summary ─────────────────────────────────────────────────────────────────
print(f"\n{BOLD}{'='*60}{RESET}")
total = passed + failed
print(f"  Results: {GREEN}{passed} passed{RESET}, {RED}{failed} failed{RESET} out of {total} checks")

if failed == 0:
    print(f"\n  {GREEN}{BOLD}✅ Phase 6 COMPLETE — Filtering & Deduplication verified!{RESET}")
    print(f"  {GREEN}Ready for Phase 7: Gemini-Powered Job Scoring.{RESET}")
else:
    print(f"\n  {RED}{BOLD}❌ Phase 6 incomplete — please check the failures above.{RESET}")

print(f"{BOLD}{'='*60}{RESET}\n")

sys.exit(0 if failed == 0 else 1)
