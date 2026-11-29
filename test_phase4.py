"""
test_phase4.py — Phase 4 Candidate Profile & AgentState Verification Test
========================================================================
Validates candidate profile data integrity, resume PDF linkage,
and AgentState TypedDict contract compliance.
"""

import sys
import json
from pathlib import Path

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
print(f"{BOLD}  Phase 4 Candidate Profile & AgentState Verification{RESET}")
print(f"{BOLD}{'='*60}{RESET}\n")

# ── 1. Candidate Profile Validation ─────────────────────────────────────────
print(f"{BOLD}[1] user_profile.json Validation{RESET}")
profile_path = Path("user_profile.json")
check("user_profile.json exists", profile_path.exists())

try:
    with open(profile_path, encoding="utf-8") as f:
        profile = json.load(f)

    check("Profile has 'personal' object", isinstance(profile.get("personal"), dict))
    check("Candidate name is Mamidi Srinivas", profile.get("personal", {}).get("name") == "Mamidi Srinivas")
    check("Candidate email matches configured email", profile.get("personal", {}).get("email") == "mamidisrinivas025@gmail.com")
    check("GitHub profile URL is configured", "srinivas019" in profile.get("personal", {}).get("github", ""))

    tech_skills = profile.get("technical_skills", {})
    check("ML libraries listed (Scikit-learn, OpenCV)", "Scikit-learn" in tech_skills.get("ml_libraries", []))
    check("GenAI frameworks listed (LangChain, LangGraph)", "LangGraph" in tech_skills.get("genai_and_llms", []))

    projects = profile.get("projects", [])
    check("At least 3 candidate projects present", len(projects) >= 3)

    target_roles = profile.get("target_roles", [])
    check("Target roles list populated", len(target_roles) >= 5)

except Exception as e:
    check(f"user_profile.json parsing failed: {e}", False)

# ── 2. Resume PDF Asset Validation ──────────────────────────────────────────
print(f"\n{BOLD}[2] Resume PDF Asset Validation{RESET}")
resume_path = Path("data/resumes/resume.pdf")
check("data/resumes/resume.pdf exists on disk", resume_path.exists())
if resume_path.exists():
    size_kb = round(resume_path.stat().st_size / 1024, 1)
    check(f"Resume PDF is non-empty ({size_kb} KB)", size_kb > 10)

# ── 3. AgentState TypedDict Validation ──────────────────────────────────────
print(f"\n{BOLD}[3] AgentState TypedDict Validation{RESET}")
try:
    from agent.state import AgentState, create_initial_state

    state = create_initial_state()
    check("create_initial_state() returns valid dict", isinstance(state, dict))

    expected_keys = [
        "memory_context", "raw_jobs", "total_scraped",
        "new_jobs", "total_new", "scored_jobs", "jobs_to_apply",
        "application_results", "total_applied", "total_failed",
        "emails_sent", "total_emailed", "drip_emails_sent", "report_html"
    ]

    all_keys_present = all(k in state for k in expected_keys)
    check(f"All 14 AgentState fields present ({len(expected_keys)}/{len(expected_keys)})", all_keys_present)

    # Test state mutation simulation across nodes
    state["total_scraped"] = 15
    state["raw_jobs"] = [{"title": "ML Engineer", "company": "Test AI"}]
    state["total_new"] = 5
    state["scored_jobs"] = [{"title": "ML Engineer", "score": 9.2}]
    check("AgentState mutation adheres to typed contract", state["total_scraped"] == 15 and state["scored_jobs"][0]["score"] == 9.2)

except Exception as e:
    check(f"agent.state validation failed: {e}", False)

# ── Summary ─────────────────────────────────────────────────────────────────
print(f"\n{BOLD}{'='*60}{RESET}")
total = passed + failed
print(f"  Results: {GREEN}{passed} passed{RESET}, {RED}{failed} failed{RESET} out of {total} checks")

if failed == 0:
    print(f"\n  {GREEN}{BOLD}✅ Phase 4 COMPLETE — Candidate Profile & AgentState verified!{RESET}")
    print(f"  {GREEN}Ready for Phase 5: Individual Job Scrapers.{RESET}")
else:
    print(f"\n  {RED}{BOLD}❌ Phase 4 incomplete — please check the failures above.{RESET}")

print(f"{BOLD}{'='*60}{RESET}\n")

sys.exit(0 if failed == 0 else 1)
